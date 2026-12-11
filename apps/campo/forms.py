from decimal import Decimal

from django import forms

from apps.core.forms import TenantModelForm

from .models import ConfiguracionCampo, Corte, VisitaHuerta
from .servicios import calcular_costo_cuadrilla, semana_cerrada


class Fecha(forms.DateInput):
    input_type = "date"

    def __init__(self, **kw):
        super().__init__(format="%Y-%m-%d", **kw)


class VisitaForm(TenantModelForm):
    class Meta:
        model = VisitaHuerta
        fields = ["fecha", "huerta", "responsable", "toneladas_aprox", "notas"]
        widgets = {"fecha": Fecha(), "notas": forms.Textarea(attrs={"rows": 3})}


class SemanaAbiertaMixin:
    """Impide guardar un corte con fecha dentro de una semana cerrada."""

    def clean_fecha_corte(self):
        fecha = self.cleaned_data["fecha_corte"]
        if semana_cerrada(self.empresa, fecha):
            raise forms.ValidationError("Esa semana ya está cerrada. Pide al administrador que la reabra.")
        return fecha


class ProgramacionForm(SemanaAbiertaMixin, TenantModelForm):
    """Fase 1: programación del corte."""

    class Meta:
        model = Corte
        fields = ["fecha_corte", "huerta", "corredor", "tipo_corte", "ubicacion", "bascula", "punto_reunion",
                  "cuadrilla", "transportista", "dias_plazo", "notas"]
        widgets = {"fecha_corte": Fecha(), "notas": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"ubicacion": "Si se deja vacía se toma la de la huerta."}

    def save(self, commit=True):
        corte = super().save(commit=False)
        corte.productor_id = corte.huerta.productor_id  # el productor siempre es el dueño de la huerta
        if not corte.ubicacion:
            corte.ubicacion = corte.huerta.ubicacion or corte.huerta.domicilio
        if commit:
            corte.save()
        return corte


class ResultadosForm(TenantModelForm):
    """Fase 2: resultados del corte. El costo de cuadrilla se sugiere con las tarifas configuradas."""

    class Meta:
        model = Corte
        fields = ["cajas", "kg_netos", "precio_kg", "nota_bascula", "modalidad_cuadrilla", "costo_cuadrilla", "costo_flete"]
        help_texts = {
            "costo_cuadrilla": "Se calcula solo con las tarifas de Configuración. Si lo cambias queda marcado como manual.",
            "costo_flete": "Monto acordado con el transportista.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in ("cajas", "kg_netos", "precio_kg", "modalidad_cuadrilla", "costo_flete"):
            self.fields[nombre].required = True
        self.fields["modalidad_cuadrilla"].choices = Corte.Modalidad.choices
        self.fields["modalidad_cuadrilla"].widget = forms.RadioSelect(choices=Corte.Modalidad.choices)
        self.cfg = ConfiguracionCampo.de(self.empresa)
        self.aviso = ""

    def clean(self):
        data = super().clean()
        for campo in ("kg_netos", "precio_kg", "costo_flete", "costo_cuadrilla"):
            v = data.get(campo)
            if v is not None and v < 0:
                self.add_error(campo, "No puede ser negativo.")
        if data.get("kg_netos") == 0:
            self.add_error("kg_netos", "Captura los kg netos de báscula.")

        modalidad = data.get("modalidad_cuadrilla")
        if modalidad:
            sugerido, self.aviso = calcular_costo_cuadrilla(self.cfg, modalidad, data.get("cajas"), data.get("kg_netos"))
            capturado = data.get("costo_cuadrilla")
            if capturado is None:
                data["costo_cuadrilla"] = sugerido
                self.manual = False
            else:
                self.manual = capturado.quantize(Decimal("0.01")) != sugerido
        return data

    def save(self, commit=True):
        corte = super().save(commit=False)
        corte.costo_cuadrilla_manual = getattr(self, "manual", False)
        if commit:
            corte.save()
        return corte


class ConfiguracionForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionCampo
        exclude = ["empresa"]

    def clean_prefijo_folio(self):
        p = self.cleaned_data["prefijo_folio"].strip().upper()
        if not p.isalnum():
            raise forms.ValidationError("Solo letras y números.")
        return p
