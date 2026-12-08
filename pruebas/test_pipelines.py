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
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import correr_lote  # noqa: E402
from llm import cliente_llm as cll  # noqa: E402
from llm import pipeline_p1 as p1  # noqa: E402
from llm import pipelines as pl  # noqa: E402
from pruebas.test_llm import ServidorOllamaFalso, armar_corrida, negociaciones_ejemplo  # noqa: E402

# Java falso: escribe configuracion.json y resumen_plan.json como los escribe Java, segun los -D.
# Por la etiqueta o el deadline: _falla / 2222 sale con codigo 3 sin resumen; _novalida / 4444 ->
# corrida_valida false; _solape / 3333 -> 2 solapes en PA02. Las toneladas son 20000 + deadline.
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
        "toneladas_descargadas_en_turno": 20000 + dl, "toneladas_planificadas_en_turno": 21000 + dl,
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
                           ruta_registro=cfg["_ruta_registro"], tope_negociacion_min=None)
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
        self.assertEqual(res["llm_plantilla_version"], cll.leer_version_plantilla(cll.PLANTILLA))
        self.assertIn("deadline", res["llm_prompt"])
        self.assertIn('"deadline_ms": 6500', res["llm_intentos"][0]["respuesta_cruda"])
        self.assertEqual((res["llm_recomendacion"], res["llm_deadline_aplicado_ms"], res["llm_uso_respaldo"]),
                         (6500, 6500, False))
        self.assertIsInstance(res["llm_latencia_ms"], float)
        self.assertIsNone(caso["llm"]["precalentamiento"]["precalentado"])    # LLM falso: no aplica
        self.assertEqual(caso["resumen"]["version_resumen"], 3)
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
                                  "precalentar": "si", "techo_ms": 2000, "otra": 1, "tiempo_maximo_por_corrida_min": 0})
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
