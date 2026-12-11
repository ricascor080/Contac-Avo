import io
from datetime import timedelta
from decimal import Decimal as D

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.campo.models import Corte, Huerta
from apps.core.models import Empresa

from .servicios import _escala, indicadores


class IndicadoresTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", stdout=io.StringIO())
        cls.e = Empresa.objects.get(slug="valle-uruapan")
        cls.reyes = Empresa.objects.get(slug="empacadora-los-reyes")

    def test_totales_coinciden_con_los_cortes_de_la_semana(self):
        k = indicadores(self.e)
        semana = Corte.objects.de(self.e).filter(estado="cortado", fecha_corte__range=(k["inicio"], k["fin"]))
        self.assertEqual(k["t"]["n"], semana.count())
        self.assertEqual(k["t"]["kg"], sum(c.kg_netos for c in semana))
        self.assertEqual(k["t"]["fruta"], sum(c.importe_fruta for c in semana))
        self.assertEqual(k["t"]["campo"], sum(c.costo_cuadrilla + c.costo_flete for c in semana))
        self.assertEqual(sum(d["kg"] for d in k["dias"]), k["t"]["kg"])
        self.assertEqual(len(k["dias"]), 7)

    def test_corte_vencido_sin_resultados_genera_alerta(self):
        k = indicadores(self.e)
        self.assertIn("Corte sin resultados", [a["tag"] for a in k["alertas"]])

    def test_empresas_no_se_mezclan(self):
        k = indicadores(self.reyes)
        self.assertEqual(k["t"]["kg"], D("2100.00"))
        self.assertEqual(k["visitas_pendientes"], 0)

    def test_semana_sin_datos(self):
        k = indicadores(self.e, timezone.localdate() + timedelta(days=70))
        self.assertEqual(k["t"]["kg"], 0)
        self.assertIsNone(k["precio_prom"])

    def test_escala_eje(self):
        self.assertEqual(_escala(6120), 2000)
        self.assertEqual(_escala(0), 1000)

    def test_pantalla_carga_para_cada_rol(self):
        for email in ("admin@valleuruapan.mx", "operador@valleuruapan.mx", "consulta@valleuruapan.mx"):
            self.client.post(reverse("accounts:login"), {"email": email, "password": "Avocontrol2026!"})
            r = self.client.get(reverse("dashboard:inicio"))
            self.assertEqual(r.status_code, 200)
            self.assertContains(r, "Kg netos cortados")
            self.assertNotContains(r, "Huerta ajena")
            self.client.post(reverse("accounts:logout"))
        self.assertTrue(Huerta.objects.de(self.e).exists())
