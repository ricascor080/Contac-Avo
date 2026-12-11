"""
Catálogo de productores (dueños de las huertas).

Los modelos de empaque (clasificación, palets, materiales, despacho) se agregarán
aquí cuando se construyan los módulos 5 y 6 (ver docs §9).
"""
from django.db import models

from apps.core.models import TenantModel


class Productor(TenantModel):
    nombre = models.CharField(max_length=200)
    rfc = models.CharField("RFC", max_length=13, blank=True)
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "productores"

    def __str__(self):
        return self.nombre
