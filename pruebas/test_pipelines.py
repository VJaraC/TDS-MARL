"""Pruebas de los pipelines con LLM (llm/pipelines.py y llm/pipeline_p1.py).

No levantan JADE ni necesitan Ollama: las corridas las hace un java falso (TDS_JAVA_CMD)
en una carpeta temporal que reemplaza a REPO en correr_lote, y el LLM es LLMFalso.

Uso (desde la raiz del repo):  python -m unittest pruebas.test_pipelines
"""
import contextlib
import csv
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import correr_lote  # noqa: E402
from llm import cliente_llm as cll  # noqa: E402
from llm import pipeline_p1 as p1  # noqa: E402
from llm import pipeline_p2 as p2  # noqa: E402
from llm import pipeline_p3 as p3  # noqa: E402
from llm import pipelines as pl  # noqa: E402
from pruebas.test_llm import ServidorOllamaFalso, armar_corrida, negociaciones_ejemplo  # noqa: E402

# Java falso: escribe configuracion.json y resumen_plan.json como los escribe Java, segun los -D.
# Por la etiqueta o el deadline: _falla / 2222 sale con codigo 3 sin resumen; _novalida / 4444 ->
# corrida_valida false; _solape / 3333 -> 2 solapes en PA02; 1111 -> plan vacio (0 t, corrida_valida true, como
# Java en X7). Las toneladas son 20000 + deadline.
# Con JAVA_FALSO_PLANTILLA (carpeta armada con armar_corrida) copia sus registros_negociacion y la
# captura, para que resumen_logs pueda resumir la corrida.
JAVA_FALSO = r'''
import json, os, shutil, sys
args = sys.argv[1:]
props = dict(a[2:].split("=", 1) for a in args if a.startswith("-D"))
et = props["tds.etiqueta"]
with open("llamadas.txt", "a") as f:
    f.write(json.dumps(args) + "\n")
print("[Negociacion inicial] t+0s  palas 1/3  camiones 3  slots 12  (quieto hace 0s)", flush=True)
dl = int(props.get("tds.deadlineMs", "5000"))
if "_falla" in et or dl == 2222:
    sys.exit(3)
d = os.path.join("corridas", et)
os.makedirs(os.path.join(d, "registros_negociacion"))
origen = {"etiqueta": "propiedad", "escenario": "propiedad"}
origen["deadline_ms"] = "propiedad" if "tds.deadlineMs" in props else "codigo"
tope = 90
if "tds.topeNegociacionMin" in props:
    v = props["tds.topeNegociacionMin"]
    tope = None if v == "null" else float(v); origen["tope_negociacion_min"] = "propiedad"
cfg = {"etiqueta": et, "escenario": props["tds.escenario"], "palas": 3, "camiones": 15, "deadline_ms": dl,
       "usar_plan_inicial_fijo": False, "tope_negociacion_min": tope, "origen_parametros": origen}
json.dump(cfg, open(os.path.join(d, "configuracion.json"), "w"))
sol = 2 if ("_solape" in et or dl == 3333) else 0
palas = [{"pala": "PA0%d" % i, "solapes": sol if i == 2 else 0} for i in (1, 2, 3)]
plan = {"etiqueta": et, "motivo_fin_negociacion": "negociacion_completa", "corrida_valida": "_novalida" not in et and dl != 4444,
        "toneladas_descargadas_en_turno": 0 if dl == 1111 else 20000 + dl, "toneladas_planificadas_en_turno": 21000 + dl,
        "ciclos_planificados_en_turno": 80, "plan_vacio": False, "palas": palas, "solapes_total": sol,
        "duracion_negociacion_inicial_ms": 1000, "negociaciones_total": 12}
pla = os.environ.get("JAVA_FALSO_PLANTILLA")
if pla:
    shutil.copytree(os.path.join(pla, "registros_negociacion"), os.path.join(d, "registros_negociacion"),
                    dirs_exist_ok=True)
    base = json.load(open(os.path.join(pla, "resumen_plan.json")))
    plan.update({k: base[k] for k in ("captura_plan", "inicio_primera_negociacion")})
    plan["motivo_fin_negociacion"] = "negociacion_completa" if plan["corrida_valida"] else "tope_negociacion"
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

    def test_x8a_plan_vacio_no_es_valido(self):
        v = pl.datos_plan(self.corrida("v", 1111))
        self.assertEqual((v["corrida_valida"], v["solapes_total"], v["toneladas_descargadas_en_turno"]), (True, 0, 0))
        self.assertFalse(v["valida_p1"])
        self.assertEqual(v["motivo_no_valida"], "no valida: plan vacio")
        c = pl.comparar_planes(v, pl.datos_plan(self.corrida("w", 5000)))
        self.assertFalse(c["comparable"])
        self.assertEqual((c["diferencia_toneladas"], c["diferencia_pct"]), (25000, None))
        self.assertIsNone(pl.datos_plan(self.corrida("x", 5000))["motivo_no_valida"])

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


class P1(RepoFalso):
    """P1 completo con el java falso (LanzadorJade real sobre correr_lote) y LLMFalso."""

    def setUp(self):
        super().setUp()
        plantilla = self.d / "_plantilla"
        armar_corrida(str(plantilla), negociaciones_ejemplo())
        p = mock.patch.dict(os.environ, {"JAVA_FALSO_PLANTILLA": str(plantilla)})
        p.start()
        self.addCleanup(p.stop)
        self.mensajes = []
        self.llamadas_llm = 0

    def fabrica(self, valor=6500, fallas=()):
        def crear(cfg):
            prueba = self

            class Contado(cll.LLMFalso):
                def recomendar(self, *a, **k):
                    prueba.llamadas_llm += 1
                    return super().recomendar(*a, **k)
            return Contado(valor=valor, fallas=fallas, medir_costo=False, linea_base_s=0,
                           ruta_registro=cfg["_ruta_registro"], plantilla=cfg["plantilla_ruta"], tope_negociacion_min=None)
        return crear

    def config(self, **kw):
        c = {"escenario": "pequeno", "nombre": "t", "repeticiones": 1, "compilar": False,
             "salida": str(self.d / "corridas" / "_p1")}
        c.update(kw)
        return c

    def correr(self, config=None, valor=6500, fallas=(), retomar=None, avisar=None, lanzador=None):
        with self.callado():
            return p1.ejecutar_p1(config, retomar=retomar, fabrica_cliente=self.fabrica(valor, fallas),
                                  lanzador=lanzador, avisar=avisar or self.mensajes.append)

    def deadlines_lanzados(self):
        return [next(int(x.split("=")[1]) for x in a if x.startswith("-Dtds.deadlineMs=")) for a in self.llamadas()]

    def test_caso_principal_registro_completo(self):
        r = self.correr(self.config())
        carpeta = Path(r["carpeta"])
        self.assertRegex(carpeta.name, r"^t_\d{8}_\d{6}$")
        self.assertEqual(r["por_categoria"], {"principal": 1})
        caso = json.loads((carpeta / "caso_c01" / "caso.json").read_text(encoding="utf-8"))
        self.assertTrue(caso["terminado"])
        self.assertEqual(caso["categoria"], "principal")
        self.assertFalse(caso["excluido_de_principal"])
        # dos corridas nuevas, sin tope y con los deadlines pedidos
        self.assertEqual(self.deadlines_lanzados(), [5000, 6500])
        for a in self.llamadas():
            self.assertIn("-Dtds.topeNegociacionMin=null", a)
        self.assertEqual(caso["inicial"]["etiqueta"], "p1_pequeno_t_c01_ini_r01")
        self.assertEqual(caso["con_llm"]["etiqueta"], "p1_pequeno_t_c01_llm_r01")
        for k in ("inicial", "con_llm"):
            self.assertTrue(caso[k]["verificacion"]["ok"], caso[k]["verificacion"])
            self.assertIsNone(caso[k]["verificacion"]["tope_negociacion_min"])
            self.assertTrue(Path(caso[k]["carpeta"]).is_dir())
        # lo que pide el encargo para cada caso
        res = caso["llm"]["resultado"]
        self.assertEqual(res["llm_modelo"], "falso:valor=6500")
        self.assertEqual(res["llm_plantilla_version"], cll.leer_version_plantilla(cll.PLANTILLA_P1))
        self.assertIn("deadline", res["llm_prompt"])
        self.assertIn('"deadline_ms": 6500', res["llm_intentos"][0]["respuesta_cruda"])
        self.assertEqual((res["llm_recomendacion"], res["llm_deadline_aplicado_ms"], res["llm_uso_respaldo"]),
                         (6500, 6500, False))
        self.assertIsInstance(res["llm_latencia_ms"], float)
        self.assertIsNone(caso["llm"]["precalentamiento"]["precalentado"])    # LLM falso: no aplica
        self.assertEqual(caso["resumen"]["version_resumen"], 4)
        self.assertTrue((carpeta / "caso_c01" / "resumen.json").is_file())
        self.assertEqual(len(json.loads((carpeta / "llm_registro.json").read_text(encoding="utf-8"))["llamadas"]), 1)
        self.assertEqual((caso["comparacion"]["diferencia_toneladas"], caso["comparacion"]["comparable"]), (1500, True))
        for k in ("corrida_inicial_s", "resumen_s", "llm_latencia_ms", "corrida_llm_s", "caso_s"):
            self.assertIsNotNone(caso["tiempos"][k], k)
        # salidas
        cfg = json.loads((carpeta / "p1_config.json").read_text(encoding="utf-8"))["config"]
        self.assertEqual((cfg["deadline_inicial"], cfg["modelo"], cfg["omitir_si_igual"],
                          cfg["seguir_si_inicial_no_valida"]), (5000, p1.MODELO_POR_DEFECTO, False, True))
        with open(carpeta / "p1_casos.csv", encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual(len(filas), 1)
        self.assertEqual((filas[0]["categoria"], filas[0]["toneladas_inicial"], filas[0]["toneladas_llm"],
                          filas[0]["diferencia_toneladas"]), ("principal", "25000", "26500", "1500"))
        tabla = (carpeta / "p1_tabla.md").read_text(encoding="utf-8")
        self.assertIn("| 1 | 6500 | no | 25000 | 26500 | +1500 | +6.00 |", tabla)
        self.assertIn("Diferencia media: +1500.0 t en 1 casos", tabla)
        self.assertIn("## Casos excluidos de la comparacion principal (informados aparte)\n\nNinguno.", tabla)
        self.assertIn("0 de 1 llamadas usaron el respaldo", tabla)

    def test_respaldo_y_segunda_corrida_aunque_sea_igual(self):
        r = self.correr(self.config(), fallas=[cll.JSON_INVALIDO] * 3)
        caso = r["casos"][0]
        res = caso["llm"]["resultado"]
        self.assertTrue(res["llm_uso_respaldo"])
        self.assertEqual((res["llm_n_intentos"], res["llm_deadline_aplicado_ms"]), (3, 5000))
        self.assertEqual(self.deadlines_lanzados(), [5000, 5000])          # omitir_si_igual = false
        self.assertEqual(caso["categoria"], "principal")
        tabla = (Path(r["carpeta"]) / "p1_tabla.md").read_text(encoding="utf-8")
        self.assertIn("1 de 1 llamadas usaron el respaldo", tabla)
        self.assertIn("- caso 1: los 3 intentos fallaron", tabla)

    def test_x8a_5_ms_inicial_y_respuesta_50(self):
        r = self.correr(self.config(deadline_inicial=5), valor=50)
        self.assertEqual(self.deadlines_lanzados(), [5, 50])
        self.assertEqual(r["casos"][0]["categoria"], "principal")
        f = p1.fila_caso(r["casos"][0])
        self.assertEqual((f["llm_origen_deadline"], f["llm_recomendacion"]), ("LLM", 50))

    def test_x8a_respaldo_a_5000_no_cuenta_como_acierto(self):
        r = self.correr(self.config(deadline_inicial=5), valor=20000)
        self.assertEqual(self.deadlines_lanzados(), [5, 5000])
        caso = r["casos"][0]
        self.assertEqual((caso["categoria"], caso["excluido_de_principal"]), ("respaldo_no_llm", True))
        f = p1.fila_caso(caso)
        self.assertEqual((f["llm_origen_deadline"], f["llm_recomendacion"], f["llm_deadline_aplicado_ms"]),
                         ("respaldo, no LLM", None, 5000))
        tabla = (Path(r["carpeta"]) / "p1_tabla.md").read_text(encoding="utf-8")
        self.assertIn("Ningun caso en la comparacion principal.", tabla)
        self.assertIn("### respaldo_no_llm:", tabla)

    def test_x8a_plan_vacio(self):
        caso = self.correr(self.config(), valor=1111)["casos"][0]
        self.assertEqual((caso["categoria"], caso["motivo_exclusion"]), ("llm_no_valida", "no valida: plan vacio"))
        caso = self.correr(self.config(deadline_inicial=1111, nombre="vi"))["casos"][0]
        self.assertEqual((caso["categoria"], caso["motivo_exclusion"]), ("inicial_no_valida", "no valida: plan vacio"))
        self.assertTrue(caso["con_llm"]["plan"]["valida_p1"])              # se sigue igual: hay segunda corrida

    def test_plantilla_final_en_p1(self):
        ruta = "llm/plantillas/prompt_final_sin_pista.txt"
        r = self.correr(self.config(plantilla=ruta, deadline_inicial=5), valor=50)
        res = r["casos"][0]["llm"]["resultado"]
        self.assertEqual(res["llm_plantilla_version"], "final_sin_pista")
        self.assertIn("entre 1 y 15000", res["llm_prompt"])
        for pista in ("2000 ms", "una vez por segundo", "2001"):
            self.assertNotIn(pista, res["llm_prompt"])
        guardado = json.loads((Path(r["carpeta"]) / "p1_config.json").read_text(encoding="utf-8"))["config"]
        self.assertEqual(guardado["plantilla"], ruta)
        cfg = p1.validar_config_p1({"escenario": "pequeno"})               # defecto: la constante, ya resuelta
        self.assertEqual(os.path.normpath(cfg["plantilla_ruta"]), os.path.normpath(cll.PLANTILLA_P1))
        self.assertEqual(p1.cliente_ollama(dict(cfg, plantilla_ruta=cll.PLANTILLA_FINAL)).version_plantilla,
                         "final_sin_pista")
        with self.assertRaises(ValueError) as e:
            p1.validar_config_p1({"escenario": "pequeno", "plantilla": "no/existe.txt"})
        self.assertIn("no existe la plantilla", str(e.exception))
        # una ejecucion guardada antes de esta clave se retoma con la v4
        del guardado["plantilla"]
        (Path(r["carpeta"]) / "p1_config.json").write_text(json.dumps({"config": guardado}), encoding="utf-8")
        self.assertTrue(p1.preparar(retomar=r["carpeta"])[0]["plantilla_ruta"].endswith("prompt_deadline.txt"))

    def test_omitir_si_igual(self):
        r = self.correr(self.config(omitir_si_igual=True), valor=5000)
        self.assertEqual(r["casos"][0]["categoria"], "omitida_igual")
        self.assertEqual(self.deadlines_lanzados(), [5000])

    def test_inicial_no_valida_sigue_pero_se_excluye(self):
        r = self.correr(self.config(deadline_inicial=4444))
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "inicial_no_valida")
        self.assertTrue(caso["excluido_de_principal"])
        self.assertEqual(self.llamadas_llm, 1)
        self.assertEqual(self.deadlines_lanzados(), [4444, 6500])
        tabla = (Path(r["carpeta"]) / "p1_tabla.md").read_text(encoding="utf-8")
        self.assertIn("Ningun caso en la comparacion principal.", tabla)
        self.assertIn("### inicial_no_valida: la corrida inicial no es valida", tabla)
        self.assertIn("| 1 | NO VALIDA | False |", tabla)

    def test_inicial_no_valida_sin_seguir(self):
        r = self.correr(self.config(deadline_inicial=4444, seguir_si_inicial_no_valida=False, nombre="u"))
        self.assertEqual(r["casos"][0]["categoria"], "inicial_no_valida")
        self.assertEqual((self.llamadas_llm, self.deadlines_lanzados()), (0, [4444]))

    def test_llm_no_valida_por_solapes_y_fallidas(self):
        r = self.correr(self.config(), valor=3333)
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "llm_no_valida")
        self.assertEqual(caso["con_llm"]["plan"]["palas_con_solapes"], ["PA02"])
        self.assertEqual(caso["con_llm"]["estado"], "OK")                  # Java la da por valida; P1 no
        r = self.correr(self.config(nombre="v"), valor=2222)
        self.assertEqual(r["casos"][0]["categoria"], "llm_fallida")
        r = self.correr(self.config(nombre="w", deadline_inicial=2222))
        self.assertEqual(r["casos"][0]["categoria"], "inicial_fallida")
        self.assertEqual(self.llamadas_llm, 2)                             # la inicial fallida no llama al LLM

    def test_detener_y_retomar(self):
        def avisar(m):
            self.mensajes.append(m)
            if m.startswith("Caso 1: PRINCIPAL"):
                (carpeta_p1[0] / "DETENER").write_text("")
        carpeta_p1 = []
        real = p1.preparar

        def preparar(*a, **k):
            cfg, d, nueva = real(*a, **k)
            carpeta_p1.append(d)
            return cfg, d, nueva
        with mock.patch.object(p1, "preparar", preparar):
            r = self.correr(self.config(repeticiones=2), avisar=avisar)
        self.assertTrue(r["detenido"])
        self.assertEqual([c.get("categoria") for c in r["casos"]], ["principal", None])
        self.assertIn("Casos sin terminar: 2.", (Path(r["carpeta"]) / "p1_tabla.md").read_text(encoding="utf-8"))
        (Path(r["carpeta"]) / "DETENER").unlink()
        r2 = self.correr(retomar=r["carpeta"])
        self.assertEqual(r2["carpeta"], r["carpeta"])
        self.assertEqual(r2["por_categoria"], {"principal": 2})
        self.assertEqual(len(self.llamadas()), 4)                          # el caso 1 no se repite
        self.assertEqual(self.llamadas_llm, 2)

    def test_retomar_usa_la_respuesta_ya_obtenida(self):
        class Corta(pl.LanzadorJade):
            def correr(self, nombre, *a, **k):
                if nombre.endswith("_llm"):
                    raise KeyboardInterrupt
                return super().correr(nombre, *a, **k)
        with self.assertRaises(KeyboardInterrupt):
            self.correr(self.config(), valor=7000, lanzador=Corta(compilar=False))
        carpeta = next((self.d / "corridas" / "_p1").iterdir())
        caso = json.loads((carpeta / "caso_c01" / "caso.json").read_text(encoding="utf-8"))
        self.assertFalse(caso["terminado"])
        self.assertEqual(caso["llm"]["resultado"]["llm_deadline_aplicado_ms"], 7000)
        r = self.correr(retomar=str(carpeta), valor=9000)                 # otro valor: no se usa
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "principal")
        self.assertEqual(self.llamadas_llm, 1)
        self.assertEqual(self.deadlines_lanzados(), [5000, 7000])          # la inicial no se relanza
        self.assertTrue(caso["inicial"]["retomada"])
        self.assertIsNotNone(caso["tiempos"]["corrida_inicial_s"])         # conserva la duracion
        self.assertEqual(len(caso["retomas"]), 1)

    def test_nombre_repetido_y_configuracion(self):
        self.correr(self.config())
        with self.assertRaises(ValueError) as e:
            self.correr(self.config())
        self.assertIn("ya existen corridas", str(e.exception))
        with self.assertRaises(ValueError) as e:
            p1.validar_config_p1({"escenario": "chico", "deadline_inicial": 0, "repeticiones": 100, "nombre": "a b",
                                  "precalentar": "si", "techo_ms": 0, "otra": 1, "tiempo_maximo_por_corrida_min": 0})
        for texto in ("claves desconocidas", "chico", "deadline_inicial", "repeticiones", "nombre", "precalentar",
                      "techo_ms", "tiempo_maximo"):
            self.assertIn(texto, str(e.exception))
        c = p1.validar_config_p1({"escenario": "pequeno"})
        self.assertEqual((c["deadline_inicial"], c["repeticiones"], c["modelo"], c["temperatura"], c["semilla"],
                          c["intentos"], c["techo_ms"], c["precalentar"], c["omitir_si_igual"],
                          c["seguir_si_inicial_no_valida"], c["escenario_corto"]),
                         (5000, 1, "qwen3:4b-instruct-2507-q4_K_M", 0, 42, 3, 15000, True, False, True, "pequeno"))

    def test_simular_y_linea_de_comandos(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            codigo = p1.main(["--escenario", "pequeno", "--repeticiones", "2", "--nombre", "s", "--simular",
                              "--salida", str(self.d / "x")])
        self.assertEqual(codigo, 0)
        self.assertIn("corridas/p1_pequeno_s_c02_llm_r01", out.getvalue())
        self.assertIn("tope de la negociacion: ninguno", out.getvalue())
        self.assertEqual(self.llamadas(), [])
        self.assertFalse((self.d / "x").exists())
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(p1.main(["--escenario", "chico", "--simular"]), 2)
        self.assertIn("ERROR", err.getvalue())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            p1.main(["--retomar", "x", "--escenario", "pequeno"])

    def test_con_ollama_comprueba_el_modelo_antes_de_correr(self):
        with ServidorOllamaFalso([{"cuerpo": {}}]) as srv, self.callado():
            with self.assertRaises(ValueError) as e:
                p1.ejecutar_p1(self.config(url=srv.url, modelo="no:instalado"), avisar=self.mensajes.append)
        self.assertIn("ollama pull no:instalado", str(e.exception))
        self.assertEqual(self.llamadas(), [])


# Java falso EN VIVO (P3): imprime la linea [ConfiguracionCorrida] como Java, borra el CSV en vivo de la
# corrida anterior ("[sim] borrado: ..."), escribe <prefijo>negotiations.csv fila por fila y, al final,
# corridas/<etiqueta>/ con configuracion.json, resumen_plan.json y los registros crudos.
# Variables: JAVA_VIVO_FILAS (defecto 30), JAVA_VIVO_PAUSA (s entre filas, defecto 0.03), JAVA_VIVO_PUERTO
# (escucha en ese puerto mientras corre), JAVA_VIVO_NO_BORRA (no borra el CSV previo).
# Por la etiqueta o el deadline: _falla / 2222 sale con codigo 3 despues de 3 filas, sin resumen;
# 4444 -> corrida_valida false. 1111 -> plan vacio (0 t). Toneladas = 20000 + deadline.
# P2: con -Dtds.archivoDeadline vigila ese archivo entre filas como DeadlineEnVivo (mismas lineas en el log) y
# el deadline nuevo vale para las filas siguientes; escribe tambien <prefijo>messages.csv con las filas
# "Iniciando negociacion" de ShovelAgent. JAVA_VIVO_NO_VIGILA: no vigila (Java no confirma);
# JAVA_VIVO_MEZCLA: la primera negociacion despues del cambio queda mezclada (fecha limite con el viejo).
JAVA_VIVO = r"""
import json, os, shutil, socket, sys, time
args = sys.argv[1:]
props = dict(a[2:].split("=", 1) for a in args if a.startswith("-D"))
et = props["tds.etiqueta"]
with open("llamadas.txt", "a") as f:
    f.write(json.dumps(args) + "\n")
dl = int(props.get("tds.deadlineMs", "5000"))
tope = props.get("tds.topeNegociacionMin", "90")
esc = props["tds.escenario"]
print("[ConfiguracionCorrida] etiqueta=%s escenario=%s deadline_ms=%d tope_negociacion=%s umbral_confirmacion_ms=60000 "
      "prob_disconfirm=0.5 peso_espera_pala=2.0 peso_viaje_vacio=1.0 peso_viaje_cargado=1.0 peso_espera_descarga=1.5 "
      "peso_capacidad=1000.0 paso_reoferta_ms=60000 (sin dialogo) (sin ventana) origen={deadline_ms=%s, "
      "umbral_confirmacion_ms=codigo, prob_disconfirm=codigo, peso_espera_pala=codigo, peso_viaje_vacio=codigo, "
      "peso_viaje_cargado=codigo, peso_espera_descarga=codigo, peso_capacidad=codigo, paso_reoferta_ms=codigo, "
      "escenario=propiedad, etiqueta=propiedad, tope_negociacion_min=propiedad}" % (
          et, esc, dl, "sin tope" if tope == "null" else tope + " min",
          "propiedad" if "tds.deadlineMs" in props else "codigo"), flush=True)
pre = esc[:esc.index(".")] + "SinRL"
csv_vivo = pre + "negotiations.csv"
if os.path.exists(csv_vivo) and not os.environ.get("JAVA_VIVO_NO_BORRA"):
    os.remove(csv_vivo)
    print("[sim] borrado: " + csv_vivo, flush=True)
srv = None
if os.environ.get("JAVA_VIVO_PUERTO"):
    srv = socket.socket()
    srv.bind(("127.0.0.1", int(os.environ["JAVA_VIVO_PUERTO"])))
    srv.listen(1)
archivo_dl = props.get("tds.archivoDeadline")
if archivo_dl and not os.environ.get("JAVA_VIVO_NO_VIGILA"):
    print("[DeadlineEnVivo] vigilando %s cada 200 ms (deadline_ms inicial %d)" % (archivo_dl, dl), flush=True)
else:
    archivo_dl = None
dl_inicial, cambios, visto = dl, [], None
msgs_vivo = pre + "messages.csv"
if os.path.exists(msgs_vivo):
    os.remove(msgs_vivo)
fm = open(msgs_vivo, "w", encoding="utf-8", newline="")
fm.write("timestamp,agent,agentAction,sender,receivers,performative,conversationId,content,t_sim_ms\n")
filas = int(os.environ.get("JAVA_VIVO_FILAS", "30"))
pausa = float(os.environ.get("JAVA_VIVO_PAUSA", "0.03"))
motivos = ["recibi inform. ganador acepto", "recibi Disconfirm", "No hubieron propuestas",
           "deadline cumplido. No hubieron propuestas"]
nuevo = not os.path.exists(csv_vivo)
with open(csv_vivo, "a", encoding="utf-8", newline="") as f:
    if nuevo:
        f.write("timestamp,agent,inicioNegociacion,finNegociacion,conversationId,content, duracion, ganador, "
                "proposesRecibidas, refusesRecibidas, informRecibidos, cancelRecibidos, t_sim_ms\n")
    for i in range(filas):
        if ("_falla" in et or dl == 2222) and i == 3:
            sys.exit(3)
        dl_fecha = None
        if archivo_dl and os.path.exists(archivo_dl):
            try:
                texto = open(archivo_dl).read().strip()
            except OSError:                   # archivo justo reemplazado (Windows): como DeadlineEnVivo.java, reintenta
                texto = visto
            if texto != visto:
                visto = texto
                ahora = int(time.time() * 1000)
                try:
                    v = int(texto)
                except ValueError:
                    v = -1
                if v <= 0:
                    print('[DeadlineEnVivo] valor invalido "%s": se ignora (deadline_ms sigue en %d) epoch_ms=%d'
                          % (texto, dl, ahora), flush=True)
                elif v == dl:
                    print("[DeadlineEnVivo] sin cambio: deadline_ms %d epoch_ms=%d" % (dl, ahora), flush=True)
                else:
                    print("[DeadlineEnVivo] cambio aplicado: deadline_ms %d -> %d epoch_ms=%d" % (dl, v, ahora), flush=True)
                    cambios.append({"de": dl, "a": v, "epoch_ms": ahora})
                    if os.environ.get("JAVA_VIVO_MEZCLA"):
                        dl_fecha = dl
                    dl = v
                    time.sleep(0.005)
        ini = int(time.time() * 1000)
        m = motivos[i % 4]
        dur = dl if i % 3 == 0 or (archivo_dl and m.startswith("deadline")) else 1000
        fecha = time.strftime("%a %b %d %H:%M:%S CLST %Y", time.localtime((ini + (dl_fecha or dl)) / 1000.0))
        fm.write("%s.%03d,PA0%d, Iniciando negociacion,sin sender,sin receptores,sin performative,PA0%d CNP-%d, "
                 "deadline: %s (%d ms),-1\n" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ini / 1000.0)),
                                                ini % 1000, i % 3 + 1, i % 3 + 1, i, fecha, dl))
        for ms, agente, accion, emisor, perf in ((0, "PA0%d" % (i % 3 + 1), "SEND", "PA0%d" % (i % 3 + 1), "CFP"),
                                                 (2, "PA0%d" % (i % 3 + 1), "RECEIVE", "Truck1", "PROPOSE")):
            t = ini + ms
            fm.write("%s.%03d,%s,%s,%s,,%s,PA0%d CNP-%d,x,-1\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t / 1000.0)), t % 1000, agente, accion, emisor, perf,
                i % 3 + 1, i))
        fm.flush()
        marca = time.strftime("%Y-%m-%d %H:%M:%S.000", time.localtime((ini + dur) / 1000.0))
        f.write(",".join([marca, "PA0%d" % (i % 3 + 1), str(ini), str(ini + dur), "PA0%d CNP-%d" % (i % 3 + 1, i), m,
                          str(dur), "Truck1" if i % 4 == 0 else "null", "1", "0", "1" if i % 4 == 0 else "0", "0",
                          "-1"]) + "\n")
        f.flush()
        time.sleep(pausa)
fm.close()
d = os.path.join("corridas", et)
os.makedirs(os.path.join(d, "registros_negociacion"))
for suf in ("negotiations.csv", "messages.csv"):
    shutil.copy(pre + suf, os.path.join(d, "registros_negociacion", pre + suf))
cfg = {"etiqueta": et, "escenario": esc, "palas": 3, "camiones": 15, "deadline_ms": dl_inicial,
       "deadline_cambios": cambios, "usar_plan_inicial_fijo": False,
       "tope_negociacion_min": None if tope == "null" else float(tope),
       "origen_parametros": {"deadline_ms": "propiedad", "tope_negociacion_min": "propiedad"}}
if os.environ.get("JAVA_VIVO_SOBRESCRIBE_CFG"):          # P2: configuracion.json que no calza
    cfg["deadline_cambios"] = []
json.dump(cfg, open(os.path.join(d, "configuracion.json"), "w"))
palas = [{"pala": "PA0%d" % i, "solapes": 0} for i in (1, 2, 3)]
plan = {"etiqueta": et, "motivo_fin_negociacion": "negociacion_completa", "corrida_valida": dl != 4444,
        "toneladas_descargadas_en_turno": 0 if dl == 1111 else 20000 + dl, "toneladas_planificadas_en_turno": 21000 + dl,
        "ciclos_planificados_en_turno": 80, "plan_vacio": False, "palas": palas, "solapes_total": 0,
        "duracion_negociacion_inicial_ms": 1000, "negociaciones_total": filas}
json.dump(plan, open(os.path.join(d, "resumen_plan.json"), "w"))
"""


def puerto_libre():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class RepoVivo(RepoFalso):
    """Como RepoFalso, con el java falso EN VIVO."""

    def setUp(self):
        super().setUp()
        (self.d / "java_vivo.py").write_text(JAVA_VIVO)
        p = mock.patch.dict(os.environ, {"TDS_JAVA_CMD": json.dumps([sys.executable, str(self.d / "java_vivo.py")]),
                                         "JAVA_VIVO_FILAS": "30", "JAVA_VIVO_PAUSA": "0.03"})
        p.start()
        self.addCleanup(p.stop)
        self.puerto = puerto_libre()

    def lanzador(self, **kw):
        kw.setdefault("puertos", (self.puerto,))
        return pl.LanzadorJadeVivo(compilar=False, intervalo_s=0.02, espera_puertos_s=5, **kw)

    def csv_vivo(self):
        return self.d / "datosShovelTrucksPequenoSinRLnegotiations.csv"


class LanzadorVivo(RepoVivo):

    def test_sin_vigilar(self):
        r = self.lanzador().correr("p3_pequeno_x_c01_ini", "pequeno", {"deadline_ms": 5000}, self.d / "lote")
        self.assertEqual((r["estado"], r["detenida"], r["disparo"]), ("OK", False, None))
        self.assertEqual((r["config_log"]["deadline_ms"], r["config_log"]["tope_negociacion_min"]), (5000, None))
        self.assertTrue(pl.verificar_log_configuracion(r["config_log"], 5000)["ok"])
        self.assertEqual(r["puertos_despues"]["libres"], True)
        self.assertIn("-Dtds.topeNegociacionMin=null", self.llamadas()[0])
        self.assertTrue((self.d / "lote" / "corrida.json").is_file())

    def test_dispara_y_sigue(self):
        vistos = []

        def al_disparar(negs, d, ctx):
            vistos.append((len(negs), d["n_vistas"], ctx["config_log"]["deadline_ms"], ctx["pid"] > 0))
            return None
        r = self.lanzador().correr("p3_pequeno_x_c01_ini", "pequeno", {"deadline_ms": 5000}, self.d / "lote",
                                   n_disparo=5, al_disparar=al_disparar)
        self.assertEqual(vistos, [(5, 5, 5000, True)])
        self.assertEqual(r["estado"], "OK")
        self.assertGreaterEqual(r["disparo"]["negociaciones_leidas"], 5)
        self.assertIsNone(r["disparo"]["decision"])

    def test_dispara_y_detiene(self):
        primeras = []

        def al_disparar(negs, d, ctx):
            primeras.extend(n.conversacion for n in negs)
            return pl.DETENER
        with mock.patch.dict(os.environ, {"JAVA_VIVO_PUERTO": str(self.puerto), "JAVA_VIVO_FILAS": "400",
                                          "JAVA_VIVO_PAUSA": "0.02"}):
            r = self.lanzador().correr("p3_pequeno_x_c01_ini", "pequeno", {"deadline_ms": 5000}, self.d / "lote",
                                       n_disparo=5, al_disparar=al_disparar)
        self.assertEqual((r["estado"], r["detenida"]), ("detenida", True))
        self.assertEqual(primeras, ["PA0%d CNP-%d" % (i % 3 + 1, i) for i in range(5)])   # orden del archivo
        self.assertFalse(Path(r["carpeta"]).exists())                      # no llego a cerrar el plan
        self.assertGreaterEqual(r["negociaciones_al_detener"], 5)
        self.assertLess(r["negociaciones_al_detener"], 400)
        self.assertEqual(r["puertos_despues"]["libres"], True)            # el puerto del java falso se libero
        self.assertIn("datosShovelTrucksPequenoSinRLnegotiations.csv", r["crudos_detenida"]["archivos"])
        self.assertTrue((self.d / "lote" / "crudos_detenida" / "datosShovelTrucksPequenoSinRLnegotiations.csv").is_file())
        self.assertIsNotNone(r["detencion_epoch_ms"])

    def test_csv_de_la_corrida_anterior(self):
        viejas = ["2026-01-01 00:00:00.000,PA09,1000,2000,PA09 CNP-%d,No hubieron propuestas,1000,null,0,0,0,0,-1" % i
                  for i in range(50)]
        for no_borra in ("", "1"):
            self.csv_vivo().write_text("timestamp,agent,inicioNegociacion,finNegociacion,conversationId,content, duracion, "
                                       "ganador, proposesRecibidas, refusesRecibidas, informRecibidos, cancelRecibidos, "
                                       "t_sim_ms\n" + "\n".join(viejas) + "\n")
            vistos = []
            with mock.patch.dict(os.environ, {"JAVA_VIVO_NO_BORRA": no_borra}):
                r = self.lanzador().correr("p3_pequeno_x_c0%d_ini" % (1 + len(no_borra)), "pequeno",
                                           {"deadline_ms": 5000}, self.d / ("lote" + no_borra), n_disparo=5,
                                           al_disparar=lambda negs, d, ctx: vistos.extend(n.pala for n in negs))
            self.assertEqual(r["estado"], "OK")
            self.assertTrue(r["csv_previo_existia"])
            self.assertNotIn("PA09", vistos)                                # las viejas no cuentan
            self.assertEqual(len(vistos), 5)

    def test_fallida_y_puertos_ocupados(self):
        r = self.lanzador().correr("p3_pequeno_x_falla_c01_ini", "pequeno", {"deadline_ms": 5000}, self.d / "l1",
                                   n_disparo=10, al_disparar=lambda *a: pl.DETENER)
        self.assertEqual((r["estado"], r["disparo"], r["codigo_salida"]), ("fallida", None, 3))
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", self.puerto))
        s.listen(1)
        try:
            n = len(self.llamadas())
            r = self.lanzador().correr("p3_pequeno_x_c02_ini", "pequeno", {"deadline_ms": 5000}, self.d / "l2")
            self.assertEqual(r["estado"], "puertos_ocupados")
            self.assertEqual(len(self.llamadas()), n)                        # no se lanzo
        finally:
            s.close()
        (self.d / "corridas" / "p3_pequeno_x_c03_ini_r01").mkdir(parents=True)
        with self.assertRaises(pl.ErrorLote):
            self.lanzador().correr("p3_pequeno_x_c03_ini", "pequeno", {"deadline_ms": 5000}, self.d / "l3")

    def test_ctrl_c(self):
        def al_disparar(negs, d, ctx):
            raise KeyboardInterrupt
        with mock.patch.dict(os.environ, {"JAVA_VIVO_FILAS": "400", "JAVA_VIVO_PAUSA": "0.02"}):
            r = self.lanzador().correr("p3_pequeno_x_c01_ini", "pequeno", {"deadline_ms": 5000}, self.d / "lote",
                                       n_disparo=5, al_disparar=al_disparar)
        self.assertEqual((r["estado"], r["detenida"]), ("interrumpida", True))
        self.assertEqual(r["puertos_despues"]["libres"], True)


class LineaConfiguracion(unittest.TestCase):

    def test_linea_real(self):
        linea = ("[ConfiguracionCorrida] etiqueta=p1_x_r01 escenario=datosShovelTrucksPequeno.owl deadline_ms=8000 "
                 "tope_negociacion=90.0 min umbral_confirmacion_ms=60000 prob_disconfirm=0.5 peso_espera_pala=2.0 "
                 "peso_viaje_vacio=1.0 peso_viaje_cargado=1.0 peso_espera_descarga=1.5 peso_capacidad=1000.0 "
                 "paso_reoferta_ms=60000 (sin dialogo) (sin ventana) origen={deadline_ms=propiedad, "
                 "umbral_confirmacion_ms=codigo, prob_disconfirm=codigo, peso_espera_pala=codigo, peso_viaje_vacio=codigo, "
                 "peso_viaje_cargado=codigo, peso_espera_descarga=codigo, peso_capacidad=codigo, paso_reoferta_ms=codigo, "
                 "escenario=propiedad, etiqueta=propiedad, tope_negociacion_min=codigo}")
        info = pl.leer_linea_configuracion("levantando mapa\n" + linea + "\n[sim] borrado: x")
        self.assertEqual((info["etiqueta"], info["escenario"], info["deadline_ms"], info["tope_negociacion_min"]),
                         ("p1_x_r01", "datosShovelTrucksPequeno.owl", 8000, 90))
        self.assertEqual(info["parametros"]["peso_espera_pala"], 2)
        self.assertIsInstance(info["parametros"]["peso_espera_pala"], int)
        self.assertEqual(info["parametros"]["prob_disconfirm"], 0.5)
        self.assertEqual(info["parametros"]["origen"]["deadline_ms"], "propiedad")
        v = pl.verificar_log_configuracion(info, 8000)
        self.assertFalse(v["ok"])
        self.assertEqual(len(v["problemas"]), 2)                     # tope 90 y su origen "codigo"
        self.assertIsNone(pl.leer_linea_configuracion("sin la linea"))
        self.assertFalse(pl.verificar_log_configuracion(None, 5000)["ok"])

    def test_escenario_y_prefijo(self):
        self.assertEqual(pl.contar_escenario(REPO / "datosShovelTrucksPequeno.owl"), {"palas": 5, "camiones": 15})
        self.assertEqual(pl.prefijo_registros("datosShovelTrucksGrande_original.owl"), "datosShovelTrucksGrande_originalSinRL")


class LanzadorSimulado:
    """Lanzador simulado para P3: devuelve resultados armados a mano, por corrida. Cada guion es un dict con
    estado (OK / detenida / fallida...), y opcionalmente puertos_libres (False = siguen ocupados al detener).
    Si se pide vigilar y el guion trae disparar=True, llama a al_disparar con 5 negociaciones de ejemplo."""

    def __init__(self, guiones):
        self.guiones = list(guiones)
        self.llamadas = []

    def correr(self, nombre, escenario, parametros, dir_lote, tope_negociacion_min=None, n_disparo=None,
               al_disparar=None, al_lanzar=None):
        g = self.guiones.pop(0)
        if al_lanzar is not None:
            al_lanzar({"pid": 4321, "t0_epoch_ms": 1000})
        self.llamadas.append({"nombre": nombre, "deadline": parametros["deadline_ms"], "tope": tope_negociacion_min,
                              "n_disparo": n_disparo})
        et = nombre + "_r01"
        res = {"etiqueta": et, "carpeta": str(Path(correr_lote.REPO) / "corridas" / et), "estado": g["estado"],
               "motivo": g.get("motivo"), "duracion_s": 1.0, "inicio_epoch_ms": 1000, "fin_epoch_ms": 2000,
               "config_log": None, "disparo": None, "detenida": False, "puertos_despues": None, "pid": 4321}
        if g.get("disparar") and al_disparar is not None:
            negs = negociaciones_ejemplo()[:5]
            d = {"n_vistas": 5, "negociaciones_leidas": 5, "segundos_desde_lanzamiento": 0.5,
                 "fin_ultima_ms": negs[-1].fin_ms, "hora_deteccion_ms": 1500}
            d["decision"] = al_disparar(negs, d, {"pid": 4321, "t0_epoch_ms": 1000, "config_log": None})
            res["disparo"] = d
        if g["estado"] == "OK":                      # como lo deja Java al cerrar el plan
            Path(res["carpeta"]).mkdir(parents=True)
            pl.escribir_json(Path(res["carpeta"]) / "configuracion.json", {
                "deadline_ms": parametros["deadline_ms"], "tope_negociacion_min": None, "usar_plan_inicial_fijo": False,
                "origen_parametros": {"deadline_ms": "propiedad"}})
            pl.escribir_json(Path(res["carpeta"]) / "resumen_plan.json", {
                "corrida_valida": True, "solapes_total": 0, "palas": [], "toneladas_descargadas_en_turno": 1})
        if g["estado"] == "detenida":
            res.update(detenida=True, detencion_epoch_ms=1600, negociaciones_al_detener=7,
                       puertos_despues={"puertos": [1099, 7778], "libres": g.get("puertos_libres", True),
                                        "ocupados": [] if g.get("puertos_libres", True) else [{"puerto": 1099,
                                                                                               "pid": 99}],
                                        "espera_s": 0.1})
        return res


class P3(RepoVivo):
    """P3 con el java falso EN VIVO (LanzadorJadeVivo real) y LLMFalso."""

    def setUp(self):
        super().setUp()
        self.mensajes = []
        self.clientes = []

    def fabrica(self, valor=None, funcion=None, fallas=()):
        marcas = self.marcas = {"info": [], "vram": []}

        class Marcado(cll.LLMFalso):
            """Anota cuando se consultan los datos del modelo y la VRAM (las dos consultas a Ollama que P3 saca
            del tramo disparo -> detencion)."""
            def _info_modelo(self):
                marcas["info"].append(cll._ahora_ms())
                return super()._info_modelo()

            def _vram_modelo(self):
                marcas["vram"].append(cll._ahora_ms())
                return 1

        def crear(cfg):
            c = Marcado(valor=valor, funcion=funcion, fallas=fallas, medir_costo=True, linea_base_s=0,
                        comando_gpu=None, modulo_psutil=None,
                        ruta_registro=cfg["_ruta_registro"], tope_negociacion_min=None,
                        plantilla=cfg["plantilla_ruta"])
            self.clientes.append(c)
            return c
        return crear

    def config(self, **kw):
        c = {"escenario": "pequeno", "nombre": "t", "n_disparo": 5, "compilar": False, "intervalo_lectura_s": 0.02,
             "espera_puertos_s": 5, "salida": str(self.d / "corridas" / "_p3")}
        c.update(kw)
        return c

    def correr(self, config=None, valor=None, funcion=None, fallas=(), lanzador=None, avisar=None, filas=120):
        if valor is None and funcion is None:
            valor = 5000
        env = {"JAVA_VIVO_FILAS": str(filas), "JAVA_VIVO_PAUSA": "0.02", "JAVA_VIVO_PUERTO": str(self.puerto)}
        with self.callado(), mock.patch.dict(os.environ, env):
            return p3.ejecutar_p3(config or self.config(), lanzador=lanzador or self.lanzador(),
                                  fabrica_cliente=self.fabrica(valor, funcion, fallas),
                                  avisar=avisar or self.mensajes.append)

    def lanzados(self):
        """(deadline, tope) de cada lanzamiento de java."""
        return [(next(int(x.split("=")[1]) for x in a if x.startswith("-Dtds.deadlineMs=")),
                 next(x.split("=")[1] for x in a if x.startswith("-Dtds.topeNegociacionMin="))) for a in self.llamadas()]

    def test_sin_reinicio(self):
        r = self.correr(valor=5000)
        carpeta = Path(r["carpeta"])
        caso = json.loads((carpeta / "caso_c01" / "caso.json").read_text(encoding="utf-8"))
        self.assertEqual(caso["categoria"], "sin_reinicio")
        self.assertEqual(self.lanzados(), [(5000, "null")])
        self.assertFalse(caso["hubo_reinicio"])
        self.assertEqual((caso["n_disparo"], caso["disparos"][0]["n_vistas"]), (5, 5))
        self.assertGreaterEqual(caso["disparos"][0]["negociaciones_leidas"], 5)
        self.assertFalse(caso["disparos"][0]["reinicia"])
        llm = caso["disparos"][0]["llm"]
        self.assertEqual((llm["llm_deadline_aplicado_ms"], llm["llm_uso_respaldo"]), (5000, False))
        for k in ("llm_modelo", "llm_plantilla_version", "llm_prompt", "llm_intentos", "llm_latencia_ms"):
            self.assertIn(k, llm)
        self.assertIn("en_curso", llm["llm_prompt"])
        self.assertEqual(caso["plantilla"]["version"], llm["llm_plantilla_version"])
        self.assertEqual(caso["plantilla"]["archivo"], "llm/plantillas/prompt_deadline.txt")
        # el resumen: exactamente N, en curso, con los parametros de la linea del log
        res = json.loads((carpeta / "caso_c01" / "resumen.json").read_text(encoding="utf-8"))
        self.assertEqual(res["cobertura"]["negociaciones_vistas"], 5)
        self.assertEqual(res["motivo_fin_negociacion"], "en_curso")
        self.assertEqual((res["respuestas_camiones"]["respuestas"], res["respuestas_camiones"]["tiempo_mediana_ms"]), (5, 2))
        self.assertTrue(caso["disparos"][0]["resumen"]["parametros_desde_log"])
        self.assertEqual(caso["escenario_resumen"]["fuente"], "tabla")     # los .owl de la prueba estan vacios
        self.assertEqual((caso["escenario_resumen"]["palas"], caso["escenario_resumen"]["camiones"]), (5, 15))
        # pid de java para medir su CPU mientras responde el LLM
        self.assertEqual(caso["disparos"][0]["pid_java"], caso["corridas"][0]["pid"])
        self.assertEqual(self.clientes[0].pid_java, caso["corridas"][0]["pid"])
        v = caso["corridas"][0]["verificacion"]
        self.assertEqual((v["fuente"], v["ok"]), ("configuracion.json", True))
        self.assertEqual(caso["plan_final"]["toneladas_descargadas_en_turno"], 25000)
        self.assertEqual((caso["plan_final"]["valida"], caso["deadline_final_ms"]), (True, 5000))
        self.assertEqual(caso["descartado"]["segundos"], 0)
        self.assertIsNotNone(caso["tiempos"]["caso_s"])
        self.assertIn("precalentamiento", caso)
        # datos del modelo leidos antes de lanzar; la medicion se cierra en el mismo caso (sin reinicio)
        self.assertEqual(len(self.marcas["info"]), 1)
        self.assertLess(self.marcas["info"][0], caso["corridas"][0]["inicio_epoch_ms"])
        self.assertIsNotNone(caso["tiempos"]["datos_modelo_ms"])
        self.assertFalse(llm["llm_costo_pendiente"])
        self.assertEqual(llm["llm_costo"]["vram_modelo_bytes"], 1)
        self.assertEqual(len(json.loads((carpeta / "llm_registro.json").read_text(encoding="utf-8"))["llamadas"]), 1)
        self.assertGreaterEqual(caso["disparos"][0]["segundos_desde_precalentamiento"], 0)
        for f in ("p3_config.json", "p3_casos.csv", "p3_tabla.md", "llm_registro.json"):
            self.assertTrue((carpeta / f).is_file(), f)
        self.assertEqual(r["por_categoria"], {"sin_reinicio": 1})

    def test_reinicio(self):
        r = self.correr(valor=8000)
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "reinicio", caso.get("motivo"))
        self.assertEqual(self.lanzados(), [(5000, "null"), (8000, "null")])
        ini, rei = caso["corridas"]
        self.assertEqual((ini["etiqueta"], rei["etiqueta"]), ("p3_pequeno_t_c01_ini_r01", "p3_pequeno_t_c01_rei_r01"))
        self.assertEqual((ini["estado"], rei["estado"]), ("detenida", "OK"))
        self.assertEqual((ini["vigilada"], rei["vigilada"]), (True, False))   # la reiniciada no vuelve a disparar
        self.assertEqual(len(caso["disparos"]), 1)
        self.assertEqual(ini["verificacion"]["fuente"], "log")
        self.assertTrue(ini["verificacion"]["ok"], ini["verificacion"])
        self.assertEqual(rei["verificacion"]["fuente"], "configuracion.json")
        self.assertTrue(rei["verificacion"]["ok"])
        self.assertEqual(ini["puertos_despues"]["libres"], True)
        self.assertFalse(Path(ini["carpeta"]).exists())
        self.assertTrue((Path(r["carpeta"]) / "caso_c01" / "jade_ini" / "crudos_detenida").is_dir())
        self.assertTrue((Path(r["carpeta"]) / "caso_c01" / "jade_rei" / "corrida.json").is_file())
        self.assertTrue(caso["hubo_reinicio"])
        self.assertEqual(caso["deadline_final_ms"], 8000)
        self.assertEqual(caso["plan_final"]["toneladas_descargadas_en_turno"], 28000)
        self.assertEqual(caso["plan_final"]["etiqueta"], "p3_pequeno_t_c01_rei_r01")
        self.assertGreaterEqual(caso["descartado"]["negociaciones"], 5)
        self.assertGreater(caso["descartado"]["segundos"], 0)
        self.assertGreaterEqual(caso["descartado"]["segundos_hasta_relanzar"], caso["descartado"]["segundos"])
        # las consultas a Ollama quedan fuera del tramo disparo -> detencion: datos del modelo antes de lanzar,
        # VRAM y registro despues de relanzar
        llm = caso["disparos"][0]["llm"]
        self.assertLess(self.marcas["info"][0], ini["inicio_epoch_ms"])
        self.assertEqual(len(self.marcas["vram"]), 1)
        self.assertGreaterEqual(self.marcas["vram"][0], rei["inicio_epoch_ms"])
        self.assertGreaterEqual(llm["marcas_tiempo"]["medicion_cierre_epoch_ms"], rei["inicio_epoch_ms"])
        self.assertLessEqual(llm["marcas_tiempo"]["llamada_fin_epoch_ms"], ini["detencion_epoch_ms"])
        self.assertFalse(llm["llm_costo_pendiente"])
        self.assertIsNotNone(llm["llm_costo"])
        self.assertEqual(len(json.loads((Path(r["carpeta"]) / "llm_registro.json").read_text(encoding="utf-8"))
                             ["llamadas"]), 1)
        with open(Path(r["carpeta"]) / "p3_casos.csv", encoding="utf-8") as f:
            fila = next(csv.DictReader(f))
        self.assertEqual((fila["categoria"], fila["hubo_reinicio"], fila["puertos_libres"], fila["configuracion_ok"]),
                         ("reinicio", "True", "True", "True"))

    def test_x8a_5_ms_inicial_reinicia_con_50(self):
        caso = self.correr(self.config(deadline_inicial=5), valor=50)["casos"][0]
        self.assertEqual((caso["categoria"], caso["deadline_final_ms"]), ("reinicio", 50))
        self.assertEqual(self.lanzados(), [(5, "null"), (50, "null")])

    def test_x8a_respaldo_a_5000_no_cuenta_como_acierto(self):
        caso = self.correr(self.config(deadline_inicial=5), valor=20000)["casos"][0]
        self.assertEqual((caso["categoria"], caso["deadline_final_ms"]), ("reinicio_respaldo", 5000))
        self.assertIn("los 3 intentos fallaron", caso["motivo"])
        self.assertEqual(p3.fila_caso(caso)["llm_origen_deadline"], "respaldo, no LLM")

    def test_x8a_plan_vacio(self):
        caso = self.correr(valor=1111)["casos"][0]
        self.assertEqual((caso["categoria"], caso["motivo"]), ("no_valida", "no valida: plan vacio"))

    def test_respaldo_no_reinicia(self):
        caso = self.correr(fallas=("json_invalido",) * 3, valor=9000)["casos"][0]
        self.assertEqual(caso["categoria"], "sin_reinicio_respaldo")
        self.assertEqual(len(caso["corridas"]), 1)
        llm = caso["disparos"][0]["llm"]
        self.assertEqual((llm["llm_uso_respaldo"], llm["llm_deadline_aplicado_ms"], llm["llm_n_intentos"]),
                         (True, 5000, 3))

    def test_inicial_fallida_sin_disparo_y_no_valida(self):
        caso = self.correr(self.config(deadline_inicial=2222, nombre="f"))["casos"][0]
        self.assertEqual((caso["categoria"], caso["disparos"]), ("inicial_fallida", []))
        caso = self.correr(self.config(n_disparo=500, nombre="s"), filas=20)["casos"][0]
        self.assertEqual(caso["categoria"], "sin_disparo")
        caso = self.correr(self.config(nombre="r"), valor=2222)["casos"][0]
        self.assertEqual(caso["categoria"], "reinicio_fallida")
        caso = self.correr(self.config(nombre="n"), valor=4444)["casos"][0]
        self.assertEqual(caso["categoria"], "no_valida")
        self.assertEqual(self.lanzados(), [(2222, "null"), (5000, "null"), (5000, "null"), (2222, "null"),
                                           (5000, "null"), (4444, "null")])

    def test_dos_reinicios(self):
        r = self.correr(self.config(max_reinicios=2), funcion=lambda resumen, actual: actual + 1000)
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "reinicio", caso.get("motivo"))
        self.assertEqual([c["etiqueta"] for c in caso["corridas"]],
                         ["p3_pequeno_t_c01_ini_r01", "p3_pequeno_t_c01_rei1_r01", "p3_pequeno_t_c01_rei2_r01"])
        self.assertEqual(self.lanzados(), [(5000, "null"), (6000, "null"), (7000, "null")])
        self.assertEqual([d["deadline_vigente_ms"] for d in caso["disparos"]], [5000, 6000])
        self.assertTrue((Path(r["carpeta"]) / "caso_c01" / "resumen_2.json").is_file())
        self.assertEqual(caso["reinicios"], 2)

    def test_puertos_ocupados(self):
        # antes de lanzar: otro proceso escucha
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", self.puerto))
        s.listen(1)
        try:
            caso = self.correr(self.config(nombre="a"))["casos"][0]
        finally:
            s.close()
        self.assertEqual(caso["categoria"], "puertos_ocupados")
        self.assertEqual(self.llamadas(), [])
        # despues de detener siguen ocupados: no se relanza ni se busca un rodeo
        sim = LanzadorSimulado([{"estado": "detenida", "disparar": True, "puertos_libres": False}])
        caso = self.correr(self.config(nombre="b"), valor=8000, lanzador=sim)["casos"][0]
        self.assertEqual(caso["categoria"], "puertos_ocupados")
        self.assertIn("siguen ocupados", caso["motivo"])
        self.assertFalse(caso["disparos"][0]["llm"]["llm_costo_pendiente"])      # se cerro al cerrar el caso
        self.assertEqual(len(sim.llamadas), 1)
        self.assertEqual(sim.llamadas[0]["tope"], None)

    def test_simulado_reinicio_y_sin_reinicio(self):
        sim = LanzadorSimulado([{"estado": "detenida", "disparar": True}, {"estado": "OK"}])
        r = self.correr(self.config(nombre="c"), valor=7000, lanzador=sim)
        self.assertEqual([(x["deadline"], x["n_disparo"]) for x in sim.llamadas], [(5000, 5), (7000, None)])
        self.assertEqual(r["casos"][0]["descartado"]["negociaciones"], 7)
        # la verificacion de la corrida detenida sin linea en el log falla: se informa
        self.assertEqual(r["casos"][0]["categoria"], "configuracion_no_verificada")
        self.assertFalse(r["casos"][0]["corridas"][0]["verificacion"]["ok"])

    def test_ctrl_c_y_detener(self):
        def corta(resumen, actual):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.correr(self.config(nombre="k"), funcion=corta, filas=400)
        carpeta = next((self.d / "corridas" / "_p3").glob("k_*"))
        caso = json.loads((carpeta / "caso_c01" / "caso.json").read_text(encoding="utf-8"))
        self.assertEqual(caso["categoria"], "interrumpido")
        self.assertIn("interrumpido", (carpeta / "p3_casos.csv").read_text(encoding="utf-8"))

        def avisar(m):
            self.mensajes.append(m)
            if m.startswith("Caso 1: SIN_REINICIO"):
                (Path([x for x in self.mensajes if "Carpeta: " in x][-1].split("Carpeta: ")[1]) / "DETENER").write_text("")
        r = self.correr(self.config(nombre="d", repeticiones=2), avisar=avisar)
        self.assertTrue(r["detenido"])
        self.assertEqual(len(r["casos"]), 1)

    def test_configuracion_simular_y_comando(self):
        (self.d / "otro.owl").write_text("")
        with self.assertRaises(ValueError) as e:
            p3.validar_config_p3({"escenario": "otro.owl", "max_reinicios": 0, "x": 1, "plantilla": "no/existe.txt"})
        texto = str(e.exception)
        for parte in ("claves desconocidas", "'n_disparo' es obligatorio", "max_reinicios", "no existe la plantilla"):
            self.assertIn(parte, texto)
        for validar in (p3.validar_config_p3, p2.validar_config_p2):       # X8a: deadline inicial de 1 o mas
            for v in (1, 5, 2000):
                self.assertEqual(validar({"escenario": "pequeno", "deadline_inicial": v})["deadline_inicial"], v)
            with self.assertRaises(ValueError):
                validar({"escenario": "pequeno", "deadline_inicial": 0})
        cfg = p3.validar_config_p3({"escenario": "grande"})
        self.assertEqual((cfg["n_efectivo"], cfg["deadline_inicial"], cfg["max_reinicios"], cfg["temperatura"],
                          cfg["semilla"], cfg["techo_ms"], cfg["intentos"], cfg["precalentar"]),
                         (400, 5000, 1, 0, 42, 15000, 3, True))
        self.assertEqual(cfg["plantilla_ruta"], cll.PLANTILLA)
        self.assertEqual(p3.validar_config_p3({"escenario": "mediano", "n_disparo": 160})["n_efectivo"], 160)
        self.assertEqual(p3.nombres_corridas(p3.validar_config_p3({"escenario": "pequeno", "max_reinicios": 2}), 3),
                         ["p3_pequeno_prueba_c03_ini", "p3_pequeno_prueba_c03_rei1", "p3_pequeno_prueba_c03_rei2"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(p3.main(["--escenario", "pequeno", "--nombre", "s", "--simular",
                                      "--salida", str(self.d / "x")]), 0)
        self.assertIn("corridas/p3_pequeno_s_c01_ini_r01", out.getvalue())
        self.assertIn("N = 40", out.getvalue())
        self.assertIn("tope de la negociacion: ninguno", out.getvalue())
        self.assertEqual(self.llamadas(), [])
        self.assertFalse((self.d / "x").exists())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(p3.main(["--escenario", "chico", "--simular"]), 2)
        (self.d / "corridas" / "p3_pequeno_t_c01_rei_r01").mkdir(parents=True)
        with self.assertRaises(ValueError) as e:
            p3.preparar(self.config())
        self.assertIn("usa otro nombre", str(e.exception))

    def test_con_ollama_comprueba_el_modelo_antes_de_correr(self):
        with ServidorOllamaFalso([{"cuerpo": {}}]) as srv, self.callado():
            with self.assertRaises(ValueError) as e:
                p3.ejecutar_p3(self.config(url=srv.url, modelo="no:instalado"), avisar=self.mensajes.append)
        self.assertIn("ollama pull no:instalado", str(e.exception))
        self.assertEqual(self.llamadas(), [])


class P2(RepoVivo):
    """P2 con el java falso EN VIVO (vigila el archivo del deadline como DeadlineEnVivo) y LLMFalso."""
    fabrica = P3.fabrica
    lanzados = P3.lanzados

    def setUp(self):
        super().setUp()
        self.mensajes = []
        self.clientes = []

    def config(self, **kw):
        c = {"escenario": "pequeno", "nombre": "t", "n_disparo": 5, "compilar": False, "intervalo_lectura_s": 0.02,
             "espera_puertos_s": 5, "espera_confirmacion_s": 5, "margen_mezcla_ms": 30,
             "salida": str(self.d / "corridas" / "_p2")}
        c.update(kw)
        return c

    def correr(self, config=None, valor=None, funcion=None, fallas=(), avisar=None, filas=150, env=None):
        if valor is None and funcion is None:
            valor = 5000
        e = {"JAVA_VIVO_FILAS": str(filas), "JAVA_VIVO_PAUSA": "0.02", "JAVA_VIVO_PUERTO": str(self.puerto)}
        e.update(env or {})
        with self.callado(), mock.patch.dict(os.environ, e):
            return p2.ejecutar_p2(config or self.config(), lanzador=self.lanzador(),
                                  fabrica_cliente=self.fabrica(valor, funcion, fallas),
                                  avisar=avisar or self.mensajes.append)

    def test_cambio_en_vivo_sin_detener(self):
        r = self.correr(valor=8000)
        carpeta = Path(r["carpeta"])
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "cambio", caso.get("motivo"))
        # una sola corrida, sin detenerla, lanzada con el archivo que vigila Java (antes de -cp)
        self.assertEqual(self.lanzados(), [(5000, "null")])
        args = self.llamadas()[0]
        prop = "-Dtds.archivoDeadline=" + caso["archivo_deadline"]
        self.assertIn(prop, args)
        self.assertLess(args.index(prop), args.index("-cp"))
        self.assertEqual(Path(caso["archivo_deadline"]), (carpeta / "caso_c01" / "deadline_en_vivo.txt").resolve())
        self.assertEqual(Path(caso["archivo_deadline"]).read_text(encoding="utf-8").strip(), "8000")
        cor = caso["corridas"][0]
        self.assertEqual((cor["etiqueta"], cor["estado"], cor["detenida"]), ("p2_pequeno_t_c01_r01", "OK", False))
        # el cambio: escrito, confirmado por la linea de Java, y registrado
        d = caso["disparos"][0]
        self.assertTrue(d["cambia"])
        c = d["cambio"]
        self.assertEqual((c["accion"], c["confirmado"], c["de_ms"], c["a_ms"]), ("escrito", True, 5000, 8000))
        self.assertGreaterEqual(c["ms_escrito_a_java"], 0)
        self.assertIn("cambio aplicado: deadline_ms 5000 -> 8000", c["linea"])
        self.assertEqual(cor["lineas_deadline_en_vivo"]["aplicados"][0]["epoch_ms"], c["epoch_ms_java"])
        self.assertTrue(cor["lineas_deadline_en_vivo"]["vigilando"])
        # configuracion.json: deadline_ms = el inicial y deadline_cambios con el cambio
        v = cor["verificacion"]
        self.assertTrue(v["ok"], v)
        self.assertEqual((v["deadline_ms"], [(x["de"], x["a"]) for x in v["deadline_cambios"]]), (5000, [(5000, 8000)]))
        res = json.loads((carpeta / "caso_c01" / "resumen.json").read_text(encoding="utf-8"))["respuestas_camiones"]
        self.assertEqual((res["respuestas"], res["tiempo_mediana_ms"]), (5, 2))      # messages.csv leido en vivo
        # analisis: las anteriores con 5000, las posteriores con 8000, las abiertas con el viejo
        an = caso["analisis_cambio"]
        self.assertEqual(sum(an["por_deadline_declarado"].values()), 150)
        self.assertEqual(set(an["por_deadline_declarado"]), {"5000", "8000"})
        self.assertEqual((an["antes_con_otro_valor"], an["despues_con_otro_valor"], an["mezcladas"]), ([], [], []))
        self.assertGreater(len(an["abiertas_al_cambio"]), 0)
        self.assertEqual(an["abiertas_con_valor_viejo"], len(an["abiertas_al_cambio"]))
        self.assertEqual(sorted(an["primera_con_nuevo_por_pala"]), ["PA01", "PA02", "PA03"])
        self.assertGreaterEqual(an["cerradas_al_cambio"], 0)
        self.assertEqual((caso["hubo_cambio"], caso["deadline_final_ms"]), (True, 8000))
        self.assertEqual(caso["cambio_resumen"]["mezcladas"], 0)
        self.assertEqual(caso["plan_final"]["toneladas_descargadas_en_turno"], 28000)
        # la medicion (VRAM y registro) se cierra despues de escribir el cambio
        llm = d["llm"]
        self.assertEqual(len(self.marcas["vram"]), 1)
        self.assertGreaterEqual(self.marcas["vram"][0], c["escrito_epoch_ms"])
        self.assertLess(self.marcas["info"][0], cor["inicio_epoch_ms"])
        self.assertFalse(llm["llm_costo_pendiente"])
        self.assertEqual(len(json.loads((carpeta / "llm_registro.json").read_text(encoding="utf-8"))["llamadas"]), 1)
        with open(carpeta / "p2_casos.csv", encoding="utf-8") as f:
            fila = next(csv.DictReader(f))
        self.assertEqual((fila["categoria"], fila["cambio_confirmado"], fila["mezcladas"], fila["deadline_final_ms"]),
                         ("cambio", "True", "0", "8000"))
        self.assertIn("| cambio |", (carpeta / "p2_tabla.md").read_text(encoding="utf-8"))
        self.assertTrue((carpeta / "p2_config.json").is_file())
        self.assertTrue(any("Java aplico el cambio en vivo" in m for m in self.mensajes))

    def test_sin_cambio(self):
        r = self.correr(valor=5000)
        caso = r["casos"][0]
        self.assertEqual(caso["categoria"], "sin_cambio", caso.get("motivo"))
        self.assertFalse(Path(caso["archivo_deadline"]).exists())          # no se escribe nada
        self.assertEqual(caso["disparos"][0]["cambio"], {"accion": "sin_cambio", "valor_ms": 5000})
        cor = caso["corridas"][0]
        self.assertTrue(cor["verificacion"]["ok"], cor["verificacion"])
        self.assertEqual(cor["verificacion"]["deadline_cambios"], [])
        self.assertEqual((cor["lineas_deadline_en_vivo"]["vigilando"], cor["lineas_deadline_en_vivo"]["aplicados"]),
                         (True, []))
        self.assertEqual(caso["analisis_cambio"]["por_deadline_declarado"], {"5000": 150})
        self.assertNotIn("cambio", caso["analisis_cambio"])
        self.assertEqual((caso["hubo_cambio"], caso["deadline_final_ms"]), (False, 5000))
        self.assertFalse(caso["disparos"][0]["llm"]["llm_costo_pendiente"])

    def test_x8a_5_ms_inicial_cambia_en_vivo_a_50(self):
        caso = self.correr(self.config(deadline_inicial=5), valor=50)["casos"][0]
        self.assertEqual((caso["categoria"], caso["deadline_final_ms"]), ("cambio", 50), caso.get("motivo"))
        self.assertEqual(self.lanzados(), [(5, "null")])

    def test_x8a_respaldo_a_5000_no_cuenta_como_acierto(self):
        caso = self.correr(self.config(deadline_inicial=5), valor=20000)["casos"][0]
        self.assertEqual((caso["categoria"], caso["deadline_final_ms"]), ("cambio_respaldo", 5000), caso.get("motivo"))
        self.assertIn("los 3 intentos fallaron", caso["motivo"])
        self.assertEqual(p2.fila_caso(caso)["llm_origen_deadline"], "respaldo, no LLM")

    def test_x8a_plan_vacio(self):
        caso = self.correr(valor=1111)["casos"][0]
        self.assertEqual((caso["categoria"], caso["motivo"]), ("no_valida", "no valida: plan vacio"))

    def test_respaldo_no_cambia(self):
        caso = self.correr(fallas=("json_invalido",) * 3, valor=9000)["casos"][0]
        self.assertEqual(caso["categoria"], "sin_cambio_respaldo")
        self.assertFalse(Path(caso["archivo_deadline"]).exists())
        llm = caso["disparos"][0]["llm"]
        self.assertEqual((llm["llm_uso_respaldo"], llm["llm_deadline_aplicado_ms"]), (True, 5000))

    def test_cambio_no_confirmado(self):
        caso = self.correr(self.config(espera_confirmacion_s=0.5), valor=8000,
                           env={"JAVA_VIVO_NO_VIGILA": "1"})["casos"][0]
        self.assertEqual(caso["categoria"], "cambio_no_confirmado")
        self.assertIn("no trae la linea del cambio", caso["motivo"])
        c = caso["disparos"][0]["cambio"]
        self.assertEqual((c["accion"], c["confirmado"], c["epoch_ms_java"]), ("escrito", False, None))
        self.assertGreaterEqual(c["segundos_espera"], 0.5)
        self.assertEqual(caso["corridas"][0]["estado"], "OK")             # la corrida siguio
        self.assertEqual(caso["deadline_final_ms"], 5000)

    def test_negociacion_mezclada_se_marca(self):
        caso = self.correr(valor=8000, env={"JAVA_VIVO_MEZCLA": "1"})["casos"][0]
        self.assertEqual(caso["categoria"], "cambio", caso.get("motivo"))
        an = caso["analisis_cambio"]
        self.assertEqual(len(an["mezcladas"]), 1)
        m = [x for x in an["cerca_del_cambio"] if x["mezclada"]][0]
        self.assertEqual((m["declarado_ms"], m["segun_fecha_limite_ms"]), (8000, 5000))
        self.assertEqual(caso["cambio_resumen"]["mezcladas"], 1)

    def test_configuracion_no_verificada(self):
        caso = self.correr(valor=8000, env={"JAVA_VIVO_SOBRESCRIBE_CFG": "1"})["casos"][0]
        self.assertEqual(caso["categoria"], "configuracion_no_verificada")
        self.assertIn("deadline_cambios = []", caso["motivo"])

    def test_fallida_sin_disparo_y_no_valida(self):
        caso = self.correr(self.config(deadline_inicial=2222, nombre="f"))["casos"][0]
        self.assertEqual((caso["categoria"], caso["disparos"]), ("fallida", []))
        caso = self.correr(self.config(n_disparo=500, nombre="s"), filas=20)["casos"][0]
        self.assertEqual(caso["categoria"], "sin_disparo")
        caso = self.correr(self.config(nombre="n"), valor=4444)["casos"][0]      # el java falso: 4444 -> no valida
        self.assertEqual(caso["categoria"], "no_valida")
        self.assertEqual(self.lanzados(), [(2222, "null"), (5000, "null"), (5000, "null")])

    def test_puertos_ocupados(self):
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", self.puerto))
        s.listen(1)
        try:
            caso = self.correr()["casos"][0]
        finally:
            s.close()
        self.assertEqual(caso["categoria"], "puertos_ocupados")
        self.assertEqual(self.llamadas(), [])

    def test_ctrl_c_y_detener(self):
        def corta(resumen, actual):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.correr(self.config(nombre="k"), funcion=corta, filas=400)
        carpeta = next((self.d / "corridas" / "_p2").glob("k_*"))
        caso = json.loads((carpeta / "caso_c01" / "caso.json").read_text(encoding="utf-8"))
        self.assertEqual(caso["categoria"], "interrumpido")
        self.assertIn("interrumpido", (carpeta / "p2_casos.csv").read_text(encoding="utf-8"))

        def avisar(m):
            self.mensajes.append(m)
            if m.startswith("Caso 1: SIN_CAMBIO"):
                (Path([x for x in self.mensajes if "Carpeta: " in x][-1].split("Carpeta: ")[1]) / "DETENER").write_text("")
        r = self.correr(self.config(nombre="d", repeticiones=2), avisar=avisar)
        self.assertTrue(r["detenido"])
        self.assertEqual(len(r["casos"]), 1)

    def test_lanzador_propiedades_extra_y_log_en_contexto(self):
        vistos = []

        def al_disparar(negs, d, ctx):
            vistos.append(Path(ctx["log"]).is_file())
        lz = self.lanzador()
        r = lz.correr("p2_pequeno_x_c01", "pequeno", {"deadline_ms": 5000}, self.d / "lote", n_disparo=3,
                      al_disparar=al_disparar, propiedades_extra=["-Dtds.archivoDeadline=a.txt"])
        self.assertEqual((r["estado"], vistos), ("OK", [True]))
        args = self.llamadas()[0]
        self.assertEqual(args[args.index("-cp") - 1], "-Dtds.archivoDeadline=a.txt")
        self.assertIn("-Dtds.archivoDeadline=a.txt", r["comando"])
        with self.assertRaises(ValueError):
            lz.correr("p2_pequeno_y_c01", "pequeno", {"deadline_ms": 5000}, self.d / "lote2", propiedades_extra=["x"])

    def test_configuracion_simular_y_comando(self):
        with self.assertRaises(ValueError) as e:
            p2.validar_config_p2({"escenario": "pequeno", "max_reinicios": 2, "margen_mezcla_ms": -1,
                                  "espera_confirmacion_s": 0, "n_disparo": 0})
        texto = str(e.exception)
        for parte in ("de P2", "claves desconocidas: ['max_reinicios']", "margen_mezcla_ms", "espera_confirmacion_s",
                      "n_disparo"):
            self.assertIn(parte, texto)
        cfg = p2.validar_config_p2({"escenario": "grande"})
        self.assertEqual((cfg["n_efectivo"], cfg["deadline_inicial"], cfg["max_cambios"], cfg["temperatura"],
                          cfg["semilla"], cfg["espera_confirmacion_s"], cfg["margen_mezcla_ms"]),
                         (400, 5000, 1, 0, 42, 10, 1000))
        self.assertNotIn("max_reinicios", cfg)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(p2.main(["--escenario", "pequeno", "--nombre", "s", "--simular",
                                      "--salida", str(self.d / "x")]), 0)
        self.assertIn("corridas/p2_pequeno_s_c01_r01", out.getvalue())
        self.assertIn("maximo 1 cambio en vivo", out.getvalue())
        self.assertEqual(self.llamadas(), [])
        self.assertFalse((self.d / "x").exists())
        (self.d / "corridas" / "p2_pequeno_t_c01_r01").mkdir(parents=True)
        with self.assertRaises(ValueError) as e:
            p2.preparar(self.config())
        self.assertIn("usa otro nombre", str(e.exception))


class AnalisisCambio(unittest.TestCase):
    """analizar_cambio con filas en el formato real de Java (conversationId con milisegundos y Date.toString)."""

    def test_formato_real(self):
        d = Path(tempfile.mkdtemp(prefix="test_p2_"))
        self.addCleanup(shutil.rmtree, d, True)
        e = 1796764200000                                    # hora del cambio 5000 -> 8000

        def fila(pala, ini, declarado, real):
            fecha = time.strftime("%a %b %d %H:%M:%S CLST %Y", time.localtime((ini + real) / 1000.0))
            hora = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ini / 1000.0)) + ".%03d" % (ini % 1000)
            return ("%s,%s, Iniciando negociacion,sin sender,sin receptores,sin performative,%s CNP-%d, deadline: %s "
                    "(%d ms),-1\n" % (hora, pala, pala, ini, fecha, declarado))
        filas = [("PA01", e - 9000, 5000, 5000), ("PA02", e - 3000, 5000, 5000),    # la de PA02 sigue abierta
                 ("PA03", e + 2, 8000, 5000),                                         # mezclada (:412 viejo)
                 ("PA01", e + 4000, 8000, 8000)]
        (d / "m.csv").write_text("timestamp,agent,agentAction,sender,receivers,performative,conversationId,content,"
                                 "t_sim_ms\n" + "".join(fila(*f) for f in filas), encoding="utf-8")
        cab = ("timestamp,agent,inicioNegociacion,finNegociacion,conversationId,content, duracion, ganador, "
               "proposesRecibidas, refusesRecibidas, informRecibidos, cancelRecibidos, t_sim_ms\n")
        neg = [("PA01", e - 9000, 5000), ("PA02", e - 3000, 5000), ("PA03", e + 2, 8000), ("PA01", e + 4000, 8000)]
        (d / "n.csv").write_text(cab + "".join(
            "x,%s,%d,%d,%s CNP-%d,deadline cumplido. No hubieron propuestas,%d,null,0,0,0,0,-1\n" % (
                p, i, i + du, p, i, du) for p, i, du in neg), encoding="utf-8")
        an = p2.analizar_cambio(d / "m.csv", d / "n.csv", {"de": 5000, "a": 8000, "epoch_ms": e}, 1000)
        self.assertEqual(an["por_deadline_declarado"], {"5000": 2, "8000": 2})
        self.assertEqual(an["cerradas_al_cambio"], 1)
        self.assertEqual([x["conversacion"] for x in an["abiertas_al_cambio"]], ["PA02 CNP-%d" % (e - 3000)])
        self.assertEqual(an["abiertas_con_valor_viejo"], 1)
        self.assertTrue(an["abiertas_al_cambio"][0]["cerro_por_deadline"])
        self.assertEqual(an["mezcladas"], ["PA03 CNP-%d" % (e + 2)])
        self.assertEqual(an["primera_con_nuevo_por_pala"]["PA01"]["segundos_despues_del_cambio"], 4.0)
        self.assertEqual((an["antes_con_otro_valor"], an["despues_con_otro_valor"]), ([], []))
        # sin cambio: solo la cuenta por deadline
        self.assertEqual(set(p2.analizar_cambio(d / "m.csv", d / "n.csv", None, 1000)),
                         {"archivo_mensajes", "negociaciones_iniciadas", "por_deadline_declarado"})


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
