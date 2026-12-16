"""Pruebas sin red de llm/exploratorias/evaluar_offline.py con las plantillas de los pipelines y las historicas."""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

from llm import cliente_llm as cl
from llm.exploratorias import evaluar_offline as eo
from llm.exploratorias import lote_x8b

DATOS = '{"deadline_ms":5}'


class Plantillas(unittest.TestCase):

    def test_prompt_final_igual_al_de_los_pipelines(self):
        p = eo.armar_prompt(cl.PLANTILLA_FINAL, "resumen", 5, DATOS)
        c = cl.LLMFalso(valor=50, plantilla=cl.PLANTILLA_FINAL)
        with mock.patch.object(cl.rl, "serializar", return_value=DATOS):
            self.assertEqual(p, c.armar_prompt({}, 5))
        with self.assertRaises(ValueError):
            eo.armar_prompt(cl.PLANTILLA_FINAL, "csv", 5, "a,b")

    def test_mismo_archivo_que_p1(self):
        self.assertEqual(eo.PLANTILLA, cl.PLANTILLA_P1)
        self.assertEqual(cl.PLANTILLA_P1, cl.PLANTILLA_FINAL)
        self.assertEqual(cl.leer_version_plantilla(cl.PLANTILLA), "v4")           # la de la fase 1

    def test_x8b_usa_el_prompt_final_solo_en_resumen(self):
        self.assertEqual((lote_x8b.PLANTILLA, lote_x8b.MODO), (cl.PLANTILLA_FINAL, "resumen"))
        with mock.patch.object(lote_x8b.lote_x1, "main", side_effect=lambda: list(sys.argv)), \
                mock.patch.object(sys, "argv", ["x"]):
            args = lote_x8b.correr()
        self.assertEqual(args[args.index("--modos") + 1:args.index("--modos") + 3], ["resumen", "--cortes"])
        self.assertEqual(args[args.index("--plantilla") + 1], cl.PLANTILLA_FINAL)

    def test_historicas_siguen_sirviendo(self):
        nombres = sorted(os.listdir(eo.HISTORICO))
        self.assertEqual(nombres, ["diag_1_original.txt", "diag_2_con_reglas.txt", "diag_3_sin_mantener.txt",
                                   "diag_4_descartado.txt"])
        for n in nombres:
            for modo in eo.MODOS:
                self.assertIn(DATOS, eo.armar_prompt(os.path.join(eo.HISTORICO, n), modo, 5, DATOS))
            self.assertFalse(eo.es_de_pipeline(os.path.join(eo.HISTORICO, n)))

    def test_validar_respuesta_del_pipeline(self):
        d, error = eo.validar_pipeline('{"deadline_ms": 50, "justificacion": "x"}')
        self.assertEqual((d["deadline_recomendado"], d["eventos"], error), (50, None, None))
        self.assertIsNotNone(eo.validar_pipeline('{"deadline_ms": 0, "justificacion": "x"}')[1])

    def test_fila_completa_con_cliente_falso(self):
        texto = '{"deadline_ms": 50, "justificacion": "x"}'

        class Falso(eo.ClienteEvaluador):
            def _llamar(self, *a, **k):
                return texto, None

            def _metricas(self, completa):
                return {}
        negs = [eo.rl.parsear_linea(
            "2026-12-16 17:07:18.844,PA02,1797440838833,1797440838842,PA02 CNP-%d,deadline cumplido. "
            "No hubieron propuestas,9,null,0,0,0,0,-1" % i, eo.rl.FORMATO_CRUDO, i) for i in range(1797440838786,
                                                                                                   1797440838791)]
        leida = {"negociaciones": negs, "configuracion": {
            "deadline_ms": 5, "escenario": {"palas": 5, "camiones": 15}, "parametros": {}}, "resumen_plan": {}}
        reales = {"corrida": "c", "deadline_real_ms": 5, "toneladas_reales": 0, "duracion_real_min": 12}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(eo, "leer_reales", return_value=reales), \
                mock.patch.object(eo.rl, "leer_corrida", return_value=leida), \
                contextlib.redirect_stdout(io.StringIO()):
            salida = os.path.join(d, "r.csv")
            cod = eo.main(["--corrida", "c", "--cortes", "4", "--repeticiones", "1", "--salida", salida,
                           "--proyecto", "prueba", "--plantilla", cl.PLANTILLA_FINAL], fabrica=Falso)
            self.assertEqual(cod, 0)
            with open(salida, encoding="utf-8", newline="") as f:
                fila = next(csv.DictReader(f))
            with open(os.path.join(d, "r_detalle.jsonl"), encoding="utf-8") as f:
                self.assertIn("entre 1 y 15000", json.loads(f.readline())["prompt"])
        self.assertEqual((fila["plantilla"], fila["deadline_recomendado_ms"], fila["direccion"], fila["eventos_n"],
                          fila["error"]), ("prompt_final_sin_pista", "50", "subir", "", ""))


if __name__ == "__main__":
    unittest.main()
