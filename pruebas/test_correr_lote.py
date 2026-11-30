#!/usr/bin/env python3
"""Pruebas de correr_lote.py.

- Validacion del JSON y armado de comandos: directamente sobre el modulo.
- Ejecucion de lotes: en una copia de correr_lote.py dentro de una carpeta
  temporal, con un "java" FALSO (un script de Python, indicado con la variable
  TDS_JAVA_CMD; funciona en Linux y en Windows) que imita los desenlaces de una
  corrida segun su etiqueta (no se ejecuta JADE ni se toca corridas/ del repo):
    ..._ok_...      deja resumen_plan.json valido          -> OK
    ..._novalida_.. deja resumen_plan.json no valido       -> NO VALIDA
    ..._vacio_...   valido con plan vacio                  -> OK (plan vacio)
    ..._falla_...   termina con codigo 3 sin resultados    -> fallida
    ..._cuelga_...  no termina nunca                       -> colgada
Uso (desde la raiz del repo):  python3 -m unittest pruebas.test_correr_lote -v
"""
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import correr_lote as cl  # noqa: E402

JAVA_FALSO = r'''#!/usr/bin/env python3
import json, os, sys, time
args = sys.argv[1:]
props = dict(a[2:].split("=", 1) for a in args if a.startswith("-D"))
et = props["tds.etiqueta"]
with open("llamadas.txt", "a") as f:
    f.write(json.dumps(args) + "\n")
print("[ConfiguracionCorrida] etiqueta=%s" % et, flush=True)
print("[Negociacion inicial] t+0s  palas 1/5  camiones 3  slots 12  (quieto hace 0s)", flush=True)
if "_cuelga" in et:
    time.sleep(600)
if "_falla" in et:
    sys.exit(3)
time.sleep(float(os.environ.get("JAVA_FALSO_SEG", "0.3")))
d = os.path.join("corridas", et)
os.makedirs(d)
json.dump({"corrida_valida": "_novalida" not in et, "plan_vacio": "_vacio" in et},
          open(os.path.join(d, "resumen_plan.json"), "w"))
'''


def lote(confs, **gen):
    d = {"configuraciones": confs}
    d.update(gen)
    return d


class Validacion(unittest.TestCase):
    def errores(self, datos):
        with self.assertRaises(cl.ErrorLote) as e:
            cl.validar_datos(datos)
        return str(e.exception)

    def test_ejemplo_valido(self):
        gen, corridas = cl.leer_lote(REPO / "experimentos_ejemplo.json")
        self.assertEqual(len(corridas), 30)
        self.assertEqual(corridas[0]["etiqueta"], "base_r01")
        self.assertEqual(corridas[-1]["etiqueta"], "deadline8000_r10")
        self.assertEqual(gen["tiempo_maximo_por_corrida_min"], 360)

    def test_por_defecto(self):
        gen, c = cl.validar_datos(lote([{"nombre": "a", "escenario": "pequeno", "repeticiones": 1}]))
        self.assertEqual(gen["tiempo_maximo_por_corrida_min"], 360)       # clave ausente
        self.assertNotIn("tope_negociacion_min", gen)                      # no se entrega: Java usa 90
        self.assertEqual(c[0]["propiedades"], {})                          # deadline por defecto
        self.assertFalse(gen["mostrar_ventana"])
        self.assertIsNone(gen["nucleos_cpu"])

    def test_nulls(self):
        gen, c = cl.validar_datos(lote([{"nombre": "a", "escenario": "pequeno", "repeticiones": 1, "deadline_ms": None}],
                                       tiempo_maximo_por_corrida_min=None, tope_negociacion_min=None))
        self.assertIsNone(gen["tiempo_maximo_por_corrida_min"])
        self.assertEqual(c[0]["propiedades"], {"tds.topeNegociacionMin": "null"})

    def test_escenarios(self):
        for corto, archivo in cl.ESCENARIOS.items():
            _, c = cl.validar_datos(lote([{"nombre": "a", "escenario": corto, "repeticiones": 1}]))
            self.assertEqual(c[0]["escenario"], archivo)
        _, c = cl.validar_datos(lote([{"nombre": "a", "escenario": "GRANDE", "repeticiones": 1}]))
        self.assertEqual(c[0]["escenario"], "datosShovelTrucksGrande_original.owl")
        _, c = cl.validar_datos(lote([{"nombre": "a", "escenario": "datosShovelTrucksMediano.owl", "repeticiones": 1}]))
        self.assertEqual(c[0]["escenario"], "datosShovelTrucksMediano.owl")

    def test_deadlines_sin_limites(self):
        for v in (1, 2000, 2001, 10 ** 9):
            _, c = cl.validar_datos(lote([{"nombre": "a", "escenario": "pequeno", "repeticiones": 1, "deadline_ms": v}]))
            self.assertEqual(c[0]["propiedades"]["tds.deadlineMs"], str(v))

    def test_errores_juntos(self):
        e = self.errores({"tiempo_maximo_por_corrida_min": 0, "tope_negociacion_min": -1, "nucleos_cpu": "a,b",
                          "mostrar_ventana": "si", "configuraciones": [
                              {"nombre": "a", "escenario": "pequeno", "repeticiones": 0},
                              {"nombre": "a", "escenario": "chico", "repeticiones": 1.5, "deadline_ms": 0},
                              {"nombre": "x y", "escenario": "pequeno", "repeticiones": 1},
                              {"nombre": "b", "escenario": "pequeno", "repeticiones": 1, "deadline_ms": 2.5},
                              {"nombre": "c", "escenario": "pequeno", "repeticiones": 1, "deadlin_ms": 5},
                              {"nombre": "d", "escenario": "pequeno", "repeticiones": True},
                              {"nombre": "e", "escenario": "pequeno", "repeticiones": 1, "deadline_ms": "1000"},
                              "no soy un objeto"]})
        for txt in ("tiempo_maximo_por_corrida_min", "tope_negociacion_min debe", "nucleos_cpu", "mostrar_ventana",
                    "'a': 'repeticiones'", "el nombre esta repetido", "'chico' no es pequeno",
                    "configuracion 3: 'nombre'", "'b': 'deadline_ms'", "claves desconocidas ['deadlin_ms']",
                    "'d': 'repeticiones'", "'e': 'deadline_ms'", "configuracion 8: debe ser un objeto"):
            self.assertIn(txt, e)

    def test_estructura_invalida(self):
        self.assertIn("objeto", self.errores([]))
        self.assertIn("al menos una", self.errores({"configuraciones": []}))
        self.assertIn("al menos una", self.errores({}))

    def test_json_roto_y_archivo_inexistente(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write("{ roto")
        try:
            with self.assertRaises(cl.ErrorLote) as e:
                cl.leer_lote(f.name)
            self.assertIn("no es un JSON valido", str(e.exception))
        finally:
            os.unlink(f.name)
        with self.assertRaises(cl.ErrorLote):
            cl.leer_lote("/no/existe.json")

    def test_ancho_de_etiquetas(self):
        _, c = cl.validar_datos(lote([{"nombre": "a", "escenario": "pequeno", "repeticiones": 100}]))
        self.assertEqual((c[0]["etiqueta"], c[-1]["etiqueta"]), ("a_r001", "a_r100"))
        self.assertEqual(len({x["etiqueta"] for x in c}), 100)


PROPS_NUEVAS = {
    "umbral_confirmacion_ms": ("tds.umbralConfirmacionMs", 60000),
    "prob_disconfirm": ("tds.probDisconfirm", 0.5),
    "peso_espera_pala": ("tds.pesoEsperaPala", 2.0),
    "peso_viaje_vacio": ("tds.pesoViajeVacio", 1.0),
    "peso_viaje_cargado": ("tds.pesoViajeCargado", 1.0),
    "peso_espera_descarga": ("tds.pesoEsperaDescarga", 1.5),
    "peso_capacidad": ("tds.pesoCapacidad", 1000.0),
    "paso_reoferta_ms": ("tds.pasoReofertaMs", 60000),
}
ENTEROS = ("deadline_ms", "umbral_confirmacion_ms", "paso_reoferta_ms")
REALES = [k for k in PROPS_NUEVAS if k not in ENTEROS]


class ParametrosNuevos(unittest.TestCase):
    """Los parametros por configuracion de la interfaz acordada con Java."""

    def base(self, **extra):
        return dict({"nombre": "a", "escenario": "pequeno", "repeticiones": 1}, **extra)

    def props(self, **extra):
        _, c = cl.validar_datos(lote([self.base(**extra)]))
        return c[0]["propiedades"]

    def cmd(self, **extra):
        g, c = cl.validar_datos(lote([self.base(**extra)]))
        return cl.comando(c[0], g)

    def error(self, **extra):
        with self.assertRaises(cl.ErrorLote) as e:
            cl.validar_datos(lote([self.base(**extra)]))
        return str(e.exception)

    def test_tabla_acordada(self):
        esperado = dict(PROPS_NUEVAS, deadline_ms=("tds.deadlineMs", 5000))
        self.assertEqual({k: (p.prop, p.defecto) for k, p in cl.PARAMETROS.items()}, esperado)
        for k in ENTEROS:
            self.assertEqual(cl.PARAMETROS[k].tipo, "entero")
        for k in REALES:
            self.assertEqual(cl.PARAMETROS[k].tipo, "real")

    def test_ausente_o_null_no_pasa_D(self):
        todos_null = {k: None for k in cl.PARAMETROS}
        for extra in ({}, todos_null):
            cmd = self.cmd(**extra)
            for k, p in cl.PARAMETROS.items():
                self.assertFalse(any(x.startswith("-D%s=" % p.prop) for x in cmd), k)
            self.assertEqual(self.props(**extra), {})

    def test_valores_validos_en_el_comando(self):
        casos = {
            "umbral_confirmacion_ms": [(0, "0"), (1, "1"), (60000, "60000"), (120000, "120000"),
                                       (2 ** 63 - 1, "9223372036854775807")],
            "paso_reoferta_ms": [(1, "1"), (30000, "30000"), (2 ** 63 - 1, "9223372036854775807")],
            "prob_disconfirm": [(0, "0"), (1, "1"), (0.0, "0.0"), (1.0, "1.0"), (0.25, "0.25"),
                                (1e-05, "1e-05"), (0.1, "0.1"), (0.30000000000000004, "0.30000000000000004")],
        }
        for k in REALES:
            if k != "prob_disconfirm":
                casos[k] = [(0, "0"), (0.0, "0.0"), (1, "1"), (2.5, "2.5"), (1e-05, "1e-05"),
                            (1e+20, "1e+20"), (10 ** 20, "100000000000000000000"), (123456.789, "123456.789")]
        for k, vals in casos.items():
            prop = PROPS_NUEVAS[k][0]
            for v, texto in vals:
                with self.subTest(clave=k, valor=v):
                    self.assertIn("-D%s=%s" % (prop, texto), self.cmd(**{k: v}))
                    self.assertEqual(int(texto) if isinstance(v, int) else float(texto), v)   # sin perder precision

    def test_los_D_se_leen_como_en_java(self):
        """Long.parseLong no acepta '.', 'e' ni espacios; Double.parseDouble no acepta 'nan'/'inf'."""
        import re
        for k in PROPS_NUEVAS:
            for v in ((0, 7, 2 ** 62) if k in ENTEROS else (0, 0.5, 1e-05, 1e+20, 7)):
                if k == "prob_disconfirm" and v > 1:
                    continue
                if k == "paso_reoferta_ms" and v == 0:
                    continue
                texto = self.props(**{k: v})[PROPS_NUEVAS[k][0]]
                patron = r"^-?\d+$" if k in ENTEROS else r"^-?\d+(\.\d+)?(e[+-]?\d+)?$"
                self.assertRegex(texto, patron, (k, v))
                self.assertNotRegex(texto.lower(), "nan|inf")

    def test_invalidos_nombran_la_clave(self):
        invalidos = {k: [-1, -0.5, "1", "0.5", True, False, float("nan"), float("inf"), float("-inf"),
                         10 ** 400, [1], {"v": 1}] for k in REALES}
        invalidos["prob_disconfirm"] += [1.01, 1.0000001, 2]
        for k in ENTEROS:
            invalidos[k] = [-1, -60000, 1.5, 60000.0, 0.0, "60000", True, False, float("nan"), float("inf"),
                            2 ** 63, [5]]
        invalidos["paso_reoferta_ms"] += [0]
        invalidos["deadline_ms"] += [0]
        for k, vals in invalidos.items():
            for v in vals:
                with self.subTest(clave=k, valor=v):
                    e = self.error(**{k: v})
                    self.assertIn("'a': '%s' debe ser" % k, e)
                    self.assertIn("o quedar vacio", e)

    def test_mensajes_dicen_el_rango(self):
        self.assertIn("'umbral_confirmacion_ms' debe ser un entero >= 0 (en ms)", self.error(umbral_confirmacion_ms=-1))
        self.assertIn("'paso_reoferta_ms' debe ser un entero > 0 (en ms)", self.error(paso_reoferta_ms=0))
        self.assertIn("'prob_disconfirm' debe ser un numero entre 0 y 1", self.error(prob_disconfirm=1.01))
        self.assertIn("'peso_capacidad' debe ser un numero >= 0", self.error(peso_capacidad=-1))
        self.assertIn("se recibio NaN", self.error(peso_viaje_vacio=float("nan")))
        self.assertIn("se recibio true", self.error(prob_disconfirm=True))

    def test_menos_cero_vale_como_cero(self):
        """-0.0 es valido (>= 0) y viaja como 0.0, igual que lo deja Java (no '-0.0' en registros)."""
        for k in REALES:
            with self.subTest(clave=k):
                self.assertEqual(self.props(**{k: -0.0})[PROPS_NUEVAS[k][0]], "0.0")
                _, c = cl.validar_datos(lote([self.base(**{k: -0.0})]))
                self.assertEqual(math.copysign(1, c[0]["parametros"][k]), 1.0)

    def test_cero_es_valido_salvo_en_paso_y_deadline(self):
        for k in PROPS_NUEVAS:
            if k != "paso_reoferta_ms":
                self.assertEqual(self.props(**{k: 0})[PROPS_NUEVAS[k][0]], "0")

    def test_todos_los_errores_juntos(self):
        e = self.errores_lote([
            self.base(umbral_confirmacion_ms=-1, prob_disconfirm=1.01, peso_espera_pala="2",
                      peso_viaje_vacio=float("nan"), peso_viaje_cargado=True, peso_espera_descarga=float("inf"),
                      peso_capacidad=-1000, paso_reoferta_ms=0, deadline_ms=1.5),
            dict(self.base(nombre="b", repeticiones=0), umbral_confirmacion_ms=1.5, peso_capacidd=1),
        ])
        for k in cl.PARAMETROS:
            self.assertIn("'a': '%s' debe ser" % k, e)
        self.assertIn("'b': 'umbral_confirmacion_ms' debe ser", e)
        self.assertIn("'b': 'repeticiones'", e)
        self.assertIn("claves desconocidas ['peso_capacidd']", e)
        self.assertEqual(e.count("\n  - "), len(cl.PARAMETROS) + 3)

    def errores_lote(self, confs):
        with self.assertRaises(cl.ErrorLote) as e:
            cl.validar_datos(lote(confs))
        return str(e.exception)

    def test_varios_parametros_a_la_vez(self):
        cmd = self.cmd(deadline_ms=3000, umbral_confirmacion_ms=0, prob_disconfirm=1, peso_espera_pala=0.5,
                       peso_viaje_vacio=1, peso_viaje_cargado=1.25, peso_espera_descarga=3, peso_capacidad=0,
                       paso_reoferta_ms=15000)
        for x in ("-Dtds.deadlineMs=3000", "-Dtds.umbralConfirmacionMs=0", "-Dtds.probDisconfirm=1",
                  "-Dtds.pesoEsperaPala=0.5", "-Dtds.pesoViajeVacio=1", "-Dtds.pesoViajeCargado=1.25",
                  "-Dtds.pesoEsperaDescarga=3", "-Dtds.pesoCapacidad=0", "-Dtds.pasoReofertaMs=15000"):
            self.assertIn(x, cmd)
        self.assertEqual(sum(x.startswith("-Dtds.") for x in cmd), 9 + 4)   # + etiqueta, escenario, dialogo, ventana
        self.assertLess(cmd.index("-Dtds.sinDialogo=true"), cmd.index("-cp"))

    def test_parametros_por_configuracion_independientes(self):
        _, c = cl.validar_datos(lote([self.base(nombre="x", prob_disconfirm=0.2, repeticiones=2),
                                      self.base(nombre="y", paso_reoferta_ms=30000)]))
        self.assertEqual([r["propiedades"] for r in c], [{"tds.probDisconfirm": "0.2"}] * 2 +
                         [{"tds.pasoReofertaMs": "30000"}])
        self.assertEqual(c[0]["parametros"], {"prob_disconfirm": 0.2})
        c[0]["propiedades"]["z"] = "1"                                     # cada repeticion tiene su copia
        self.assertNotIn("z", c[1]["propiedades"])

    def test_json_viejo_solo_deadline(self):
        gen, c = cl.leer_lote(REPO / "experimentos_ejemplo.json")
        self.assertEqual({tuple(sorted(r["propiedades"])) for r in c},
                         {("tds.topeNegociacionMin",), ("tds.deadlineMs", "tds.topeNegociacionMin")})

    def test_ejemplo_de_parametros(self):
        _, c = cl.leer_lote(REPO / "experimentos_parametros_ejemplo.json")
        usados = {k for r in c for k in r["parametros"]}
        self.assertTrue({"umbral_confirmacion_ms", "prob_disconfirm", "paso_reoferta_ms"} <= usados)
        self.assertTrue(any(k.startswith("peso_") for k in usados))
        self.assertTrue(all(r["escenario"] == "datosShovelTrucksPequeno.owl" for r in c))
        self.assertTrue(all(r["repeticion"] <= 3 for r in c))
        self.assertEqual(c[0]["parametros"], {})                            # una base con todo por defecto

    def test_lineas_parametros(self):
        _, c = cl.validar_datos(lote([self.base(nombre="x"), self.base(nombre="y", prob_disconfirm=1e-05,
                                                                       umbral_confirmacion_ms=0, repeticiones=3)]))
        lineas = cl.lineas_parametros(c)
        self.assertEqual(lineas[1:], ["  x: todos por defecto",
                                      "  y: umbral_confirmacion_ms=0 (defecto 60000), "
                                      "prob_disconfirm=1e-05 (defecto 0.5)"])


class Comandos(unittest.TestCase):
    def cmd(self, conf, **gen):
        g, c = cl.validar_datos(lote([conf], **gen))
        return cl.comando(c[0], g)

    def test_base(self):
        cmd = self.cmd({"nombre": "a", "escenario": "pequeno", "repeticiones": 1})
        self.assertEqual(cmd[:len(cl.java_cmd())], cl.java_cmd())
        for x in ("-Dtds.etiqueta=a_r01", "-Dtds.escenario=datosShovelTrucksPequeno.owl",
                  "-Dtds.sinDialogo=true", "-Dtds.sinVentana=true", "MainContainer"):
            self.assertIn(x, cmd)
        self.assertFalse(any(x.startswith("-Dtds.deadlineMs") or x.startswith("-Dtds.topeNegociacionMin") for x in cmd))

    def test_parametros(self):
        cmd = self.cmd({"nombre": "a", "escenario": "pequeno", "repeticiones": 1, "deadline_ms": 750},
                       tope_negociacion_min=None, nucleos_cpu="2,3", mostrar_ventana=True)
        self.assertEqual(cmd[:3], ["taskset", "-c", "2,3"])
        self.assertIn("-Dtds.deadlineMs=750", cmd)
        self.assertIn("-Dtds.topeNegociacionMin=null", cmd)
        self.assertNotIn("-Dtds.sinVentana=true", cmd)

    def test_tope_por_configuracion_gana(self):
        cmd = self.cmd({"nombre": "a", "escenario": "pequeno", "repeticiones": 1, "tope_negociacion_min": 2.5},
                       tope_negociacion_min=None)
        self.assertIn("-Dtds.topeNegociacionMin=2.5", cmd)

    def test_classpath_usa_separador_del_sistema(self):
        g, _ = cl.validar_datos(lote([{"nombre": "a", "escenario": "pequeno", "repeticiones": 1}]))
        self.assertEqual(len(cl.classpath(g).split(os.pathsep)), 3)


class Auxiliares(unittest.TestCase):
    def test_ultima_traza(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write("ruido\n[Negociacion inicial] t+15s  palas 0/5  camiones 3  slots 12  (quieto hace 0s)\n"
                    "x\n[Negociacion inicial] t+30s  palas 2/5  camiones 13  slots 120  (quieto hace 4s)\n"
                    "[Negociacion inicial] t+45s  palas 3/5  camiones 0  slots 0  (sin slots todavia)\n")
        try:
            self.assertEqual(cl.ultima_traza(f.name), (45, 3, 5, 0, 0))
        finally:
            os.unlink(f.name)
        self.assertIsNone(cl.ultima_traza("/no/existe.log"))

    def test_hms(self):
        self.assertEqual(cl.hms(None), "sin estimacion")
        self.assertEqual(cl.hms(65), "1 min 05 s")
        self.assertEqual(cl.hms(3 * 3600 + 600), "3 h 10 min")
        self.assertEqual(cl.hms(-5), "0 min 00 s")

    def test_estimacion(self):
        d = Path(tempfile.mkdtemp())
        try:
            corr = [{"configuracion": k, "etiqueta": "x%d" % i} for i, k in enumerate("aab")]
            p = cl.Progreso(d, corr)
            p.se_saltara = [False, False, False]
            self.assertIsNone(p.restante())                              # sin datos de nada
            p.duraciones = {"a": [100.0]}
            self.assertIsNone(p.restante())                              # falta la configuracion b
            p.duraciones = {"a": [100.0, 200.0], "b": [50.0]}
            p.estados = ["OK", "pendiente", "pendiente"]
            self.assertAlmostEqual(p.restante(), 150 + 50)
            p.estados[1], p.actual, p.t0 = "corriendo", 1, time.time() - 100
            self.assertAlmostEqual(p.restante(), 50 + 50, delta=2)       # a la en curso le quedan ~50 s
            (d / "DETENER").write_text("x")
            self.assertAlmostEqual(p.restante(), 50, delta=2)            # las pendientes ya no cuentan
        finally:
            shutil.rmtree(d)


class Lotes(unittest.TestCase):
    """Lotes completos con el java falso, en una carpeta temporal."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="tds_lote_"))
        shutil.copy(REPO / "correr_lote.py", self.d)
        for owl in cl.ESCENARIOS.values():
            (self.d / owl).write_text("x")
        (self.d / "java_falso.py").write_text(JAVA_FALSO)
        self.env = dict(os.environ, TDS_JAVA_CMD=json.dumps([sys.executable, str(self.d / "java_falso.py")]))

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def lanzar(self, datos, *extra, espera=True):
        (self.d / "lote.json").write_text(json.dumps(datos))
        cmd = [sys.executable, str(self.d / "correr_lote.py"), "lote.json", "--sin-compilar"] + list(extra)
        if not espera:
            return subprocess.Popen(cmd, cwd=self.d, env=self.env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True)
        return subprocess.run(cmd, cwd=self.d, env=self.env, capture_output=True, text=True, timeout=120)

    def registro(self):
        lotes = sorted((self.d / "corridas" / "_lotes").iterdir())
        return json.loads((lotes[-1] / "lote.json").read_text()), lotes[-1]

    def test_todos_los_desenlaces_y_retomar(self):
        datos = lote([{"nombre": "c_ok", "escenario": "pequeno", "repeticiones": 2},
                      {"nombre": "c_novalida", "escenario": "mediano", "repeticiones": 1},
                      {"nombre": "c_vacio", "escenario": "grande", "repeticiones": 1, "deadline_ms": 1},
                      {"nombre": "c_falla", "escenario": "pequeno", "repeticiones": 1},
                      {"nombre": "c_cuelga", "escenario": "pequeno", "repeticiones": 1}],
                     tiempo_maximo_por_corrida_min=0.05)                       # 3 s
        (self.d / "corridas" / "c_ok_r02").mkdir(parents=True)                # ya hecha: se salta
        r = self.lanzar(datos)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        reg, carpeta = self.registro()
        est = {c["etiqueta"]: c["estado"] for c in reg["corridas"]}
        self.assertEqual(est, {"c_ok_r01": "OK", "c_ok_r02": "saltada", "c_novalida_r01": "NO VALIDA",
                               "c_vacio_r01": "OK", "c_falla_r01": "fallida", "c_cuelga_r01": "colgada"})
        filas = {c["etiqueta"]: c for c in reg["corridas"]}
        self.assertTrue(filas["c_vacio_r01"]["plan_vacio"])
        self.assertEqual(filas["c_falla_r01"]["codigo_salida"], 3)
        self.assertIn("supero", filas["c_cuelga_r01"]["motivo"])
        self.assertLess(filas["c_cuelga_r01"]["duracion_s"], 30)
        for f in ("inicio", "fin", "duracion_s", "codigo_salida", "comando", "log"):
            self.assertIn(f, filas["c_ok_r01"])
        self.assertTrue((carpeta / "c_ok_r01.log").exists())
        self.assertIn("[Negociacion inicial]", (carpeta / "c_cuelga_r01.log").read_text())
        self.assertEqual(reg["experimentos"], datos)
        for linea in ("OK:              2", "NO VALIDAS:      1", "colgadas:        1", "fallidas:        1",
                      "saltadas:        1", "con plan vacio: c_vacio_r01"):
            self.assertIn(linea, r.stdout)
        estado = json.loads((carpeta / "estado.json").read_text())
        self.assertTrue(estado["finalizado"])
        self.assertEqual(estado["terminadas"], estado["total"])
        self.assertIn("lote.log", os.listdir(carpeta))
        # comandos: deadline solo donde se dio, sin ventana ni dialogo
        llamadas = [json.loads(l) for l in (self.d / "llamadas.txt").read_text().splitlines()]
        self.assertEqual(len(llamadas), 5)                                     # la saltada no se lanza
        vacio = next(a for a in llamadas if "-Dtds.etiqueta=c_vacio_r01" in a)
        self.assertIn("-Dtds.deadlineMs=1", vacio)
        self.assertIn("-Dtds.escenario=datosShovelTrucksGrande_original.owl", vacio)
        self.assertTrue(all("-Dtds.sinVentana=true" in a and "-Dtds.sinDialogo=true" in a for a in llamadas))
        self.assertFalse(any(a for a in llamadas if "-Dtds.etiqueta=c_ok_r01" in a and any("deadline" in x for x in a)))
        # retomar: solo se repiten las que no dejaron carpeta (fallida y colgada)
        r2 = self.lanzar(datos)
        reg2, _ = self.registro()
        est2 = {c["etiqueta"]: c["estado"] for c in reg2["corridas"]}
        self.assertEqual(sorted(k for k, v in est2.items() if v != "saltada"), ["c_cuelga_r01", "c_falla_r01"])

    def test_simular_no_ejecuta_nada(self):
        datos = lote([{"nombre": "s_ok", "escenario": "pequeno", "repeticiones": 3}])
        (self.d / "corridas" / "s_ok_r02").mkdir(parents=True)
        r = self.lanzar(datos, "--simular")
        self.assertEqual(r.returncode, 0)
        self.assertIn("SALTARIA", r.stdout)
        self.assertIn("Total: 3 corridas, 2 se correrian, 1 se saltarian.", r.stdout)
        self.assertFalse((self.d / "llamadas.txt").exists())
        self.assertFalse((self.d / "corridas" / "_lotes").exists())
        self.assertFalse((self.d / "bin").exists())

    def test_parametros_nuevos_llegan_a_java(self):
        datos = lote([{"nombre": "p_ok", "escenario": "pequeno", "repeticiones": 1},
                      {"nombre": "q_ok", "escenario": "pequeno", "repeticiones": 1, "umbral_confirmacion_ms": 0,
                       "prob_disconfirm": 1e-05, "peso_capacidad": 0, "peso_espera_pala": 2.5,
                       "paso_reoferta_ms": 30000, "deadline_ms": None}])
        r = self.lanzar(datos)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        llamadas = {next(x for x in a if x.startswith("-Dtds.etiqueta=")): a
                    for a in (json.loads(l) for l in (self.d / "llamadas.txt").read_text().splitlines())}
        p = llamadas["-Dtds.etiqueta=p_ok_r01"]
        self.assertFalse([x for x in p if x.split("=")[0][2:] in {q.prop for q in cl.PARAMETROS.values()}])
        q = llamadas["-Dtds.etiqueta=q_ok_r01"]
        for x in ("-Dtds.umbralConfirmacionMs=0", "-Dtds.probDisconfirm=1e-05", "-Dtds.pesoCapacidad=0",
                  "-Dtds.pesoEsperaPala=2.5", "-Dtds.pasoReofertaMs=30000"):
            self.assertIn(x, q)
        self.assertFalse(any(x.startswith("-Dtds.deadlineMs") for x in q))
        self.assertIn("q_ok: umbral_confirmacion_ms=0 (defecto 60000)", r.stdout)
        reg, _ = self.registro()
        fila = next(f for f in reg["corridas"] if f["etiqueta"] == "q_ok_r01")
        self.assertEqual(fila["parametros"]["prob_disconfirm"], 1e-05)
        self.assertEqual(fila["propiedades"]["tds.pasoReofertaMs"], "30000")
        self.assertEqual(fila["estado"], "OK")

    def test_simular_muestra_los_parametros(self):
        r = self.lanzar(lote([{"nombre": "b", "escenario": "pequeno", "repeticiones": 1},
                              {"nombre": "u", "escenario": "pequeno", "repeticiones": 2,
                               "umbral_confirmacion_ms": 120000, "prob_disconfirm": 0, "peso_viaje_vacio": 3.5,
                               "paso_reoferta_ms": 1}]), "--simular")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("  b: todos por defecto", r.stdout)
        self.assertIn("  u: umbral_confirmacion_ms=120000 (defecto 60000), prob_disconfirm=0 (defecto 0.5), "
                      "peso_viaje_vacio=3.5 (defecto 1.0), paso_reoferta_ms=1 (defecto 60000)", r.stdout)
        for x in ("-Dtds.umbralConfirmacionMs=120000", "-Dtds.probDisconfirm=0", "-Dtds.pesoViajeVacio=3.5",
                  "-Dtds.pasoReofertaMs=1"):
            self.assertEqual(r.stdout.count(x), 2)                            # una vez por repeticion
        self.assertFalse((self.d / "llamadas.txt").exists())

    def test_parametro_invalido_no_corre_nada(self):
        r = self.lanzar(lote([{"nombre": "a", "escenario": "pequeno", "repeticiones": 1, "prob_disconfirm": 1.5,
                               "paso_reoferta_ms": 0, "umbral_confirmacion_ms": 60000.0}]))
        self.assertEqual(r.returncode, 2)
        for k in ("prob_disconfirm", "paso_reoferta_ms", "umbral_confirmacion_ms"):
            self.assertIn("'%s' debe ser" % k, r.stderr)
        self.assertFalse((self.d / "llamadas.txt").exists())

    def test_json_invalido_no_corre_nada(self):
        r = self.lanzar(lote([{"nombre": "a", "escenario": "pequeno", "repeticiones": 0}]))
        self.assertEqual(r.returncode, 2)
        self.assertIn("repeticiones", r.stderr)
        self.assertFalse((self.d / "llamadas.txt").exists())

    def test_detener_antes_de_la_siguiente(self):
        carpeta = self.d / "corridas" / "_lotes" / "manual"
        carpeta.mkdir(parents=True)
        datos = lote([{"nombre": "t_ok", "escenario": "pequeno", "repeticiones": 3}])
        env_lento = dict(self.env, JAVA_FALSO_SEG="2")
        (self.d / "lote.json").write_text(json.dumps(datos))
        p = subprocess.Popen([sys.executable, str(self.d / "correr_lote.py"), "lote.json", "--sin-compilar",
                              "--carpeta-lote", str(carpeta)], cwd=self.d, env=env_lento,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        time.sleep(1)                                                          # la primera esta corriendo
        (carpeta / "DETENER").write_text("x")
        out, _ = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 0)
        estado = json.loads((carpeta / "estado.json").read_text())
        self.assertEqual([c["estado"] for c in estado["corridas"]], ["OK", "no ejecutada", "no ejecutada"])
        self.assertTrue((self.d / "corridas" / "t_ok_r01" / "resumen_plan.json").exists())   # no se corto
        self.assertIn("no ejecutadas:", out)
        self.assertTrue(json.loads((carpeta / "lote.json").read_text())["detenido"])

    @unittest.skipIf(os.name == "nt", "senal SIGINT solo en Linux/Mac")
    def test_ctrl_c_interrumpe(self):
        datos = lote([{"nombre": "i_cuelga", "escenario": "pequeno", "repeticiones": 2}], tiempo_maximo_por_corrida_min=None)
        p = self.lanzar(datos, espera=False)
        time.sleep(2)
        p.send_signal(signal.SIGINT)
        out, _ = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 130)
        self.assertIn("interrumpida", out)
        reg, _ = self.registro()
        self.assertEqual([c["estado"] for c in reg["corridas"]], ["interrumpida"])
        r = subprocess.run(["pgrep", "-f", "tds.etiqueta=i_cuelga"], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "")                                 # no quedo el proceso vivo


if __name__ == "__main__":
    unittest.main()
