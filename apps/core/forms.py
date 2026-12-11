from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from django.db.models import Q

from .models import Empresa, TenantModel

Usuario = get_user_model()


class TenantModelForm(forms.ModelForm):
    """
    Base para TODOS los formularios de datos de negocio:
    - Las listas desplegables (ForeignKey) solo muestran registros de la empresa activa
      (y solo activos, conservando el valor actual aunque se haya desactivado).
    - Al guardar asigna `empresa` automáticamente: nunca viene del navegador.
    Uso:  MiForm(request.POST or None, instance=obj, empresa=request.empresa)
    """

    def __init__(self, *args, empresa, **kwargs):
        self.empresa = empresa
        super().__init__(*args, **kwargs)
        for nombre, campo in self.fields.items():
            if not isinstance(campo, forms.ModelChoiceField):
                continue
            modelo = campo.queryset.model
            if not issubclass(modelo, TenantModel):
                continue
            qs = modelo.objects.de(empresa)
            if hasattr(modelo, "activo"):
                actual = getattr(self.instance, f"{nombre}_id", None)
                qs = qs.filter(Q(activo=True) | Q(pk=actual))
            campo.queryset = qs

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.empresa = self.empresa
        if commit:
            obj.save()
            self.save_m2m()
        return obj


class EmpresaForm(forms.ModelForm):
    class Meta:
        model = Empresa
        fields = ["nombre", "razon_social", "rfc", "giro", "temporada", "activa"]

    def clean_rfc(self):
        return self.cleaned_data["rfc"].strip().upper()


class NuevaEmpresaForm(EmpresaForm):
    """Alta de empresa + su primer usuario administrador, en un solo paso."""

    admin_nombre = forms.CharField(label="Nombre del administrador", max_length=150)
    admin_email = forms.EmailField(label="Email del administrador")
    admin_password = forms.CharField(label="Contraseña inicial", widget=forms.PasswordInput, strip=False)

    class Meta(EmpresaForm.Meta):
        fields = ["nombre", "razon_social", "rfc", "giro", "temporada"]

    def clean_admin_email(self):
        email = self.cleaned_data["admin_email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe un usuario con ese email.")
        return email

    def clean(self):
        data = super().clean()
        pwd = data.get("admin_password")
        if pwd:
            try:
                validate_password(pwd)
            except forms.ValidationError as e:
                self.add_error("admin_password", e)
        return data
