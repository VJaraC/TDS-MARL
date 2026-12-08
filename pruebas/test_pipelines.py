"""Pruebas de los pipelines con LLM (llm/pipelines.py y llm/pipeline_p1.py).

No levantan JADE ni necesitan Ollama: las corridas las hace un java falso (TDS_JAVA_CMD)
en una carpeta temporal que reemplaza a REPO en correr_lote, y el LLM es LLMFalso.

Uso (desde la raiz del repo):  python -m unittest pruebas.test_pipelines
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import correr_lote  # noqa: E402
from llm import pipelines as pl  # noqa: E402

# Java falso: escribe configuracion.json y resumen_plan.json como los escribe Java, segun los -D.
# Por la etiqueta: _falla sale con codigo 3 sin resumen; _novalida -> corrida_valida false;
# _solape -> 2 solapes en PA02. Las toneladas son 20000 + deadline (para distinguir corridas).
JAVA_FALSO = r'''
import json, os, sys
args = sys.argv[1:]
props = dict(a[2:].split("=", 1) for a in args if a.startswith("-D"))
et = props["tds.etiqueta"]
with open("llamadas.txt", "a") as f:
    f.write(json.dumps(args) + "\n")
print("[Negociacion inicial] t+0s  palas 1/3  camiones 3  slots 12  (quieto hace 0s)", flush=True)
if "_falla" in et:
    sys.exit(3)
d = os.path.join("corridas", et)
os.makedirs(os.path.join(d, "registros_negociacion"))
origen = {"etiqueta": "propiedad", "escenario": "propiedad"}
dl = 5000
if "tds.deadlineMs" in props:
    dl = int(props["tds.deadlineMs"]); origen["deadline_ms"] = "propiedad"
else:
    origen["deadline_ms"] = "codigo"
tope = 90
if "tds.topeNegociacionMin" in props:
    v = props["tds.topeNegociacionMin"]
    tope = None if v == "null" else float(v); origen["tope_negociacion_min"] = "propiedad"
cfg = {"etiqueta": et, "escenario": props["tds.escenario"], "palas": 3, "camiones": 15, "deadline_ms": dl,
       "usar_plan_inicial_fijo": False, "tope_negociacion_min": tope, "origen_parametros": origen}
json.dump(cfg, open(os.path.join(d, "configuracion.json"), "w"))
sol = 2 if "_solape" in et else 0
palas = [{"pala": "PA0%d" % i, "solapes": sol if i == 2 else 0} for i in (1, 2, 3)]
plan = {"etiqueta": et, "motivo_fin_negociacion": "negociacion_completa", "corrida_valida": "_novalida" not in et,
        "toneladas_descargadas_en_turno": 20000 + dl, "toneladas_planificadas_en_turno": 21000 + dl,
        "ciclos_planificados_en_turno": 80, "plan_vacio": False, "palas": palas, "solapes_total": sol,
        "duracion_negociacion_inicial_ms": 1000, "negociaciones_total": 12}
json.dump(plan, open(os.path.join(d, "resumen_plan.json"), "w"))
'''


class RepoFalso(unittest.TestCase):
    """REPO temporal con los .owl (vacios) y el java falso; correr_lote.REPO apunta ahi."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="test_pipelines_"))
        for archivo in correr_lote.ESCENARIOS.values():
            (self.d / archivo).write_text("")
        (self.d / "java_falso.py").write_text(JAVA_FALSO)
        parches = [mock.patch.object(correr_lote, "REPO", self.d),
                   mock.patch.dict(os.environ, {"TDS_JAVA_CMD": json.dumps([sys.executable,
                                                                            str(self.d / "java_falso.py")])})]
        for p in parches:
            p.start()
            self.addCleanup(p.stop)
        self.salida = io.StringIO()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def callado(self):
        return contextlib.redirect_stdout(self.salida)

    def llamadas(self):
        f = self.d / "llamadas.txt"
        return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []


class Lanzador(RepoFalso):

    def test_corre_con_deadline_y_sin_tope(self):
        lz = pl.LanzadorJade(compilar=False)
        with self.callado():
            r = lz.correr("p1_pequeno_x_c01_ini", "pequeno", {"deadline_ms": 6500}, self.d / "caso" / "jade_ini")
        self.assertEqual(r["etiqueta"], "p1_pequeno_x_c01_ini_r01")
        self.assertEqual(r["estado"], "OK")
        self.assertFalse(r["retomada"])
        self.assertEqual(Path(r["carpeta"]), self.d / "corridas" / "p1_pequeno_x_c01_ini_r01")
        self.assertIsInstance(r["duracion_s"], float)
        args = self.llamadas()[0]
        self.assertIn("-Dtds.deadlineMs=6500", args)
        self.assertIn("-Dtds.topeNegociacionMin=null", args)
        self.assertIn("-Dtds.escenario=datosShovelTrucksPequeno.owl", args)
        # el lote queda en su carpeta propia, con el JSON que se corrio
        lote = json.loads((self.d / "caso" / "jade_ini" / "lote.json").read_text(encoding="utf-8"))
        self.assertIsNone(lote["experimentos"]["tope_negociacion_min"])
        self.assertEqual(lote["experimentos"]["tiempo_maximo_por_corrida_min"], 360)
        v = pl.verificar_configuracion(r["carpeta"], 6500)
        self.assertTrue(v["ok"], v["problemas"])
        self.assertEqual((v["deadline_ms"], v["tope_negociacion_min"], v["usar_plan_inicial_fijo"]),
                         (6500, None, False))

    def test_estados_fallida_novalida_y_retomar(self):
        lz = pl.LanzadorJade(compilar=False)
        with self.callado():
            f = lz.correr("c_falla", "pequeno", {"deadline_ms": 5000}, self.d / "l1")
            nv = lz.correr("c_novalida", "mediano", {"deadline_ms": 5000}, self.d / "l2")
            again = lz.correr("c_novalida", "mediano", {"deadline_ms": 5000}, self.d / "l3")
        self.assertEqual(f["estado"], "fallida")
        self.assertIn("resumen_plan.json", f["motivo"])
        self.assertEqual(nv["estado"], "NO VALIDA")
        self.assertEqual((again["estado"], again["retomada"]), ("NO VALIDA", True))
        self.assertEqual(len(self.llamadas()), 2)                     # la retomada no se lanza
        # carpeta a medias (sin resumen_plan.json): fallida, con indicacion de moverla
        (self.d / "corridas" / "c_medias_r01").mkdir(parents=True)
        with self.callado():
            m = lz.correr("c_medias", "pequeno", {}, self.d / "l4")
        self.assertEqual((m["estado"], m["retomada"]), ("fallida", True))
        self.assertIn("muevela", m["motivo"])

    def test_configuracion_invalida(self):
        with self.assertRaises(pl.ErrorLote):
            pl.LanzadorJade(compilar=False).correr("x y", "pequeno", {}, self.d / "l")
        with self.assertRaises(pl.ErrorLote):
            pl.LanzadorJade(compilar=False).correr("x", "chico", {"deadline_ms": 0}, self.d / "l")
        self.assertEqual(self.llamadas(), [])


class Verificacion(RepoFalso):

    def test_detecta_lo_que_no_se_aplico(self):
        d = self.d / "c"
        d.mkdir()
        (d / "configuracion.json").write_text(json.dumps({
            "deadline_ms": 5000, "tope_negociacion_min": 90, "usar_plan_inicial_fijo": True,
            "origen_parametros": {"deadline_ms": "codigo"}}))
        v = pl.verificar_configuracion(d, 6500)
        self.assertFalse(v["ok"])
        self.assertEqual(len(v["problemas"]), 4)
        (d / "configuracion.json").write_text(json.dumps({"deadline_ms": 6500, "usar_plan_inicial_fijo": False,
                                                          "origen_parametros": {"deadline_ms": "propiedad"}}))
        self.assertEqual(pl.verificar_configuracion(d, 6500)["problemas"],
                         ["configuracion.json no trae tope_negociacion_min"])
        self.assertFalse(pl.verificar_configuracion(self.d / "no_existe", 6500)["ok"])


class Comparacion(RepoFalso):

    def corrida(self, nombre, deadline):
        with self.callado():
            return pl.LanzadorJade(compilar=False).correr(nombre, "pequeno", {"deadline_ms": deadline},
                                                          self.d / ("l_" + nombre))["carpeta"]

    def test_comparar_validas(self):
        a, b = pl.datos_plan(self.corrida("a", 5000)), pl.datos_plan(self.corrida("b", 4000))
        self.assertTrue(a["valida_p1"] and b["valida_p1"])
        self.assertEqual(a["solapes_por_pala"], {"PA01": 0, "PA02": 0, "PA03": 0})
        c = pl.comparar_planes(a, b)
        self.assertTrue(c["comparable"])
        self.assertIsNone(c["motivo_no_comparable"])
        self.assertEqual((c["toneladas_inicial"], c["toneladas_llm"], c["diferencia_toneladas"]), (25000, 24000, -1000))
        self.assertEqual(c["diferencia_pct"], -4.0)

    def test_solapes_y_no_validas_no_son_comparables(self):
        a = pl.datos_plan(self.corrida("a", 5000))
        s = pl.datos_plan(self.corrida("b_solape", 4000))
        self.assertFalse(s["valida_p1"])                     # corrida_valida true pero con solapes
        self.assertEqual(s["palas_con_solapes"], ["PA02"])
        c = pl.comparar_planes(a, s)
        self.assertFalse(c["comparable"])
        self.assertIn("LLM no es valida", c["motivo_no_comparable"])
        self.assertEqual(c["diferencia_toneladas"], -1000)    # se informa igual
        nv = pl.datos_plan(self.corrida("c_novalida", 5000))
        self.assertIn("inicial no es valida", pl.comparar_planes(nv, a)["motivo_no_comparable"])
        c = pl.comparar_planes(a, None)
        self.assertFalse(c["comparable"])
        self.assertIn("no dejo resumen_plan.json", c["motivo_no_comparable"])
        self.assertIsNone(c["diferencia_toneladas"])
        self.assertIsNone(pl.datos_plan(self.d / "no_existe"))


class Ayudas(unittest.TestCase):

    def test_validaciones(self):
        e = []
        pl.validar_entero({"a": 1, "b": True, "c": 3.0, "d": 20000}, "a", e, 1)
        pl.validar_entero({"b": True}, "b", e, 1)
        pl.validar_entero({"c": 3.0}, "c", e, 1)
        pl.validar_entero({"d": 20000}, "d", e, 2001, 15000)
        pl.validar_booleano({"x": "si"}, "x", e)
        pl.validar_nombre({"n": "a b"}, "n", e)
        self.assertEqual(len(e), 5)
        self.assertIn("entre 2001 y 15000", e[2])
        self.assertRegex(pl.marca_fecha(), r"^\d{8}_\d{6}$")


if __name__ == "__main__":
    unittest.main()
