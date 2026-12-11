"""
Catálogos genéricos: una sola vista de lista y una de formulario para todos.
Para agregar un catálogo nuevo basta con añadir una entrada a CATALOGOS.
"""
from apps.operacion.models import Productor

from .models import Corredor, Cuadrilla, Huerta, Transportista

CATALOGOS = {
    "productores": {
        "modelo": Productor, "titulo": "Productores", "singular": "productor",
        "descripcion": "Dueños de las huertas.",
        "campos": ["nombre", "rfc", "telefono", "activo"],
        "columnas": [("Nombre", "nombre"), ("RFC", "rfc"), ("Teléfono", "telefono")],
    },
    "huertas": {
        "modelo": Huerta, "titulo": "Huertas", "singular": "huerta", "nuevo": "Nueva huerta",
        "descripcion": "Huertas de donde se corta fruta. Cada una pertenece a un productor.",
        "campos": ["nombre", "productor", "domicilio", "municipio", "ubicacion", "registro_senasica", "hectareas", "activo"],
        "columnas": [("Huerta", "nombre"), ("Productor", "productor"), ("Municipio", "municipio"), ("Registro SENASICA", "registro_senasica")],
        "relacionados": ["productor"],
    },
    "corredores": {
        "modelo": Corredor, "titulo": "Corredores", "singular": "corredor",
        "descripcion": "Intermediarios que consiguen la fruta.",
        "campos": ["nombre", "telefono", "activo"],
        "columnas": [("Nombre", "nombre"), ("Teléfono", "telefono")],
    },
    "cuadrillas": {
        "modelo": Cuadrilla, "titulo": "Cuadrillas", "singular": "cuadrilla", "nuevo": "Nueva cuadrilla",
        "descripcion": "Grupos de corte. El teléfono aparece en la programación que se comparte.",
        "campos": ["nombre", "responsable", "telefono", "activo"],
        "columnas": [("Cuadrilla", "nombre"), ("Jefe de cuadrilla", "responsable"), ("Teléfono", "telefono")],
    },
    "transportistas": {
        "modelo": Transportista, "titulo": "Transportistas", "singular": "transportista",
        "descripcion": "Choferes y camiones que llevan la fruta de la huerta al empaque.",
        "campos": ["nombre", "camion", "telefono", "activo"],
        "columnas": [("Chofer", "nombre"), ("Camión / placas", "camion"), ("Teléfono", "telefono")],
    },
}


def valor(obj, accesor):
    v = getattr(obj, accesor, "")
    return v() if callable(v) else v
