"""
Definición del menú lateral, ordenado según el flujo del proceso (ver docs §9).

Para agregar un módulo nuevo:
  1. Agrega aquí su entrada (url = nombre de ruta de Django [+ args], o slug = módulo en construcción).
  2. Cuando el módulo exista, cambia `slug` por `url`.
`roles` vacío = visible para todos los roles.
"""

ADMIN = ("admin",)

MENU = [
    ("General", [
        {"label": "Dashboard", "icon": "dashboard", "url": "dashboard:inicio"},
        {"label": "Configuración", "icon": "sliders", "url": "campo:configuracion", "roles": ADMIN},
    ]),
    ("Catálogos", [
        {"label": "Productores", "icon": "users", "url": "campo:catalogo", "args": ["productores"]},
        {"label": "Huertas", "icon": "sprout", "url": "campo:catalogo", "args": ["huertas"]},
        {"label": "Corredores", "icon": "user", "url": "campo:catalogo", "args": ["corredores"]},
        {"label": "Cuadrillas", "icon": "users", "url": "campo:catalogo", "args": ["cuadrillas"]},
        {"label": "Transportistas", "icon": "truck", "url": "campo:catalogo", "args": ["transportistas"]},
        {"label": "Clientes", "icon": "user", "slug": "clientes"},
    ]),
    ("Campo", [
        {"label": "1. Huertas visitadas", "icon": "map", "url": "campo:visitas"},
        {"label": "2. Programación de cortes", "icon": "calendar", "url": "campo:cortes"},
        {"label": "3. Cuadrillas y fletes", "icon": "scale", "url": "campo:cuadrillas_fletes"},
    ]),
    ("Empaque", [
        {"label": "4. Facturación", "icon": "receipt", "slug": "facturacion"},
        {"label": "5. Operaciones empaque", "icon": "box", "slug": "operaciones-empaque"},
    ]),
    ("Almacén y despacho", [
        {"label": "6.1 Materiales", "icon": "package", "slug": "materiales"},
        {"label": "6.2 Acomodo de tarimas", "icon": "snowflake", "slug": "acomodo-tarimas"},
        {"label": "6.3 Despacho y embarque", "icon": "ship", "slug": "despacho-embarque"},
    ]),
    ("Resultados", [
        {"label": "7. Cierre semanal", "icon": "calculator", "slug": "cierre-semanal"},
    ]),
    ("Administración", [
        {"label": "Usuarios", "icon": "shield", "url": "accounts:usuarios", "roles": ADMIN},
        {"label": "Bitácora de accesos", "icon": "history", "url": "accounts:bitacora", "roles": ADMIN},
    ]),
]

# Módulos aún no construidos: slug -> título (se usa en la página "en construcción").
MODULOS_PENDIENTES = {
    item["slug"]: item["label"]
    for _, items in MENU
    for item in items
    if "slug" in item
}
