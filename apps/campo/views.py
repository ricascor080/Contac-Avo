"""
Vistas de campo. Toda consulta usa `.de(request.empresa)` y todo formulario hereda de
TenantModelForm, así que nadie puede ver ni elegir registros de otra empresa.
"""
from datetime import date, timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.forms import modelform_factory
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import Usuario
from apps.core.forms import TenantModelForm
from apps.core.historial import historial_de, registrar_cambio
from apps.core.permisos import requiere_empresa, requiere_rol

from .catalogos import CATALOGOS, valor
from .forms import ConfiguracionForm, ProgramacionForm, ResultadosForm, VisitaForm
from .models import ConfiguracionCampo, Corte, SemanaCerrada, VisitaHuerta
from .servicios import corte_editable, resumen_semana, semana_cerrada, semana_de

R = Usuario.Rol
CAPTURA = (R.ADMIN, R.OPERADOR)  # quién puede crear/editar


def _tabs(choices, conteo, todas="Todos"):
    tabs = [{"val": v, "lbl": l, "n": conteo.get(v, 0)} for v, l in choices]
    return tabs + [{"val": "todos", "lbl": todas, "n": None}]


def _fecha(texto, defecto):
    try:
        return date.fromisoformat(texto)
    except (TypeError, ValueError):
        return defecto


# ----------------------------------------------------------------- Catálogos

def _catalogo(slug):
    cfg = CATALOGOS.get(slug)
    if not cfg:
        raise Http404
    return cfg


@requiere_empresa
def catalogo(request, slug):
    cfg = _catalogo(slug)
    qs = cfg["modelo"].objects.de(request.empresa).select_related(*cfg.get("relacionados", []))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(nombre__icontains=q)
    ver = request.GET.get("ver", "activos")
    if ver == "activos":
        qs = qs.filter(activo=True)
    filas = [{"obj": o, "celdas": [valor(o, a) for _, a in cfg["columnas"]]} for o in qs]
    return render(request, "campo/catalogo_lista.html", {"cfg": cfg, "slug": slug, "filas": filas, "q": q, "ver": ver})


@requiere_rol(*CAPTURA)
def catalogo_form(request, slug, pk=None):
    cfg = _catalogo(slug)
    obj = get_object_or_404(cfg["modelo"].objects.de(request.empresa), pk=pk) if pk else None
    Form = modelform_factory(cfg["modelo"], form=TenantModelForm, fields=cfg["campos"])
    form = Form(request.POST or None, instance=obj, empresa=request.empresa)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f"{cfg['singular'].capitalize()} «{obj}»: cambios guardados.")
        return redirect("campo:catalogo", slug)
    titulo = f"Editar {cfg['singular']}" if pk else cfg.get("nuevo", f"Nuevo {cfg['singular']}")
    return render(request, "campo/form.html", {
        "form": form, "titulo": titulo, "subtitulo": cfg["titulo"],
        "volver": reverse("campo:catalogo", args=[slug]),
    })


# ----------------------------------------------------------------- Módulo 1: Huertas visitadas

@requiere_empresa
def visitas(request):
    estado = request.GET.get("estado", "pendiente")
    qs = VisitaHuerta.objects.de(request.empresa).select_related("huerta__productor")
    conteo = dict(qs.values_list("estado").annotate(n=Count("id")))
    if estado in VisitaHuerta.Estado.values:
        qs = qs.filter(estado=estado)
    return render(request, "campo/visitas.html", {
        "visitas": qs[:500], "estado": estado, "tabs": _tabs(VisitaHuerta.Estado.choices, conteo, "Todas"),
    })


@requiere_rol(*CAPTURA)
def visita_form(request, pk=None):
    obj = get_object_or_404(VisitaHuerta.objects.de(request.empresa), pk=pk) if pk else None
    form = VisitaForm(request.POST or None, instance=obj, empresa=request.empresa,
                      initial=None if obj else {"fecha": timezone.localdate(), "responsable": request.user.nombre})
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Visita guardada.")
        return redirect("campo:visitas")
    return render(request, "campo/form.html", {
        "form": form, "titulo": "Editar visita" if obj else "Registrar visita a huerta",
        "subtitulo": "Módulo 1 · Huertas visitadas", "volver": reverse("campo:visitas"),
    })


@requiere_rol(*CAPTURA)
@require_POST
def visita_descartar(request, pk):
    v = get_object_or_404(VisitaHuerta.objects.de(request.empresa), pk=pk, estado=VisitaHuerta.Estado.PENDIENTE)
    v.estado = VisitaHuerta.Estado.DESCARTADA
    v.save(update_fields=["estado"])
    messages.info(request, f"Visita a {v.huerta} marcada como «No se programa».")
    return redirect("campo:visitas")


# ----------------------------------------------------------------- Módulo 2: Programación de cortes

@requiere_empresa
def cortes(request):
    qs = Corte.objects.de(request.empresa).select_related("huerta", "productor", "cuadrilla", "transportista")
    conteo = dict(qs.values_list("estado").annotate(n=Count("id")))
    estado = request.GET.get("estado", "programado")
    if estado in Corte.Estado.values:
        qs = qs.filter(estado=estado)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(folio__icontains=q) | Q(huerta__nombre__icontains=q) | Q(productor__nombre__icontains=q))
    desde, hasta = request.GET.get("desde"), request.GET.get("hasta")
    if desde:
        qs = qs.filter(fecha_corte__gte=_fecha(desde, None) or date.min)
    if hasta:
        qs = qs.filter(fecha_corte__lte=_fecha(hasta, None) or date.max)
    if estado == "programado":
        qs = qs.order_by("fecha_corte", "folio")
    return render(request, "campo/cortes.html", {
        "cortes": qs[:500], "estado": estado, "tabs": _tabs(Corte.Estado.choices, conteo),
        "q": q, "desde": desde or "", "hasta": hasta or "",
    })


@requiere_rol(*CAPTURA)
def corte_nuevo(request):
    visita = None
    if request.GET.get("visita"):
        visita = get_object_or_404(VisitaHuerta.objects.de(request.empresa), pk=request.GET["visita"],
                                   estado=VisitaHuerta.Estado.PENDIENTE)
    inicial = {"fecha_corte": timezone.localdate() + timedelta(days=1)}
    if visita:
        inicial.update(huerta=visita.huerta_id, ubicacion=visita.huerta.ubicacion or visita.huerta.domicilio)

    form = ProgramacionForm(request.POST or None, empresa=request.empresa, initial=inicial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            corte = form.save(commit=False)
            corte.creado_por = request.user
            corte.visita = visita
            corte.save()
            if visita:
                visita.estado = VisitaHuerta.Estado.PROGRAMADA
                visita.save(update_fields=["estado"])
            registrar_cambio(request, corte, "programado")
        messages.success(request, f"Corte {corte.folio} programado. Ya puedes compartir la programación.")
        return redirect("campo:corte", corte.pk)
    return render(request, "campo/form.html", {
        "form": form, "titulo": "Programar corte", "volver": reverse("campo:cortes"),
        "subtitulo": f"Módulo 2 · Fase 1{' · desde la visita a ' + str(visita.huerta) if visita else ''}",
        "nota": "El folio del lote se genera al guardar.",
    })


def _corte(request, pk):
    return get_object_or_404(
        Corte.objects.de(request.empresa).select_related("huerta", "productor", "corredor", "cuadrilla", "transportista"),
        pk=pk,
    )


@requiere_empresa
def corte_detalle(request, pk):
    corte = _corte(request, pk)
    return render(request, "campo/corte_detalle.html", {
        "corte": corte, "editable": corte_editable(corte), "historial": historial_de(corte)[:50],
        "semana_cerrada": semana_cerrada(request.empresa, corte.fecha_corte),
    })


def _bloqueado(request, corte):
    if not corte_editable(corte):
        messages.error(request, "Este corte no se puede modificar: está cancelado o su semana está cerrada.")
        return redirect("campo:corte", corte.pk)
    return None


@requiere_rol(*CAPTURA)
def corte_editar(request, pk):
    corte = _corte(request, pk)
    if r := _bloqueado(request, corte):
        return r
    form = ProgramacionForm(request.POST or None, instance=corte, empresa=request.empresa)
    if request.method == "POST" and form.is_valid():
        form.save()
        if form.changed_data:
            registrar_cambio(request, corte, "programación editada", form)
        messages.success(request, "Programación actualizada.")
        return redirect("campo:corte", corte.pk)
    return render(request, "campo/form.html", {
        "form": form, "titulo": f"Editar programación {corte.folio}", "subtitulo": "Módulo 2 · Fase 1",
        "volver": reverse("campo:corte", args=[corte.pk]),
    })


@requiere_rol(*CAPTURA)
def corte_resultados(request, pk):
    corte = _corte(request, pk)
    if r := _bloqueado(request, corte):
        return r
    form = ResultadosForm(request.POST or None, instance=corte, empresa=request.empresa)
    if request.method == "POST" and form.is_valid():
        primera_vez = corte.estado == Corte.Estado.PROGRAMADO
        with transaction.atomic():
            corte = form.save(commit=False)
            corte.estado = Corte.Estado.CORTADO
            if primera_vez:
                corte.resultados_en = timezone.now()
            corte.save()
            registrar_cambio(request, corte, "resultados capturados" if primera_vez else "resultados editados", form,
                             extra={"Costo cuadrilla manual": ["", "Sí"]} if corte.costo_cuadrilla_manual else None)
        messages.success(request, f"Resultados del corte {corte.folio} guardados.")
        if form.aviso:
            messages.warning(request, form.aviso)
        return redirect("campo:corte", corte.pk)
    cfg = ConfiguracionCampo.de(request.empresa)
    return render(request, "campo/corte_resultados.html", {
        "form": form, "corte": corte, "cfg": cfg,
        "titulo": f"Resultados del corte {corte.folio}", "subtitulo": "Módulo 2 · Fase 2",
        "volver": reverse("campo:corte", args=[corte.pk]),
    })


@requiere_rol(*CAPTURA)
@require_POST
def corte_cancelar(request, pk):
    corte = _corte(request, pk)
    if corte.estado != Corte.Estado.PROGRAMADO or semana_cerrada(request.empresa, corte.fecha_corte):
        messages.error(request, "Solo se pueden cancelar cortes programados de una semana abierta.")
        return redirect("campo:corte", corte.pk)
    corte.estado = Corte.Estado.CANCELADO
    corte.save(update_fields=["estado", "actualizado"])
    registrar_cambio(request, corte, "cancelado", extra={"Motivo": ["", request.POST.get("motivo", "")[:200] or "—"]})
    messages.info(request, f"Corte {corte.folio} cancelado. El folio no se reutiliza.")
    return redirect("campo:cortes")


# ----------------------------------------------------------------- Módulo 3: Cuadrillas y fletes

@requiere_empresa
def cuadrillas_fletes(request):
    fecha = _fecha(request.GET.get("fecha"), timezone.localdate())
    inicio, fin = semana_de(request.empresa, fecha)
    return render(request, "campo/cuadrillas_fletes.html", {
        "inicio": inicio, "fin": fin,
        "anterior": inicio - timedelta(days=7), "siguiente": inicio + timedelta(days=7),
        "cerrada": semana_cerrada(request.empresa, inicio),
        "r": resumen_semana(request.empresa, inicio, fin),
        "cerradas": SemanaCerrada.objects.de(request.empresa).select_related("cerrada_por").order_by("-inicio")[:8],
    })


@requiere_rol(R.ADMIN)
@require_POST
def semana_cerrar(request):
    inicio, fin = semana_de(request.empresa, _fecha(request.POST.get("fecha"), timezone.localdate()))
    obj, creada = SemanaCerrada.objects.get_or_create(empresa=request.empresa, inicio=inicio,
                                                      defaults={"cerrada_por": request.user})
    if creada:
        registrar_cambio(request, obj, "semana cerrada", extra={"Semana": ["", f"{inicio:%d/%m/%Y} – {fin:%d/%m/%Y}"]})
        pendientes = Corte.objects.de(request.empresa).filter(estado=Corte.Estado.PROGRAMADO,
                                                              fecha_corte__range=(inicio, fin)).count()
        messages.success(request, f"Semana del {inicio:%d/%m} al {fin:%d/%m} cerrada. Sus cortes ya no se pueden editar.")
        if pendientes:
            messages.warning(request, f"Quedaron {pendientes} corte(s) programados sin resultados en esa semana.")
    return redirect(f"{reverse('campo:cuadrillas_fletes')}?fecha={inicio:%Y-%m-%d}")


@requiere_rol(R.ADMIN)
@require_POST
def semana_abrir(request):
    inicio, fin = semana_de(request.empresa, _fecha(request.POST.get("fecha"), timezone.localdate()))
    obj = SemanaCerrada.objects.de(request.empresa).filter(inicio=inicio).first()
    if obj:
        registrar_cambio(request, obj, "semana reabierta", extra={"Semana": ["", f"{inicio:%d/%m/%Y} – {fin:%d/%m/%Y}"]})
        obj.delete()
        messages.info(request, f"Semana del {inicio:%d/%m} al {fin:%d/%m} reabierta para correcciones.")
    return redirect(f"{reverse('campo:cuadrillas_fletes')}?fecha={inicio:%Y-%m-%d}")


# ----------------------------------------------------------------- Configuración

@requiere_rol(R.ADMIN)
def configuracion(request):
    cfg = ConfiguracionCampo.de(request.empresa)
    form = ConfiguracionForm(request.POST or None, instance=cfg)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Configuración guardada. Las nuevas tarifas aplican a los resultados que se capturen desde ahora.")
        return redirect("campo:configuracion")
    return render(request, "campo/configuracion.html", {"form": form})
