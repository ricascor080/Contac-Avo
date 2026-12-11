"""
Indicadores del dashboard, calculados por SEMANA a partir de los cortes (módulos 1-3).

Todo se filtra por la empresa recibida. Cuando existan los módulos 5-7 se agregarán
aquí los indicadores de empaque, ventas e inventario.
"""
import math
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.urls import reverse
from django.utils import timezone

from apps.campo.models import ConfiguracionCampo, Corte, SemanaCerrada, VisitaHuerta
from apps.campo.servicios import semana_de

CERO = Decimal("0")
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def _escala(maximo, divisiones=4):
    """Paso 'redondo' (1, 2, 2.5, 5 × 10^n) para que el eje Y tenga 4 divisiones legibles."""
    if maximo <= 0:
        return 1000
    bruto = maximo / divisiones
    mag = 10 ** math.floor(math.log10(bruto))
    for m in (1, 2, 2.5, 5, 10):
        if bruto <= m * mag:
            return m * mag
    return 10 * mag


def _totales(qs):
    t = qs.aggregate(kg=Sum("kg_netos"), cajas=Sum("cajas"), cuadrilla=Sum("costo_cuadrilla"),
                     flete=Sum("costo_flete"), n=Count("id"))
    t = {k: v if v is not None else (0 if k in ("n", "cajas") else CERO) for k, v in t.items()}
    t["fruta"] = sum((c.importe_fruta or CERO for c in qs), CERO)
    t["campo"] = t["cuadrilla"] + t["flete"]
    t["total"] = t["fruta"] + t["campo"]
    return t


def _por_kg(monto, kg):
    return (monto / kg).quantize(Decimal("0.01")) if kg else None


def indicadores(empresa, fecha=None):
    hoy = timezone.localdate()
    fecha = fecha or hoy
    inicio, fin = semana_de(empresa, fecha)
    cfg = ConfiguracionCampo.de(empresa)

    cortes = Corte.objects.de(empresa)
    cortados = cortes.filter(estado=Corte.Estado.CORTADO)
    semana = cortados.filter(fecha_corte__range=(inicio, fin))
    anterior = cortados.filter(fecha_corte__range=(inicio - timedelta(days=7), inicio - timedelta(days=1)))

    t = _totales(semana)
    t_ant = _totales(anterior)
    variacion = ((t["kg"] - t_ant["kg"]) / t_ant["kg"] * 100) if t_ant["kg"] else None

    # --- Kg por día de la semana ---
    por_fecha = {r["fecha_corte"]: r for r in semana.values("fecha_corte").annotate(kg=Sum("kg_netos"), n=Count("id"))}
    paso = _escala(float(max((r["kg"] for r in por_fecha.values()), default=0)))
    tope = paso * 4
    dias = []
    for i in range(7):
        d = inicio + timedelta(days=i)
        r = por_fecha.get(d, {"kg": CERO, "n": 0})
        dias.append({"fecha": d, "label": DIAS[d.weekday()], "kg": r["kg"], "n": r["n"], "hoy": d == hoy,
                     "altura": float(r["kg"]) / tope * 100 if tope else 0})

    # --- Distribución del costo ---
    costos = [
        {"clave": "fruta", "label": "Fruta", "monto": t["fruta"]},
        {"clave": "cuadrilla", "label": "Cuadrillas", "monto": t["cuadrilla"]},
        {"clave": "flete", "label": "Fletes", "monto": t["flete"]},
    ]
    for c in costos:
        c["pct"] = (c["monto"] / t["total"] * 100) if t["total"] else CERO

    proximos = (cortes.filter(estado=Corte.Estado.PROGRAMADO, fecha_corte__gte=hoy)
                .select_related("huerta", "productor", "cuadrilla", "transportista").order_by("fecha_corte", "folio")[:6])

    return {
        "hoy": hoy, "inicio": inicio, "fin": fin,
        "anterior": inicio - timedelta(days=7), "siguiente": inicio + timedelta(days=7),
        "es_actual": inicio <= hoy <= fin,
        "cerrada": SemanaCerrada.objects.de(empresa).filter(inicio=inicio).exists(),
        "t": t, "t_ant": t_ant, "variacion": variacion,
        "precio_prom": _por_kg(t["fruta"], t["kg"]),
        "campo_por_kg": _por_kg(t["campo"], t["kg"]),
        "dias": dias, "eje_y": [paso * i for i in range(4, -1, -1)],
        "costos": costos,
        "proximos": proximos,
        "programados_semana": cortes.filter(estado=Corte.Estado.PROGRAMADO, fecha_corte__range=(inicio, fin)).count(),
        "visitas_pendientes": VisitaHuerta.objects.de(empresa).filter(estado=VisitaHuerta.Estado.PENDIENTE).count(),
        "alertas": alertas(empresa, cfg, hoy, inicio, fin, semana),
    }


def alertas(empresa, cfg, hoy, inicio, fin, semana):
    """Pendientes del flujo de campo. tono: 'warn' (ámbar) o 'crit' (rojo)."""
    out = []
    corte_url = lambda c: reverse("campo:corte", args=[c.pk])  # noqa: E731

    for c in (Corte.objects.de(empresa).filter(estado=Corte.Estado.PROGRAMADO, fecha_corte__lt=hoy)
              .select_related("huerta").order_by("fecha_corte")):
        out.append({"tag": "Corte sin resultados", "tono": "crit", "url": reverse("campo:corte_resultados", args=[c.pk]),
                    "texto": f"{c.folio} · {c.huerta} · programado el {c.fecha_corte:%d/%m}", "accion": "Capturar"})

    limite = hoy - timedelta(days=3)
    for v in (VisitaHuerta.objects.de(empresa).filter(estado=VisitaHuerta.Estado.PENDIENTE, fecha__lte=limite)
              .select_related("huerta")):
        out.append({"tag": "Visita sin decidir", "tono": "warn", "url": reverse("campo:visitas"),
                    "texto": f"{v.huerta} · visitada el {v.fecha:%d/%m} · {v.toneladas_aprox:,.0f} t aprox.", "accion": "Decidir"})

    for c in semana.filter(modalidad_cuadrilla=Corte.Modalidad.DIA, kg_netos__lt=cfg.kg_minimo_dia).select_related("huerta"):
        out.append({"tag": "Bajo mínimo por día", "tono": "warn", "url": corte_url(c),
                    "texto": f"{c.folio} · {c.huerta} · {c.kg_netos:,.2f} kg (mínimo {cfg.kg_minimo_dia:,.0f})", "accion": "Revisar"})

    for c in semana.filter(costo_cuadrilla_manual=True).select_related("cuadrilla"):
        out.append({"tag": "Costo manual", "tono": "warn", "url": corte_url(c),
                    "texto": f"{c.folio} · cuadrilla {c.cuadrilla or '—'} · ${c.costo_cuadrilla:,.2f} capturado a mano", "accion": "Revisar"})

    ant_inicio = inicio - timedelta(days=7)
    if inicio <= hoy and not SemanaCerrada.objects.de(empresa).filter(inicio=ant_inicio).exists():
        if Corte.objects.de(empresa).filter(fecha_corte__range=(ant_inicio, inicio - timedelta(days=1))).exists():
            out.append({"tag": "Semana sin cerrar", "tono": "warn",
                        "url": f"{reverse('campo:cuadrillas_fletes')}?fecha={ant_inicio:%Y-%m-%d}",
                        "texto": f"Semana del {ant_inicio:%d/%m} al {inicio - timedelta(days=1):%d/%m}", "accion": "Cerrar"})
    return out
