"""Pruebas de P1 con UMBRAL_CONFIRMACION_MS (llm/pipeline_p1_umbral.py y el cliente con clave umbral).

Mismo esquema que test_pipelines.P1: java falso (TDS_JAVA_CMD) en un REPO temporal y LLMFalso. El java falso de
aqui ademas escribe umbral_confirmacion_ms, prob_disconfirm y su origen en configuracion.json, como Java
(ConfiguracionCorrida.java:179-185). Con la etiqueta _ignoraumbral escribe 60000 aunque se pida otro.

Uso (desde la raiz del repo):  python -m unittest pruebas.test_umbral
"""
import csv
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from llm import cliente_llm as cll  # noqa: E402
from llm import pipeline_p1_umbral as pu  # noqa: E402
from pruebas.test_llm import armar_corrida, negociaciones_ejemplo  # noqa: E402
from pruebas.test_pipelines import JAVA_FALSO, RepoFalso  # noqa: E402

JAVA_FALSO_UMBRAL = JAVA_FALSO.replace(
    'json.dump(cfg, open(os.path.join(d, "configuracion.json"), "w"))',
    'u = int(props.get("tds.umbralConfirmacionMs", "60000"))\n'
    'cfg["umbral_confirmacion_ms"] = 60000 if "_ignoraumbral" in et else u\n'
    'cfg["prob_disconfirm"] = 0.5\n'
    'origen["umbral_confirmacion_ms"] = "propiedad" if "tds.umbralConfirmacionMs" in props else "codigo"\n'
    'json.dump(cfg, open(os.path.join(d, "configuracion.json"), "w"))')
assert JAVA_FALSO_UMBRAL != JAVA_FALSO


class Cliente(unittest.TestCase):
    def test_validar_umbral(self):
        c = cll.CLAVE_UMBRAL
        self.assertEqual(cll.validar('{"umbral_confirmacion_ms": 0, "justificacion": "x"}', 600000, 0, c)[2], None)
        self.assertEqual(cll.validar('{"umbral_confirmacion_ms": 600000}', 600000, 0, c)[0], 600000)
        self.assertEqual(cll.validar('{"umbral_confirmacion_ms": 600001}', 600000, 0, c)[2], cll.SOBRE_TECHO)
        self.assertEqual(cll.validar('{"umbral_confirmacion_ms": -1}', 600000, 0, c)[2], cll.BAJO_MINIMO)
        self.assertEqual(cll.validar('{"umbral_confirmacion_ms": 1.5}', 600000, 0, c)[2], cll.NO_ENTERO)
        self.assertEqual(cll.validar('{"deadline_ms": 2000}', 600000, 0, c)[2], cll.FORMATO_INVALIDO)

    def test_deadline_sin_cambios(self):
        self.assertEqual(cll.validar('{"deadline_ms": 0}')[2], cll.BAJO_MINIMO)
        self.assertEqual(cll.validar('{"deadline_ms": 15000}')[0], 15000)
        f = cll.LLMFalso(valor=3000, medir_costo=False, linea_base_s=0)
        self.assertEqual((f.clave, f.minimo_ms, f.techo_ms), ("deadline_ms", 1, 15000))
        self.assertIs(f.esquema(), cll.ESQUEMA_RESPUESTA)
        self.assertEqual(f.valor_de_respaldo(5), 5000)
        self.assertEqual(f.valor_de_respaldo(3000), 3000)
        with self.assertRaises(ValueError):
            cll.LLMFalso(valor=1, minimo_ms=0)            # con deadline el minimo es fijo

    def test_cliente_umbral(self):
        f = cll.LLMFalso(valor=0, medir_costo=False, linea_base_s=0, clave=cll.CLAVE_UMBRAL, minimo_ms=0,
                         techo_ms=600000, plantilla=str(REPO / pu.PLANTILLA_UMBRAL))
        self.assertEqual(f.esquema()["required"], ["umbral_confirmacion_ms", "justificacion"])
        self.assertEqual(f.valor_de_respaldo(60000), 60000)
        r = f.recomendar({"x": 1}, 60000, variables={"umbral_actual": 60000, "deadline_fijo": 2001})
        self.assertEqual((r["llm_recomendacion"], r["llm_deadline_aplicado_ms"], r["llm_parametro"]),
                         (0, 0, "umbral_confirmacion_ms"))
        self.assertIn("UMBRAL_CONFIRMACION_MS", r["llm_prompt"])
        self.assertIn("entre 0 y 600000", r["llm_prompt"])
        self.assertIn("vigente es 60000 ms", r["llm_prompt"])
        self.assertIn("fijo en 2001 ms", r["llm_prompt"])
        self.assertNotIn("$", r["llm_prompt"])
        with self.assertRaises(ValueError):
            f.recomendar({}, 60000, mirada=cll.SIGUIENTE, respaldo_mirada=10)
        # fuera de rango 3 veces: respaldo = se mantiene el vigente
        g = cll.LLMFalso(valor=1, fallas=("sobre_techo",) * 3, medir_costo=False, linea_base_s=0,
                         clave=cll.CLAVE_UMBRAL, minimo_ms=0, techo_ms=600000,
                         plantilla=str(REPO / pu.PLANTILLA_UMBRAL))
        r = g.recomendar({}, 60000, variables={"umbral_actual": 60000, "deadline_fijo": 2001})
        self.assertEqual((r["llm_uso_respaldo"], r["llm_deadline_aplicado_ms"], r["llm_rechazos_sobre_techo"]),
                         (True, 60000, 3))


class P1U(RepoFalso):
    def setUp(self):
        super().setUp()
        (self.d / "java_falso.py").write_text(JAVA_FALSO_UMBRAL)
        plantilla = self.d / "_plantilla"
        armar_corrida(str(plantilla), negociaciones_ejemplo())
        p = mock.patch.dict(os.environ, {"JAVA_FALSO_PLANTILLA": str(plantilla)})
        p.start()
        self.addCleanup(p.stop)
        self.mensajes = []

    def fabrica(self, valor=0, fallas=()):
        def crear(cfg):
            return cll.LLMFalso(valor=valor, fallas=fallas, medir_costo=False, linea_base_s=0,
                                ruta_registro=cfg["_ruta_registro"], plantilla=cfg["plantilla_ruta"],
                                tope_negociacion_min=None, techo_ms=cfg["techo_ms"],
                                clave=cfg["clave_parametro"], minimo_ms=cfg["minimo_ms"])
        return crear

    def config(self, **kw):
        c = {"escenario": "pequeno", "nombre": "u", "repeticiones": 1, "compilar": False,
             "salida": str(self.d / "corridas" / "_p1u")}
        c.update(kw)
        return c

    def correr(self, config, valor=0, fallas=()):
        with self.callado():
            return pu.ejecutar_p1u(config, fabrica_cliente=self.fabrica(valor, fallas), avisar=self.mensajes.append)

    def props(self, clave):
        return [next((x.split("=", 1)[1] for x in a if x.startswith("-D%s=" % clave)), None) for a in self.llamadas()]

    def test_principal(self):
        r = self.correr(self.config(), valor=15000)
        self.assertEqual(r["por_categoria"], {"principal": 1})
        self.assertEqual(self.props("tds.deadlineMs"), ["2001", "2001"])
        self.assertEqual(self.props("tds.umbralConfirmacionMs"), ["60000", "15000"])
        carpeta = Path(r["carpeta"])
        caso = json.loads((carpeta / "caso_c01" / "caso.json").read_text(encoding="utf-8"))
        self.assertEqual((caso["umbral_inicial_ms"], caso["umbral_aplicado_ms"], caso["deadline_fijo_ms"]),
                         (60000, 15000, 2001))
        for k in ("inicial", "con_llm"):
            self.assertTrue(caso[k]["verificacion"]["ok"], caso[k]["verificacion"])
            self.assertTrue(caso[k]["verificacion"]["umbral_ok"])
        res = caso["llm"]["resultado"]
        self.assertEqual(res["llm_plantilla_version"], "umbral_v1")
        self.assertIn('"umbral_confirmacion_ms": 15000', res["llm_intentos"][0]["respuesta_cruda"])
        with open(carpeta / "p1u_casos.csv", encoding="utf-8") as f:
            fila = list(csv.DictReader(f))[0]
        self.assertEqual((fila["umbral_inicial_ms"], fila["llm_umbral_aplicado_ms"], fila["deadline_fijo_ms"]),
                         ("60000", "15000", "2001"))
        self.assertIn("P1U", (carpeta / "p1u_tabla.md").read_text(encoding="utf-8"))
        cfg = json.loads((carpeta / "p1u_config.json").read_text(encoding="utf-8"))["config"]
        self.assertEqual((cfg["deadline_fijo"], cfg["umbral_inicial"], cfg["techo_umbral"]), (2001, 60000, 600000))
        # retomar: el caso terminado se salta
        r2 = pu.ejecutar_p1u(retomar=r["carpeta"], fabrica_cliente=self.fabrica(), avisar=self.mensajes.append)
        self.assertEqual(r2["por_categoria"], {"principal": 1})
        self.assertEqual(len(self.llamadas()), 2)

    def test_fuera_de_rango_se_reintenta(self):
        r = self.correr(self.config(), valor=30000, fallas=("sobre_techo",))
        caso = r["casos"][0]
        self.assertEqual((caso["categoria"], caso["umbral_aplicado_ms"]), ("principal", 30000))
        self.assertEqual(caso["llm"]["resultado"]["llm_n_intentos"], 2)

    def test_respaldo(self):
        r = self.correr(self.config(), fallas=("sobre_techo",) * 3)
        caso = r["casos"][0]
        self.assertEqual((caso["categoria"], caso["umbral_aplicado_ms"]), ("respaldo_no_llm", 60000))
        self.assertEqual(self.props("tds.umbralConfirmacionMs"), ["60000", "60000"])

    def test_umbral_no_aplicado(self):
        r = self.correr(self.config(nombre="x_ignoraumbral"), valor=100)
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "configuracion_no_verificada")
        self.assertIn("umbral_confirmacion_ms = 60000, se esperaba 100", caso["motivo_exclusion"])

    def test_config_invalida(self):
        for malo in ({"umbral_inicial": -1}, {"techo_umbral": 10, "umbral_inicial": 60000}, {"deadline_inicial": 5},
                     {"deadline_fijo": 0}, {"umbral_inicial": "60000"}):
            with self.assertRaises(ValueError, msg=malo):
                pu.validar_config(self.config(**malo))

    def test_simular(self):
        plan = pu.simular(self.config(repeticiones=2), avisar=self.mensajes.append)
        self.assertEqual([p["con_llm"] for p in plan], ["p1u_pequeno_u_c01_llm_r01", "p1u_pequeno_u_c02_llm_r01"])
        self.assertEqual(self.llamadas(), [])


# ── lote_gemini con un paso P1U (java vivo y LLM falso, como pruebas/test_lote_gemini.py) ──
from pruebas import test_lote_gemini as tl  # noqa: E402

lg = tl.lg
_CFG = 'json.dump(cfg, open(os.path.join(d, "configuracion.json"), "w"))'
assert tl.JAVA.count(_CFG) == 1
JAVA_VIVO_UMBRAL = tl.JAVA.replace(_CFG, (
    '_u = [a.split("=", 1)[1] for a in sys.argv if a.startswith("-Dtds.umbralConfirmacionMs=")]\n'
    'cfg["umbral_confirmacion_ms"] = int(_u[0]) if _u else 60000\n'
    'cfg["prob_disconfirm"] = 0.5\n'
    'cfg["origen_parametros"]["umbral_confirmacion_ms"] = "propiedad" if _u else "codigo"\n' + _CFG))


class LoteP1U(tl.Lote):
    """Un paso P1U en lote_gemini: dos corridas (umbral 60000 y el del LLM), deadline fijo, caso ok."""

    def setUp(self):
        super().setUp()
        (self.d / "java_vivo.py").write_text(JAVA_VIVO_UMBRAL)
        self.plan.write_text(json.dumps({"costo_maximo_usd": 1.0, "vm": None, "pasos": [
            {"paso": "u-P-P1U", "pipeline": "P1U",
             "config": {"escenario": "pequeno", "deadline_fijo": 2001, "repeticiones": 1, "nombre": "umbral",
                        "compilar": False}}]}), encoding="utf-8")
        self.valor_umbral = 0

        def fabrica(cfg):
            return cll.LLMFalso(valor=self.valor_umbral, medir_costo=False, linea_base_s=0, comando_gpu=None,
                                modulo_psutil=None, ruta_registro=cfg["_ruta_registro"], tope_negociacion_min=None,
                                plantilla=cfg["plantilla_ruta"], techo_ms=cfg["techo_ms"],
                                clave=cfg["clave_parametro"], minimo_ms=cfg["minimo_ms"])
        p = mock.patch.object(lg, "FABRICA_CLIENTE", fabrica)
        p.start()
        self.addCleanup(p.stop)

    def umbrales(self):
        return [next((x.split("=", 1)[1] for x in a if x.startswith("-Dtds.umbralConfirmacionMs=")), None)
                for a in self.llamadas()]

    def test_p1u_en_el_lote(self):
        self.valor_umbral = 0
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        caso = self.estado()["casos"]["u-P-P1U"]
        self.assertEqual((caso["resultado"], caso["n_corridas_java"], caso["categoria"]), ("ok", 2, "principal"))
        self.assertEqual((caso["deadline_recomendado_ms"], caso["deadline_aplicado_ms"]), ("0", "0"))   # el umbral
        self.assertEqual(self.umbrales(), ["60000", "0"])
        self.assertTrue(all("-Dtds.deadlineMs=2001" in a for a in self.llamadas()))
        reg = list(csv.DictReader(tl.open_texto(self.lote / "registro_casos.csv")))
        self.assertEqual((reg[0]["pipeline"], reg[0]["umbral_final_ms"], reg[0]["deadline_final_ms"]),
                         ("P1U", "0", "2001"))

    def test_p1u_umbral_fuera_de_rango_del_lote(self):
        self.valor_umbral = 600001                # el cliente lo rechaza 3 veces -> respaldo 60000
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        caso = self.estado()["casos"]["u-P-P1U"]
        self.assertEqual((caso["categoria"], caso["deadline_aplicado_ms"], caso["uso_respaldo"]),
                         ("respaldo_no_llm", "60000", "True"))


class LoteBaseUmbral(tl.Lote):
    """Paso base con umbral_confirmacion_ms (sensibilidad sin LLM): el -D llega a Java y se verifica."""

    def setUp(self):
        super().setUp()
        (self.d / "java_vivo.py").write_text(JAVA_VIVO_UMBRAL)

    def plan_base(self, umbral):
        self.plan.write_text(json.dumps({"costo_maximo_usd": 1.0, "pasos": [
            {"paso": "s-P-u%s" % umbral, "pipeline": "base",
             "config": {"escenario": "pequeno", "deadline_ms": 2001, "umbral_confirmacion_ms": umbral,
                        "repeticiones": 1, "nombre": "sens_u%s" % umbral}}]}), encoding="utf-8")

    def test_base_con_umbral(self):
        self.plan_base(0)
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(self.estado()["casos"]["s-P-u0"]["resultado"], "ok")
        args = self.llamadas()
        self.assertEqual(len(args), 1)
        self.assertIn("-Dtds.umbralConfirmacionMs=0", args[0])
        self.assertIn("-Dtds.deadlineMs=2001", args[0])

    def test_umbral_invalido_en_el_plan(self):
        self.plan_base(-5)
        pasos, _, err = lg.leer_plan(self.plan)
        self.assertTrue(any("umbral_confirmacion_ms" in e for e in err), err)


for _n in [n for n in dir(tl.Lote) if n.startswith("test_")]:
    setattr(LoteP1U, _n, None)                    # no repetir aqui las pruebas de Lote
    setattr(LoteBaseUmbral, _n, None)


if __name__ == "__main__":
    unittest.main()
