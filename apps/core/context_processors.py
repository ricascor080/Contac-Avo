"""Variables disponibles en todas las plantillas: menú filtrado por rol y semana en curso."""
from django.urls import reverse

from .menu import MENU


def erp(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}

    path = request.path
    secciones = []
    for titulo, items in MENU:
        visibles = []
        for item in items:
            roles = item.get("roles")
            if roles and not user.tiene_rol(*roles):
                continue
            if "url" in item:
                href = reverse(item["url"], args=item.get("args", []))
            else:
                href = reverse("core:modulo", args=[item["slug"]])
            activo = path == href if href == "/" else path.startswith(href)
            visibles.append({**item, "href": href, "activo": activo})
        if visibles:
            secciones.append({
                "titulo": titulo,
                "items": visibles,
                "activa": any(i["activo"] for i in visibles),
                # Secciones cuyos módulos aún no existen: empiezan plegadas
                "pendiente": all("slug" in i for i in visibles),
            })

    empresa = getattr(request, "empresa", None)
    semana = None
    if empresa:
        from django.utils import timezone

        from apps.campo.servicios import semana_cerrada, semana_de

        inicio, fin = semana_de(empresa, timezone.localdate())
        semana = {"inicio": inicio, "fin": fin, "cerrada": bool(semana_cerrada(empresa, inicio))}

    return {"menu": secciones, "empresa": empresa, "semana_actual": semana}
