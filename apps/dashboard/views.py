from datetime import date

from django.shortcuts import render

from apps.core.permisos import requiere_empresa

from .servicios import indicadores


@requiere_empresa
def inicio(request):
    try:
        fecha = date.fromisoformat(request.GET.get("fecha", ""))
    except ValueError:
        fecha = None
    return render(request, "dashboard/inicio.html", {"k": indicadores(request.empresa, fecha)})
