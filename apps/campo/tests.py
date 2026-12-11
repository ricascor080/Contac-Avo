"""Pruebas de los módulos de campo (1-3):  python manage.py test apps.campo"""
import io
from datetime import date, timedelta
from decimal import Decimal as D

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Cambio, Empresa
from apps.operacion.models import Productor

from .models import ConfiguracionCampo, Corte, Cuadrilla, Huerta, SemanaCerrada, VisitaHuerta
from .servicios import calcular_costo_cuadrilla, inicio_semana

PWD = "Avocontrol2026!"


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", stdout=io.StringIO())
        cls.e = Empresa.objects.get(slug="valle-uruapan")
        cls.otra = Empresa.objects.get(slug="empacadora-los-reyes")
        cls.huerta = Huerta.objects.de(cls.e).get(nombre="La Cofradía")
        p = Productor.objects.create(empresa=cls.otra, nombre="Productor ajeno")
        cls.huerta_ajena = Huerta.objects.create(empresa=cls.otra, nombre="Huerta ajena", productor=p)

    def entrar(self, email="operador@valleuruapan.mx"):
        self.client.post(reverse("accounts:login"), {"email": email, "password": PWD})

    def programar(self, **extra):
        datos = {"fecha_corte": (timezone.localdate() + timedelta(days=2)).isoformat(), "huerta": self.huerta.pk}
        datos.update(extra)
        return self.client.post(reverse("campo:corte_nuevo"), datos)


class CostoCuadrillaTests(TestCase):
    def setUp(self):
        self.cfg = ConfiguracionCampo()  # valores por defecto, sin guardar

    def test_por_caja(self):
        self.assertEqual(calcular_costo_cuadrilla(self.cfg, "caja", cajas=100)[0], D("4700.00"))  # 100×22 + 2500

    def test_por_kilo(self):
        self.assertEqual(calcular_costo_cuadrilla(self.cfg, "kilo", kg=D("5000"))[0], D("7000.00"))  # 5000×1.40

    def test_por_dia_con_aviso_bajo_minimo(self):
        monto, aviso = calcular_costo_cuadrilla(self.cfg, "dia", kg=D("3000"))
        self.assertEqual(monto, D("3000.00"))  # 500 + 2500
        self.assertIn("mínimo", aviso)

    def test_inicio_semana(self):
        self.assertEqual(inicio_semana(date(2026, 12, 10), 0), date(2026, 12, 7))   # jueves -> lunes
        self.assertEqual(inicio_semana(date(2026, 12, 10), 5), date(2026, 12, 5))   # semana sábado-viernes


class ProgramacionTests(Base):
    def test_folio_unico_consecutivo(self):
        self.entrar()
        self.programar()
        self.programar()
        a, b = Corte.objects.de(self.e).order_by("-id")[:2]
        self.assertNotEqual(a.folio, b.folio)
        self.assertEqual(int(a.folio.split("-")[-1]), int(b.folio.split("-")[-1]) + 1)
        self.assertEqual(a.productor, self.huerta.productor)  # productor sale de la huerta
        self.assertTrue(Cambio.objects.filter(modelo="corte", objeto_id=a.pk, accion="programado").exists())

    def test_no_puede_elegir_huerta_de_otra_empresa(self):
        self.entrar()
        n = Corte.objects.count()
        r = self.programar(huerta=self.huerta_ajena.pk)
        self.assertEqual(r.status_code, 200)  # formulario con error, no guarda
        self.assertEqual(Corte.objects.count(), n)

    def test_no_ve_cortes_de_otra_empresa(self):
        ajeno = Corte.objects.create(empresa=self.otra, fecha_corte=timezone.localdate(), huerta=self.huerta_ajena)
        self.entrar()
        self.assertEqual(self.client.get(reverse("campo:corte", args=[ajeno.pk])).status_code, 404)

    def test_consulta_no_programa(self):
        self.entrar("consulta@valleuruapan.mx")
        self.assertEqual(self.programar().status_code, 403)

    def test_programar_desde_visita_la_marca_programada(self):
        v = VisitaHuerta.objects.de(self.e).filter(estado="pendiente").first()
        self.entrar()
        self.client.post(f"{reverse('campo:corte_nuevo')}?visita={v.pk}",
                         {"fecha_corte": timezone.localdate().isoformat(), "huerta": v.huerta_id})
        v.refresh_from_db()
        self.assertEqual(v.estado, "programada")


class ResultadosTests(Base):
    def setUp(self):
        self.entrar()
        self.programar()
        self.corte = Corte.objects.de(self.e).order_by("-id").first()
        self.url = reverse("campo:corte_resultados", args=[self.corte.pk])

    def datos(self, **extra):
        d = {"cajas": 200, "kg_netos": "4100.00", "precio_kg": "30.00", "modalidad_cuadrilla": "caja",
             "costo_cuadrilla": "", "costo_flete": "3500.00"}
        d.update(extra)
        return d

    def test_costo_sugerido_y_estado_cortado(self):
        self.client.post(self.url, self.datos())
        self.corte.refresh_from_db()
        self.assertEqual(self.corte.estado, "cortado")
        self.assertEqual(self.corte.costo_cuadrilla, D("6900.00"))  # 200×22 + 2500
        self.assertFalse(self.corte.costo_cuadrilla_manual)
        self.assertEqual(self.corte.importe_fruta, D("123000.00"))

    def test_costo_manual_queda_marcado(self):
        self.client.post(self.url, self.datos(costo_cuadrilla="7000.00"))
        self.corte.refresh_from_db()
        self.assertEqual(self.corte.costo_cuadrilla, D("7000.00"))
        self.assertTrue(self.corte.costo_cuadrilla_manual)

    def test_semana_cerrada_bloquea_edicion(self):
        inicio = inicio_semana(self.corte.fecha_corte, 0)
        SemanaCerrada.objects.create(empresa=self.e, inicio=inicio)
        r = self.client.post(self.url, self.datos())
        self.assertRedirects(r, reverse("campo:corte", args=[self.corte.pk]))
        self.corte.refresh_from_db()
        self.assertEqual(self.corte.estado, "programado")

    def test_resumen_semanal_suma_el_corte(self):
        self.client.post(self.url, self.datos())
        r = self.client.get(reverse("campo:cuadrillas_fletes"), {"fecha": self.corte.fecha_corte.isoformat()})
        self.assertContains(r, self.corte.folio)
        self.assertGreaterEqual(r.context["r"]["totales"]["kg"], D("4100.00"))


class SemanaTests(Base):
    def test_solo_admin_cierra_semana(self):
        self.entrar()  # operador
        self.assertEqual(self.client.post(reverse("campo:semana_cerrar"), {"fecha": "2026-12-09"}).status_code, 403)

    def test_admin_cierra_y_reabre(self):
        self.entrar("admin@valleuruapan.mx")
        self.client.post(reverse("campo:semana_cerrar"), {"fecha": "2027-01-06"})
        self.assertTrue(SemanaCerrada.objects.de(self.e).filter(inicio=date(2027, 1, 4)).exists())
        self.client.post(reverse("campo:semana_abrir"), {"fecha": "2027-01-06"})
        self.assertFalse(SemanaCerrada.objects.de(self.e).filter(inicio=date(2027, 1, 4)).exists())


class CatalogoTests(Base):
    def test_alta_cuadrilla_queda_en_su_empresa(self):
        self.entrar()
        self.client.post(reverse("campo:catalogo_nuevo", args=["cuadrillas"]),
                         {"nombre": "Nueva", "telefono": "1", "activo": "on"})
        self.assertEqual(Cuadrilla.objects.get(nombre="Nueva").empresa, self.e)

    def test_catalogo_no_muestra_otra_empresa(self):
        self.entrar()
        r = self.client.get(reverse("campo:catalogo", args=["huertas"]))
        self.assertContains(r, "La Cofradía")
        self.assertNotContains(r, "Huerta ajena")

    def test_todas_las_pantallas_cargan(self):
        self.entrar("admin@valleuruapan.mx")
        corte = Corte.objects.de(self.e).filter(estado="cortado").first()
        for url in [reverse("campo:visitas"), reverse("campo:visita_nueva"), reverse("campo:cortes"),
                    reverse("campo:corte_nuevo"), reverse("campo:corte", args=[corte.pk]),
                    reverse("campo:cuadrillas_fletes"), reverse("campo:configuracion"), reverse("dashboard:inicio")] + \
                   [reverse("campo:catalogo", args=[s]) for s in ("productores", "huertas", "corredores", "cuadrillas", "transportistas")]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
