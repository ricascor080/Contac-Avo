"""Reglas de negocio de campo: semanas, costo de cuadrilla y resúmenes. Sin HTML."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum

from .models import ConfiguracionCampo, Corte, SemanaCerrada

CERO = Decimal("0")
DOS = Decimal("0.01")


# ----------------------------------------------------------------- Semanas

def inicio_semana(fecha, dia_inicio):
    """Primer día de la semana que contiene `fecha` (dia_inicio: 0=lunes ... 6=domingo)."""
    return fecha - timedelta(days=(fecha.weekday() - dia_inicio) % 7)


def semana_de(empresa, fecha):
    cfg = ConfiguracionCampo.de(empresa)
    inicio = inicio_semana(fecha, cfg.dia_inicio_semana)
    return inicio, inicio + timedelta(days=6)


def semana_cerrada(empresa, fecha):
    inicio, _ = semana_de(empresa, fecha)
    return SemanaCerrada.objects.de(empresa).filter(inicio=inicio).first()


def corte_editable(corte):
    """Un corte se puede editar si no está cancelado y su semana está abierta."""
    return corte.estado != Corte.Estado.CANCELADO and not semana_cerrada(corte.empresa, corte.fecha_corte)


# ----------------------------------------------------------------- Cuadrilla

def calcular_costo_cuadrilla(cfg, modalidad, cajas=None, kg=None):
    """
    Costo sugerido de la cuadrilla según la modalidad (tarifas en Configuración).
    Devuelve (monto, aviso). El aviso es texto si algo no cuadra (p. ej. kg bajo el mínimo por día).
    """
    cajas = Decimal(cajas or 0)
    kg = Decimal(kg or 0)
    M = Corte.Modalidad
    if modalidad == M.CAJA:
        return (cajas * cfg.precio_caja + cfg.vehiculo_caja).quantize(DOS), ""
    if modalidad == M.KILO:
        return (kg * cfg.precio_kilo + cfg.vehiculo_kilo).quantize(DOS), ""
    if modalidad == M.DIA:
        aviso = ""
        if kg and kg < cfg.kg_minimo_dia:
            aviso = f"Se cortaron {kg:,.2f} kg, menos del mínimo por día ({cfg.kg_minimo_dia:,.0f} kg)."
        return (cfg.tarifa_dia + cfg.vehiculo_dia).quantize(DOS), aviso
    return None, ""


# ----------------------------------------------------------------- Módulo 3

def resumen_semana(empresa, inicio, fin):
    """Cortes con resultados en la semana + totales y subtotales por cuadrilla y por transportista."""
    cortes = (
        Corte.objects.de(empresa)
        .filter(estado=Corte.Estado.CORTADO, fecha_corte__range=(inicio, fin))
        .select_related("huerta", "productor", "cuadrilla", "transportista")
        .order_by("fecha_corte", "folio")
    )
    tot = cortes.aggregate(kg=Sum("kg_netos"), cajas=Sum("cajas"),
                           cuadrilla=Sum("costo_cuadrilla"), flete=Sum("costo_flete"), n=Count("id"))
    tot = {k: (v or (0 if k in ("n", "cajas") else CERO)) for k, v in tot.items()}
    tot["fruta"] = sum((c.importe_fruta or CERO for c in cortes), CERO)
    tot["campo"] = tot["cuadrilla"] + tot["flete"]

    def agrupar(attr, costo):
        g = defaultdict(lambda: {"kg": CERO, "monto": CERO, "n": 0})
        for c in cortes:
            clave = str(getattr(c, attr) or "Sin asignar")
            g[clave]["kg"] += c.kg_netos or CERO
            g[clave]["monto"] += getattr(c, costo) or CERO
            g[clave]["n"] += 1
        return sorted(({"nombre": k, **v} for k, v in g.items()), key=lambda x: -x["monto"])

    return {
        "cortes": cortes,
        "totales": tot,
        "por_cuadrilla": agrupar("cuadrilla", "costo_cuadrilla"),
        "por_transportista": agrupar("transportista", "costo_flete"),
        "programados": Corte.objects.de(empresa).filter(
            estado=Corte.Estado.PROGRAMADO, fecha_corte__range=(inicio, fin)).count(),
    }
