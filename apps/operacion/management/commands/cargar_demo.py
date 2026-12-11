"""
Carga datos de demostración:  python manage.py cargar_demo [--reset]

Crea un superadmin, dos empresas (para probar el aislamiento entre tenants),
sus usuarios, catálogos, visitas y cortes de la semana actual y la anterior. Es idempotente: si ya
existen, no duplica. Con --reset borra los datos operativos demo y los recrea.
"""
from datetime import timedelta
from decimal import Decimal as D

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Usuario
from apps.campo.models import (
    ConfiguracionCampo, Consecutivo, Corredor, Corte, Cuadrilla, Huerta, SemanaCerrada, Transportista, VisitaHuerta,
)
from apps.campo.servicios import calcular_costo_cuadrilla, inicio_semana
from apps.core.models import Cambio, Empresa
from apps.operacion.models import Productor

PASSWORD_DEMO = "Avocontrol2026!"
R = Usuario.Rol

EMPRESAS = [
    {
        "slug": "valle-uruapan",
        "nombre": "Aguacates Selectos del Valle de Uruapan",
        "razon_social": "Aguacates Selectos del Valle de Uruapan, S.A. de C.V.",
        "rfc": "ASV150312AB1",
        "usuarios": [
            ("admin@valleuruapan.mx", "José Toledo Bernal", R.ADMIN),
            ("operador@valleuruapan.mx", "Lucía Pérez Campos", R.OPERADOR),
            ("consulta@valleuruapan.mx", "Contador Externo", R.CONSULTA),
        ],
    },
    {
        "slug": "empacadora-los-reyes",
        "nombre": "Empacadora Los Reyes",
        "razon_social": "Empacadora Los Reyes, S. de R.L. de C.V.",
        "rfc": "ELR180905QX2",
        "usuarios": [("admin@losreyes.mx", "Andrea Villaseñor", R.ADMIN)],
    },
]


class Command(BaseCommand):
    help = "Carga empresas, usuarios y operación de demostración."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Borra y recrea la operación demo")

    @transaction.atomic
    def handle(self, *args, reset=False, **opts):
        hoy = timezone.localdate()
        if not Usuario.objects.filter(email="superadmin@avocontrol.mx").exists():
            Usuario.objects.create_superuser("superadmin@avocontrol.mx", PASSWORD_DEMO)

        for datos in EMPRESAS:
            empresa, creada = Empresa.objects.get_or_create(
                slug=datos["slug"],
                defaults={"nombre": datos["nombre"], "razon_social": datos["razon_social"],
                          "rfc": datos["rfc"], "temporada": hoy.year},
            )
            for email, nombre, rol in datos["usuarios"]:
                if not Usuario.objects.filter(email=email).exists():
                    Usuario.objects.create_user(email, PASSWORD_DEMO, nombre=nombre, empresa=empresa, rol=rol)

            if reset:
                self._borrar_operacion(empresa)
            if reset or not Huerta.objects.de(empresa).exists():
                if datos["slug"] == "valle-uruapan":
                    self._campo_uruapan(empresa, hoy)
                else:
                    self._campo_los_reyes(empresa, hoy)

        self.stdout.write(self.style.SUCCESS("Datos demo listos."))
        self.stdout.write(f"  Contraseña de todos los usuarios demo: {PASSWORD_DEMO}")
        self.stdout.write("  superadmin@avocontrol.mx · admin@valleuruapan.mx · operador@valleuruapan.mx")
        self.stdout.write("  consulta@valleuruapan.mx · admin@losreyes.mx")

    def _borrar_operacion(self, e):
        Cambio.objects.filter(empresa=e).delete()
        SemanaCerrada.objects.de(e).delete()
        Corte.objects.de(e).delete()
        VisitaHuerta.objects.de(e).delete()
        Huerta.objects.de(e).delete()
        for modelo in (Corredor, Cuadrilla, Transportista):
            modelo.objects.de(e).delete()
        Consecutivo.objects.filter(empresa=e).delete()
        Productor.objects.de(e).delete()

    def _campo_uruapan(self, e, hoy):
        """Catálogos, visitas y cortes de la semana actual y la anterior (módulos 1-3)."""
        p1 = Productor.objects.create(empresa=e, nombre="Rancho El Durazno, S.P.R.", rfc="RDU090101AA1", telefono="452 123 4501")
        p2 = Productor.objects.create(empresa=e, nombre="Huertas Tancítaro S.P.R. de R.L.", rfc="HTA110505BB2", telefono="425 555 0192")
        p3 = Productor.objects.create(empresa=e, nombre="María Guadalupe Ruiz Alcalá", rfc="RUAG800212CC3", telefono="354 552 7781")

        h1 = Huerta.objects.create(empresa=e, nombre="El Durazno", productor=p1, municipio="Uruapan",
                                   domicilio="Camino a Jicalán km 4, Uruapan, Mich.", registro_senasica="MX-UR-0142",
                                   ubicacion="https://maps.google.com/?q=19.3740,-102.0760", hectareas=D("18.50"))
        h2 = Huerta.objects.create(empresa=e, nombre="La Cofradía", productor=p2, municipio="Tancítaro",
                                   domicilio="Brecha La Cofradía s/n, Tancítaro, Mich.", registro_senasica="MX-TA-0877",
                                   hectareas=D("32.00"))
        h3 = Huerta.objects.create(empresa=e, nombre="Los Pinos", productor=p3, municipio="Peribán",
                                   domicilio="Rancho Los Pinos, Peribán, Mich.", hectareas=D("9.75"))
        Huerta.objects.create(empresa=e, nombre="El Zapote", productor=p1, municipio="Uruapan", domicilio="Col. El Zapote")

        corr = Corredor.objects.create(empresa=e, nombre="Martín Equihua", telefono="452 100 2233")
        c1 = Cuadrilla.objects.create(empresa=e, nombre="Los Gallos", responsable="Juan Pérez", telefono="452 300 1122")
        c2 = Cuadrilla.objects.create(empresa=e, nombre="San Lorenzo", responsable="Pedro Chávez", telefono="452 300 4455")
        t1 = Transportista.objects.create(empresa=e, nombre="Ramón Díaz", camion="Torton · PLC-1234", telefono="452 410 9090")
        t2 = Transportista.objects.create(empresa=e, nombre="Esteban Ruiz", camion="Rabón · GHT-889", telefono="452 410 7788")

        V = VisitaHuerta.Estado
        VisitaHuerta.objects.create(empresa=e, fecha=hoy - timedelta(days=5), huerta=h2, responsable="Lucía Pérez",
                                    toneladas_aprox=D("15"), notas="Pendiente confirmar precio con el corredor.")
        VisitaHuerta.objects.create(empresa=e, fecha=hoy, huerta=Huerta.objects.de(e).get(nombre="El Zapote"),
                                    responsable="José Toledo", toneladas_aprox=D("12"), notas="Fruta con buen tamaño, revisar en 3 días.")
        VisitaHuerta.objects.create(empresa=e, fecha=hoy - timedelta(days=1), huerta=h3, responsable="José Toledo",
                                    toneladas_aprox=D("6"), estado=V.DESCARTADA, notas="Fruta todavía chica; volver en dos semanas.")
        v1 = VisitaHuerta.objects.create(empresa=e, fecha=hoy - timedelta(days=9), huerta=h1, responsable="José Toledo",
                                         toneladas_aprox=D("20"), estado=V.PROGRAMADA)

        cfg = ConfiguracionCampo.de(e)
        admin = Usuario.objects.filter(empresa=e, rol=R.ADMIN).first()
        lunes = inicio_semana(hoy, cfg.dia_inicio_semana)
        M = Corte.Modalidad
        planes = [
            # (fecha, huerta, cuadrilla, transportista, resultados: (cajas, kg, precio, modalidad, flete) o None)
            (lunes - timedelta(days=6), h1, c1, t1, (520, "10450.00", "32.00", M.CAJA, "3800.00"), v1),
            (lunes - timedelta(days=4), h2, c2, t2, (410, "8320.50", "31.50", M.KILO, "4200.00"), None),
            (lunes, h2, c1, t1, (230, "4890.00", "33.00", M.DIA, "4200.00"), None),
            (lunes + timedelta(days=1) if hoy > lunes else lunes, h1, c2, t2, (300, "6120.00", "32.50", M.CAJA, "3800.00"), None),
            (hoy + timedelta(days=1), h2, c1, t1, None, None),
            (hoy + timedelta(days=2), h3, c2, t2, None, None),
            (hoy - timedelta(days=1), h1, c1, t2, None, None),
        ]
        for fecha, huerta, cua, tra, res, visita in planes:
            corte = Corte(empresa=e, fecha_corte=fecha, huerta=huerta, corredor=corr, tipo_corte="Exportación",
                          ubicacion=huerta.ubicacion or huerta.domicilio, bascula="Báscula del empaque",
                          punto_reunion="Gasolinera salida a Tancítaro, 6:00 a.m.", cuadrilla=cua, transportista=tra,
                          dias_plazo=8, creado_por=admin, visita=visita)
            if res:
                cajas, kg, precio, modalidad, flete = res
                corte.cajas, corte.kg_netos, corte.precio_kg = cajas, D(kg), D(precio)
                corte.modalidad_cuadrilla, corte.costo_flete = modalidad, D(flete)
                corte.costo_cuadrilla, _ = calcular_costo_cuadrilla(cfg, modalidad, cajas, D(kg))
                corte.estado = Corte.Estado.CORTADO
                corte.resultados_en = timezone.now()
            corte.save()
        SemanaCerrada.objects.create(empresa=e, inicio=lunes - timedelta(days=7), cerrada_por=admin)

    def _campo_los_reyes(self, e, hoy):
        """Datos mínimos de la segunda empresa (sirven para comprobar el aislamiento)."""
        p = Productor.objects.create(empresa=e, nombre="Huerta La Cañada (productor)")
        h = Huerta.objects.create(empresa=e, nombre="La Cañada", productor=p, municipio="Los Reyes")
        Corte.objects.create(empresa=e, fecha_corte=hoy, huerta=h, estado=Corte.Estado.CORTADO, cajas=100,
                             kg_netos=D("2100.00"), precio_kg=D("30.00"), modalidad_cuadrilla=Corte.Modalidad.CAJA,
                             costo_cuadrilla=D("4700.00"), costo_flete=D("2500.00"))
