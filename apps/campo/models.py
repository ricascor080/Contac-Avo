"""
Módulos de campo (ver docs §9):
  Catálogos ........ Huerta, Corredor, Cuadrilla, Transportista (+ Productor en apps.operacion)
  Módulo 1 ......... VisitaHuerta        (huertas visitadas)
  Módulo 2 ......... Corte               (programación = fase 1, resultados = fase 2) -> es el LOTE
  Módulo 3 ......... vista semanal de Corte + SemanaCerrada
  Configuración .... ConfiguracionCampo  (tarifas de cuadrilla, inicio de semana, prefijo de folio)
"""
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, models, transaction

from apps.core.models import Empresa, TenantModel

KG = {"max_digits": 12, "decimal_places": 2}
MXN = {"max_digits": 14, "decimal_places": 2}


# ----------------------------------------------------------------- Catálogos

class CatalogoBase(TenantModel):
    nombre = models.CharField(max_length=150)
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Corredor(CatalogoBase):
    class Meta(CatalogoBase.Meta):
        verbose_name_plural = "corredores"


class Cuadrilla(CatalogoBase):
    responsable = models.CharField("jefe de cuadrilla", max_length=150, blank=True)


class Transportista(CatalogoBase):
    """Chofer + camión que mueve la fruta de la huerta al empaque."""

    nombre = models.CharField("chofer", max_length=150)
    camion = models.CharField("camión / placas", max_length=80, blank=True)

    def __str__(self):
        return f"{self.nombre} · {self.camion}" if self.camion else self.nombre


class Huerta(TenantModel):
    nombre = models.CharField(max_length=150)
    productor = models.ForeignKey("operacion.Productor", on_delete=models.PROTECT, related_name="huertas")
    domicilio = models.CharField(max_length=255, blank=True)
    municipio = models.CharField(max_length=100, blank=True)
    ubicacion = models.CharField("ubicación (liga de mapa o coordenadas)", max_length=255, blank=True)
    registro_senasica = models.CharField("registro SENASICA", max_length=50, blank=True,
                                         help_text="Obligatorio para fruta de exportación a EE. UU.")
    hectareas = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


# ----------------------------------------------------------------- Configuración

class ConfiguracionCampo(models.Model):
    """
    Parámetros por empresa. Las tarifas de cuadrilla son PROVISIONALES hasta
    confirmarlas con el cliente (docs §9.0 "Supuestos").
    """

    class Dia(models.IntegerChoices):
        LUNES = 0, "Lunes"
        MARTES = 1, "Martes"
        MIERCOLES = 2, "Miércoles"
        JUEVES = 3, "Jueves"
        VIERNES = 4, "Viernes"
        SABADO = 5, "Sábado"
        DOMINGO = 6, "Domingo"

    empresa = models.OneToOneField(Empresa, on_delete=models.CASCADE, related_name="config_campo")
    prefijo_folio = models.CharField("prefijo del folio de corte", max_length=5, default="C")
    dia_inicio_semana = models.PositiveSmallIntegerField("la semana inicia el", choices=Dia.choices, default=Dia.LUNES)

    precio_caja = models.DecimalField("por caja: $ por caja", **MXN, default=Decimal("22.00"))
    vehiculo_caja = models.DecimalField("por caja: apoyo de vehículo", **MXN, default=Decimal("2500.00"))
    precio_kilo = models.DecimalField("por kilo: $ por kg", max_digits=8, decimal_places=4, default=Decimal("1.40"))
    vehiculo_kilo = models.DecimalField("por kilo: apoyo de vehículo", **MXN, default=Decimal("0.00"))
    tarifa_dia = models.DecimalField("por día: tarifa", **MXN, default=Decimal("500.00"))
    vehiculo_dia = models.DecimalField("por día: apoyo de vehículo", **MXN, default=Decimal("2500.00"))
    kg_minimo_dia = models.DecimalField("por día: kg mínimos", **KG, default=Decimal("4200.00"))

    class Meta:
        verbose_name = "configuración de campo"

    @classmethod
    def de(cls, empresa):
        obj, _ = cls.objects.get_or_create(empresa=empresa)
        return obj


class Consecutivo(models.Model):
    """Contador de folios por empresa/serie/año. Garantiza folios únicos aunque dos usuarios guarden a la vez."""

    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="+")
    serie = models.CharField(max_length=10)
    anio = models.PositiveIntegerField()
    ultimo = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["empresa", "serie", "anio"], name="consecutivo_unico")]

    @classmethod
    def siguiente(cls, empresa, serie, anio):
        with transaction.atomic():
            try:
                with transaction.atomic():
                    cls.objects.get_or_create(empresa=empresa, serie=serie, anio=anio)
            except IntegrityError:  # otro usuario lo creó al mismo tiempo
                pass
            fila = cls.objects.select_for_update().get(empresa=empresa, serie=serie, anio=anio)
            fila.ultimo += 1
            fila.save(update_fields=["ultimo"])
            return fila.ultimo


# ----------------------------------------------------------------- Módulo 1

class VisitaHuerta(TenantModel):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        PROGRAMADA = "programada", "Programada"
        DESCARTADA = "descartada", "No se programa"

    fecha = models.DateField()
    huerta = models.ForeignKey(Huerta, on_delete=models.PROTECT, related_name="visitas")
    responsable = models.CharField("responsable de la visita", max_length=150)
    toneladas_aprox = models.DecimalField("toneladas aprox.", max_digits=10, decimal_places=2)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    notas = models.TextField(blank=True)

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "visita a huerta"


# ----------------------------------------------------------------- Módulo 2 (el LOTE)

class Corte(TenantModel):
    """
    Un corte programado = un LOTE. Folio único desde la programación.
    Fase 1 (programación) -> estado PROGRAMADO.
    Fase 2 (resultados: kg, cajas, precio, cuadrilla, flete) -> estado CORTADO.
    Las siguientes etapas (clasificado, documentado, pagado) se agregan con sus módulos.
    """

    class Estado(models.TextChoices):
        PROGRAMADO = "programado", "Programado"
        CORTADO = "cortado", "Cortado"
        CANCELADO = "cancelado", "Cancelado"

    class Modalidad(models.TextChoices):
        CAJA = "caja", "Por caja"
        KILO = "kilo", "Por kilo"
        DIA = "dia", "Por día"

    folio = models.CharField(max_length=20, editable=False)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PROGRAMADO)
    visita = models.ForeignKey(VisitaHuerta, on_delete=models.SET_NULL, null=True, blank=True, related_name="cortes")

    # Fase 1: programación
    fecha_corte = models.DateField("fecha de corte")
    huerta = models.ForeignKey(Huerta, on_delete=models.PROTECT, related_name="cortes")
    productor = models.ForeignKey("operacion.Productor", on_delete=models.PROTECT, related_name="cortes", editable=False)
    corredor = models.ForeignKey(Corredor, on_delete=models.PROTECT, null=True, blank=True, related_name="cortes")
    tipo_corte = models.CharField("tipo de corte", max_length=60, blank=True)
    ubicacion = models.CharField("ubicación de la huerta", max_length=255, blank=True)
    bascula = models.CharField("báscula", max_length=120, blank=True)
    punto_reunion = models.CharField("punto de reunión", max_length=255, blank=True)
    cuadrilla = models.ForeignKey(Cuadrilla, on_delete=models.PROTECT, null=True, blank=True, related_name="cortes")
    transportista = models.ForeignKey(Transportista, on_delete=models.PROTECT, null=True, blank=True,
                                      related_name="cortes", verbose_name="camión / chofer")
    dias_plazo = models.PositiveSmallIntegerField("días de plazo de pago", null=True, blank=True)
    notas = models.TextField(blank=True)

    # Fase 2: resultados del corte
    cajas = models.PositiveIntegerField("# cajas cortadas", null=True, blank=True)
    kg_netos = models.DecimalField("kg netos", **KG, null=True, blank=True)
    precio_kg = models.DecimalField("precio por kg", max_digits=10, decimal_places=2, null=True, blank=True)
    nota_bascula = models.CharField("# nota de báscula", max_length=40, blank=True)
    modalidad_cuadrilla = models.CharField("pago de cuadrilla", max_length=5, choices=Modalidad.choices, blank=True)
    costo_cuadrilla = models.DecimalField("costo de cuadrilla", **MXN, null=True, blank=True)
    costo_cuadrilla_manual = models.BooleanField(default=False, editable=False)
    costo_flete = models.DecimalField("costo de flete", **MXN, null=True, blank=True)
    resultados_en = models.DateTimeField(null=True, blank=True, editable=False)

    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                   related_name="+", editable=False)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-fecha_corte", "-id"]
        constraints = [models.UniqueConstraint(fields=["empresa", "folio"], name="corte_folio_unico")]

    def __str__(self):
        return self.folio

    def save(self, *args, **kwargs):
        if self.huerta_id and not self.productor_id:
            self.productor_id = self.huerta.productor_id
        if not self.folio:
            cfg = ConfiguracionCampo.de(self.empresa)
            anio = self.fecha_corte.year
            n = Consecutivo.siguiente(self.empresa, cfg.prefijo_folio, anio)
            self.folio = f"{cfg.prefijo_folio}-{anio}-{n:04d}"
        super().save(*args, **kwargs)

    @property
    def importe_fruta(self):
        if self.kg_netos is None or self.precio_kg is None:
            return None
        return (self.kg_netos * self.precio_kg).quantize(Decimal("0.01"))

    @property
    def costo_total_campo(self):
        return (self.costo_cuadrilla or 0) + (self.costo_flete or 0)


class SemanaCerrada(TenantModel):
    """Si existe un registro para la semana, está CERRADA: sus cortes no se pueden editar."""

    inicio = models.DateField()
    cerrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    cerrada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["empresa", "inicio"], name="semana_cerrada_unica")]
