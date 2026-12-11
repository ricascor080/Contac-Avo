"""
Registro del historial de cambios.

    registrar_cambio(request, corte, "editado", form)   # guarda campo: antes -> después
    registrar_cambio(request, corte, "creado")
    historial_de(corte)                                 # lista para mostrar en pantalla
"""
from decimal import Decimal

from django import forms
from django.db import models

from .models import Cambio


def _texto(valor):
    if valor is None or valor == "":
        return "—"
    if isinstance(valor, models.Model):
        return str(valor)
    if isinstance(valor, Decimal):
        return f"{valor:,.2f}"
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    return str(valor)


def registrar_cambio(request, obj, accion, form=None, extra=None):
    detalle = {}
    if form is not None:
        for nombre in form.changed_data:
            campo = form.fields[nombre]
            antes = form.initial.get(nombre)
            if isinstance(campo, forms.ModelChoiceField) and antes is not None:
                antes = campo.queryset.model._default_manager.filter(pk=antes).first() or antes
            detalle[str(campo.label or nombre)] = [_texto(antes), _texto(form.cleaned_data.get(nombre))]
    if extra:
        detalle.update(extra)
    return Cambio.objects.create(
        empresa=obj.empresa,
        usuario=request.user if request.user.is_authenticated else None,
        modelo=obj._meta.model_name,
        objeto_id=obj.pk,
        accion=accion,
        detalle=detalle,
    )


def historial_de(obj):
    return Cambio.objects.filter(
        empresa=obj.empresa, modelo=obj._meta.model_name, objeto_id=obj.pk
    ).select_related("usuario")
