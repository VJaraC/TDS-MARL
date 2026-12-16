"""Pruebas del lote de la linea Gemini (llm/lotes/lote_gemini.py, G2): estado por caso y reanudacion.

No levantan JADE ni llaman a Gemini: las corridas las hace el java falso EN VIVO de test_pipelines (con
configuracion.json completo: git_commit, git_sucio, metodo_rescheduling) en una carpeta temporal que reemplaza
al repo, y el LLM es LLMFalso. Plan de juguete: una ronda, base -> P1 -> P2 -> P3 en el pequeno y en el
mediano (8 casos), con N = 5.

Cortes simulados:
  - corte duro (como un reinicio de Google o la VM detenida): el proceso del lote muere en medio de un caso;
  - falla de una corrida de Java (el lote se detiene);
  - corrida no valida (se anota, no se repite y el lote sigue);
  - seguro de tiempo (por corrida), Gemini sin respuesta y tope de gasto (el lote se detiene).

Uso (desde la raiz del repo):  python -m unittest pruebas.test_lote_gemini -v
"""
import contextlib
import csv
import importlib.util
import io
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
from llm import pipeline_p1 as p1  # noqa: E402
from pruebas import test_pipelines as tp  # noqa: E402

_spec = importlib.util.spec_from_file_location("lote_gemini", REPO / "llm" / "lotes" / "lote_gemini.py")
lg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lg)

COMMIT = "c0ffee0000000000000000000000000000000000"
# java vivo con la configuracion.json que revisa el lote, y que falla (codigo 3) si su etiqueta es JAVA_FALLA_ET
JAVA = tp.JAVA_VIVO.replace(
    '"usar_plan_inicial_fijo": False,',
    '"usar_plan_inicial_fijo": False, "git_commit": os.environ.get("JAVA_COMMIT"), "git_sucio": False, '
    '"metodo_rescheduling": "NINGUNO",').replace(
    'if ("_falla" in et or dl == 2222) and i == 3:',
    'if ("_falla" in et or dl == 2222 or et == os.environ.get("JAVA_FALLA_ET")) and i == 3:')
assert JAVA != tp.JAVA_VIVO

PASOS = [("r1-%s-%s" % (L, pid), pid, esc) for esc, L in (("pequeno", "P"), ("mediano", "M"))
         for pid in ("base", "P1", "P2", "P3")]


def plan_juguete(ruta, solo=None):
    pasos = []
    for paso, pid, esc in PASOS:
        if solo is not None and paso not in solo:
            continue
        if pid == "base":
            c = {"escenario": esc, "repeticiones": 1, "nombre": "ronda1", "deadline_ms": 5000}
        else:
            c = {"escenario": esc, "deadline_inicial": 5000, "repeticiones": 1, "nombre": "ronda1", "compilar": False}
            if pid in ("P2", "P3"):
                c.update(primera_mirada_respaldo=10, intervalo_lectura_s=0.02, espera_puertos_s=5)
            if pid == "P2":
                c.update(espera_confirmacion_s=5, margen_mezcla_ms=30)
        pasos.append({"paso": paso, "ronda": 1, "pipeline": pid, "config": c})
    Path(ruta).write_text(json.dumps({"costo_maximo_usd": 1.0, "pasos": pasos}), encoding="utf-8")



def open_texto(ruta):
    return io.StringIO(Path(ruta).read_text(encoding="utf-8"))

class Lote(tp.RepoVivo):

    def setUp(self):
        super().setUp()
        (self.d / "java_vivo.py").write_text(JAVA)
        (self.d / "corridas").mkdir(exist_ok=True)
        self.lote = self.d / "corridas" / "_lote_gemini"
        self.plan = self.d / "plan.json"
        plan_juguete(self.plan)
        self.valor = 8000              # lo que recomienda el LLM falso (8000: P2 cambia en vivo y P3 reinicia)
        self.fallas_llm = ()
        self.latencia_llm = 0.0
        self.error_api = None          # si se da: el LLM falso lanza ErrorAPILLM (como Gemini sin respuesta)
        self.errores_api = {}          # {paso: [codigo, ...]}: ErrorAPILLM por envio en ese paso (luego responde)
        viejo = lg.LOTE

        def fabrica(cfg):
            extra = {"plantilla": cfg["plantilla_ruta"]} if cfg.get("plantilla_ruta") else {}
            error = self.error_api
            ruta = str(cfg["_ruta_registro"]).replace("\\", "/")
            cola = next((v for paso, v in self.errores_api.items() if "/%s/" % paso in ruta), [])

            class Falso(cll.LLMFalso):
                def _llamar(yo, *a, **k):
                    if error is not None:
                        raise error
                    if cola:
                        raise cll.ErrorAPILLM(cola.pop(0), "simulado")
                    return super()._llamar(*a, **k)
            return Falso(valor=self.valor, fallas=self.fallas_llm, latencia_s=self.latencia_llm,
                                medir_costo=False, linea_base_s=0,
                                comando_gpu=None, modulo_psutil=None, ruta_registro=cfg["_ruta_registro"],
                                tope_negociacion_min=None, **extra)

        def git(*args):
            return {"rev-parse": COMMIT, "branch": "llm-gemini"}.get(args[0], "")

        resumen = {"version_resumen": "falso", "negociaciones": 30}
        parches = [mock.patch.object(lg, "REPO", self.d), mock.patch.object(lg, "git", git),
                   mock.patch.object(lg, "comprobar_previo", lambda: (COMMIT, [], "v4")),
                   mock.patch.object(lg, "verificar_gemini", lambda: None),
                   mock.patch.object(lg, "nombre_vm", lambda: "vm-prueba"),
                   mock.patch.object(cll, "ESPERAS_REINTENTO_API_S", (0.01, 0.02, 0.03)),
                   mock.patch.object(lg, "FABRICA_CLIENTE", fabrica),
                   mock.patch.object(lg, "LANZADOR_EXTRA", {"puertos": (self.puerto,), "compilar": False,
                                                            "intervalo_s": 0.02, "espera_puertos_s": 5}),
                   mock.patch.object(p1.rl, "resumir_corrida", lambda carpeta: dict(resumen)),
                   mock.patch.object(p1.rl, "tamano_resumen", lambda r: 1),
                   mock.patch.dict(os.environ, {"JAVA_COMMIT": COMMIT, "GOOGLE_CLOUD_PROJECT": "proyecto-falso", "JAVA_VIVO_FILAS": "30",
                                                "JAVA_VIVO_PAUSA": "0.01", "JAVA_VIVO_PUERTO": str(self.puerto)})]
        for p in parches:
            p.start()
            self.addCleanup(p.stop)
        lg.fijar_lote(self.lote)
        self.addCleanup(lg.fijar_lote, viejo)

    # ── ayudas ──
    def lote_main(self, *extra, corte_en=None):
        """Corre el lote. corte_en=k: el proceso 'muere' (SystemExit, como un reinicio de la VM) al empezar la
        corrida de Java numero k de esta ejecucion. Devuelve (codigo, salida)."""
        salida = io.StringIO()
        original = lg.LanzadorRevisado.correr
        n = {"k": 0}

        def correr(yo, nombre, *a, **k):
            n["k"] += 1
            if corte_en is not None and n["k"] == corte_en:
                raise SystemExit("corte simulado al empezar %s" % nombre)
            return original(yo, nombre, *a, **k)
        with mock.patch.object(lg.LanzadorRevisado, "correr", correr), contextlib.redirect_stdout(salida), \
                contextlib.redirect_stderr(salida):
            try:
                cod = lg.main([str(self.plan)] + list(extra))
            except SystemExit as e:
                cod = "CORTE: %s" % e
        return cod, salida.getvalue()

    def estado(self):
        return json.loads((self.lote / "estado_lote.json").read_text(encoding="utf-8"))

    def lanzamientos(self):
        """Etiqueta de cada lanzamiento de java, en orden (de llamadas.txt del java falso)."""
        return [next(x.split("=", 1)[1] for x in a if x.startswith("-Dtds.etiqueta=")) for a in self.llamadas()]

    def resultados(self):
        return {p: r["resultado"] for p, r in self.estado()["casos"].items()}

    # ── pruebas ──
    def test_completo_sin_corte(self):
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(self.resultados(), {p: "ok" for p, _, _ in PASOS})
        casos = self.estado()["casos"]
        # P1: 2 corridas (inicial y con el deadline recomendado); P3 reinicia: 2 (la inicial detenida y la final)
        self.assertEqual([casos[p]["n_corridas_java"] for p, _, _ in PASOS], [1, 2, 1, 2] * 2)
        for p, pid, _ in PASOS:
            if pid != "base":
                self.assertEqual((casos[p]["deadline_recomendado_ms"], casos[p]["deadline_aplicado_ms"],
                                  casos[p]["uso_respaldo"]),
                                 ("8000", "8000", "False") if pid == "P1" else      # P2 y P3: primera consulta | mirada
                                 ("|8000", "5000|8000", "False|False"), p)
        self.assertFalse((self.lote / "EN_CURSO.json").exists())
        filas = (self.lote / "estado_lote.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(filas), 1 + 8)
        # cada resultado dice en que VM corrio (estado y registro_casos)
        self.assertEqual({r["vm"] for r in casos.values()}, {"vm-prueba"})
        self.assertTrue(filas[0].startswith("paso,ronda,vm,"))
        reg = (self.lote / "registro_casos.csv").read_text(encoding="utf-8").splitlines()
        self.assertTrue(reg[0].startswith("paso,vm,") and all(",vm-prueba," in f for f in reg[1:]))
        # la maquina queda documentada al inicio: VM, HEAD, Java, lscpu
        maq = list(self.lote.glob("maquina_*_vm-prueba.txt"))
        self.assertEqual(len(maq), 1)
        texto = maq[0].read_text(encoding="utf-8")
        for k in ("== vm (hostname)\nvm-prueba", "== HEAD\n" + COMMIT, "== java -version", "== lscpu", "== python"):
            self.assertIn(k, texto)
        # todas las corridas con -Dtds.archivoDeadline (regla de E44) y seguro de 120 min en P1-P3
        self.assertTrue(all(any(x.startswith("-Dtds.archivoDeadline=") for x in a) for a in self.llamadas()))
        # seguro por corrida: 120 min en la base, 360 en P1-P3 (en la configuracion guardada y en el lanzador)
        for paso, archivo in (("r1-P-P1", "p1_config.json"), ("r1-P-P2", "p2_config.json"),
                              ("r1-P-P3", "p3_config.json")):
            cfg = json.loads(next((self.lote / paso).glob("*/" + archivo)).read_text(encoding="utf-8"))
            self.assertEqual(cfg["config"]["tiempo_maximo_por_corrida_min"], 360, paso)
        self.assertEqual([lg.lanzador_para(pid, COMMIT).tiempo_maximo_min for pid in ("base", "P1", "P2", "P3")],
                         [120, 360, 360, 360])

    def test_corte_duro_retoma_desde_el_caso_a_medias(self):
        # corridas de Java en orden: 1 base-P, 2 P1-P inicial, 3 P1-P con LLM -> se corta al empezar la 3
        cod, sal = self.lote_main(corte_en=3)
        self.assertTrue(str(cod).startswith("CORTE"), sal[-2000:])
        self.assertEqual(self.resultados(), {"r1-P-base": "ok"})
        self.assertEqual(json.loads((self.lote / "EN_CURSO.json").read_text(encoding="utf-8"))["paso"], "r1-P-P1")
        self.assertEqual(self.lanzamientos(), ["gbase_pequeno_ronda1_c01_r01", "p1_pequeno_ronda1_c01_ini_r01"])
        # sin --retomar no arranca
        cod, sal = self.lote_main()
        self.assertEqual(cod, 4)
        self.assertIn("--retomar", sal)
        # en seco: que se salta, que se descarta y desde donde sigue
        cod, sal = self.lote_main("--retomar", "--simular")
        self.assertEqual(cod, 0, sal)
        self.assertRegex(sal, r"r1-P-base .*HECHO \(ok\): se salta")
        self.assertRegex(sal, r"r1-P-P1 .*se DESCARTAN sus restos \(r1-P-P1, p1_pequeno_ronda1_c01_ini_r01\)")
        self.assertIn("sigue desde r1-P-P1", sal)
        self.assertIn("Caso a medias (EN_CURSO.json): r1-P-P1", sal)
        self.assertEqual(len(self.lanzamientos()), 2)           # la simulacion no corre nada
        # retomar
        cod, sal = self.lote_main("--retomar")
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(self.resultados(), {p: "ok" for p, _, _ in PASOS})
        lanz = self.lanzamientos()
        self.assertEqual(lanz.count("gbase_pequeno_ronda1_c01_r01"), 1)          # el caso terminado no se repite
        self.assertEqual(lanz.count("p1_pequeno_ronda1_c01_ini_r01"), 2)         # el caso a medias se repite completo
        self.assertEqual(lanz[2:4], ["p1_pequeno_ronda1_c01_ini_r01", "p1_pequeno_ronda1_c01_llm_r01"])
        hist = [(h["paso"], h["resultado"]) for h in self.estado()["historial"]]
        self.assertEqual(hist[:3], [("r1-P-base", "ok"), ("r1-P-P1", "descartado"), ("r1-P-P1", "ok")])
        desc = list((self.lote / "_descartados").iterdir())
        self.assertEqual(len(desc), 1)
        self.assertTrue((desc[0] / "corridas" / "p1_pequeno_ronda1_c01_ini_r01" / "resumen_plan.json").is_file())
        self.assertTrue((desc[0] / "lote").is_dir())
        self.assertIn("CASO r1-P-P1: DESCARTADO (quedo a medias (EN_CURSO.json", sal)

    def test_corte_duro_en_p3_y_luego_en_el_mediano(self):
        # 1 base, 2-3 P1, 4 P2, 5 P3 inicial (se detiene y reinicia), 6 P3 reinicio -> corte al empezar la 6
        cod, _ = self.lote_main(corte_en=6)
        self.assertTrue(str(cod).startswith("CORTE"))
        self.assertEqual(self.resultados(), {"r1-P-base": "ok", "r1-P-P1": "ok", "r1-P-P2": "ok"})
        # segundo corte, ya en el mediano: 1-2 P3 pequeno (repetido completo), 3 base mediano, 4 P1 mediano
        # inicial, 5 P1 mediano con LLM -> se corta al empezar la 5
        cod, _ = self.lote_main("--retomar", corte_en=5)
        self.assertTrue(str(cod).startswith("CORTE"))
        self.assertEqual(self.resultados()["r1-P-P3"], "ok")
        self.assertEqual(self.resultados()["r1-M-base"], "ok")
        cod, sal = self.lote_main("--retomar")
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(self.resultados(), {p: "ok" for p, _, _ in PASOS})
        lanz = self.lanzamientos()
        self.assertEqual(lanz.count("p3_pequeno_ronda1_c01_ini_r01"), 2)
        self.assertEqual(lanz.count("p3_pequeno_ronda1_c01_rei_r01"), 1)
        self.assertEqual(lanz.count("gbase_mediano_ronda1_c01_r01"), 1)
        self.assertEqual(lanz.count("p1_mediano_ronda1_c01_ini_r01"), 2)
        self.assertEqual(sum(1 for e in lanz if e.startswith(("gbase_pequeno", "p1_pequeno", "p2_pequeno"))), 4)
        hist = [(h["paso"], h["resultado"]) for h in self.estado()["historial"]]
        self.assertEqual([h for h in hist if h[1] == "descartado"], [("r1-P-P3", "descartado"), ("r1-M-P1", "descartado")])

    def test_falla_de_java_detiene_y_al_retomar_se_repite(self):
        with mock.patch.dict(os.environ, {"JAVA_FALLA_ET": "p2_pequeno_ronda1_c01_r01"}):
            cod, sal = self.lote_main()
        self.assertIn(cod, (2, 6), sal[-2000:])
        self.assertEqual(self.resultados(), {"r1-P-base": "ok", "r1-P-P1": "ok", "r1-P-P2": "falla"})
        self.assertIn("LOTE DETENIDO en r1-P-P2 (falla)", sal)
        cod, sal = self.lote_main("--retomar")
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(self.resultados(), {p: "ok" for p, _, _ in PASOS})
        lanz = self.lanzamientos()
        self.assertEqual(lanz.count("p2_pequeno_ronda1_c01_r01"), 2)
        self.assertEqual(lanz.count("p1_pequeno_ronda1_c01_llm_r01"), 1)
        hist = [(h["paso"], h["resultado"]) for h in self.estado()["historial"]]
        self.assertIn(("r1-P-P2", "descartado"), hist)

    def test_no_valida_se_anota_y_el_lote_sigue(self):
        self.valor = 4444              # el java falso deja corrida_valida = false con 4444 ms (todas las del LLM)
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])                       # el lote NO se detiene
        r = self.resultados()
        self.assertEqual(r, {p: ("ok" if pid == "base" else "no_valido") for p, pid, _ in PASOS})
        casos = self.estado()["casos"]
        self.assertIn("NO VALIDA", casos["r1-P-P1"]["motivo"])
        self.assertIs(casos["r1-P-P1"]["valido"], False)
        self.assertIn("CASO r1-P-P1: tiene corridas NO VALIDAS; queda anotado (no se repite) y el lote sigue.", sal)
        self.assertIn("LOTE COMPLETO", sal)
        n = len(self.lanzamientos())
        self.assertEqual(n, 12)                                     # 2 base + 2 x (2 P1 + 1 P2 + 2 P3)
        # al retomar no se repite nada: no quedan pendientes
        cod, sal = self.lote_main("--retomar", "--simular")
        self.assertIn("no queda ninguno", sal)
        cod, sal = self.lote_main("--retomar")
        self.assertEqual(cod, 0)
        self.assertEqual(len(self.lanzamientos()), n)

    def test_seguro_de_tiempo_es_por_corrida(self):
        # cada corrida ~1-2 s, el seguro de P1-P3 en 3 s y el LLM tarda 2 s: el caso de P1 (2 corridas + LLM)
        # dura mas que el seguro, pero ninguna corrida por si sola -> el caso termina ok
        self.latencia_llm = 2.0
        # solo base y P1: con 2 s de LLM, la corrida falsa de P2 termina antes de que se escriba el cambio
        plan_juguete(self.plan, solo=("r1-P-base", "r1-P-P1"))
        with mock.patch.object(lg, "TIEMPO_MAXIMO_LLM_MIN", 0.05), \
                mock.patch.dict(os.environ, {"JAVA_VIVO_FILAS": "40", "JAVA_VIVO_PAUSA": "0.02"}):
            cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        caso = self.estado()["casos"]["r1-P-P1"]
        self.assertEqual((caso["resultado"], caso["n_corridas_java"]), ("ok", 2))
        c = json.loads(next((self.lote / "r1-P-P1").glob("*/caso_c01/caso.json")).read_text(encoding="utf-8"))
        total = c["tiempos"]["caso_s"]
        corridas = [c["inicial"]["duracion_s"], c["con_llm"]["duracion_s"]]
        self.assertGreater(total, 3.0)                              # el caso pasa del seguro ...
        self.assertTrue(all(d < 3.0 for d in corridas), corridas)  # ... y cada corrida queda por debajo

    def test_seguro_de_tiempo_corta_la_corrida_y_detiene(self):
        with mock.patch.object(lg, "TIEMPO_MAXIMO_LLM_MIN", 0.005), \
                mock.patch.dict(os.environ, {"JAVA_VIVO_FILAS": "80", "JAVA_VIVO_PAUSA": "0.02"}):
            cod, sal = self.lote_main()
        self.assertEqual(cod, 2, sal[-3000:])
        self.assertEqual(self.resultados(), {"r1-P-base": "ok", "r1-P-P1": "falla"})
        self.assertIn("colgada", self.estado()["casos"]["r1-P-P1"]["motivo"])
        self.assertIn("LOTE DETENIDO en r1-P-P1 (falla)", sal)

    def test_gemini_sin_respuesta_detiene_y_al_retomar_se_repite(self):
        self.error_api = cll.ErrorAPILLM("UNAVAILABLE", "503 (simulado)")
        cod, sal = self.lote_main()
        self.assertEqual(cod, 6, sal[-3000:])
        self.assertEqual(self.resultados(), {"r1-P-base": "ok", "r1-P-P1": "falla"})
        self.assertIn("API del LLM: UNAVAILABLE", self.estado()["casos"]["r1-P-P1"]["motivo"])
        self.error_api = None
        cod, sal = self.lote_main("--retomar")
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(self.resultados(), {p: "ok" for p, _, _ in PASOS})
        self.assertEqual(self.lanzamientos().count("p1_pequeno_ronda1_c01_ini_r01"), 2)

    def test_reintentos_api_en_p2_se_registran_y_el_lote_sigue(self):
        self.errores_api = {"r1-P-P2": ["http_503", "http_429"]}
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(self.resultados(), {p: "ok" for p, _, _ in PASOS})
        filas = {f["paso"]: f for f in csv.DictReader(open_texto(self.lote / "registro_casos.csv"))}
        self.assertEqual((filas["r1-P-P2"]["llm_reintentos_api"], filas["r1-P-P2"]["llm_reintentos_api_espera_s"]),
                         ("2", "0.03"))
        self.assertEqual(filas["r1-P-P1"]["llm_reintentos_api"], "0")
        self.assertGreaterEqual(float(filas["r1-P-P2"]["llm_latencia_ms"]), 30)   # incluye las esperas
        reint = list(csv.DictReader(open_texto(self.lote / "reintentos_api.csv")))
        self.assertEqual([(r["paso"], r["vm"], r["pipeline"], r["reintento"], r["codigo"], r["espera_s"])
                          for r in reint],
                         [("r1-P-P2", "vm-prueba", "P2", "1", "http_503", "0.01"),
                          ("r1-P-P2", "vm-prueba", "P2", "2", "http_429", "0.02")])
        self.assertIn("REINTENTO API en r1-P-P2 P2", sal)
        self.assertIn("error pasajero http_503; reintento 1 de 3", sal)

    def test_gemini_sin_respuesta_tras_3_reintentos_detiene(self):
        self.errores_api = {"r1-P-P2": ["http_503"] * 4}
        cod, sal = self.lote_main()
        self.assertEqual(cod, 6, sal[-3000:])
        self.assertEqual(self.resultados(), {"r1-P-base": "ok", "r1-P-P1": "ok", "r1-P-P2": "falla"})
        self.assertIn("tras 3 reintentos", self.estado()["casos"]["r1-P-P2"]["motivo"])
        reint = list(csv.DictReader(open_texto(self.lote / "reintentos_api.csv")))
        self.assertEqual([(r["paso"], r["reintento"], r["llm_detenido"]) for r in reint],
                         [("r1-P-P2", str(k), "True") for k in (1, 2, 3)])

    def test_error_no_pasajero_detiene_sin_reintentar(self):
        self.errores_api = {"r1-P-P2": ["http_403", None]}
        cod, sal = self.lote_main()
        self.assertEqual(cod, 6, sal[-3000:])
        self.assertEqual(self.resultados(), {"r1-P-base": "ok", "r1-P-P1": "ok", "r1-P-P2": "falla"})
        self.assertIn("http_403", self.estado()["casos"]["r1-P-P2"]["motivo"])
        self.assertNotIn("error pasajero", sal)
        self.assertEqual(len((self.lote / "reintentos_api.csv").read_text(encoding="utf-8").splitlines()), 1)

    def test_listar_corridas_del_plan(self):
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        (self.d / "corridas" / "gbase_pequeno_piloto_c01_r01").mkdir()       # ajena al plan: no se lista
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            self.assertEqual(lg.main([str(self.plan), "--listar-corridas"]), 0)
        lineas = salida.getvalue().split()
        esperadas = sorted(d.name for d in (self.d / "corridas").iterdir()
                           if d.is_dir() and not d.name.startswith("_") and "piloto" not in d.name)
        self.assertEqual(len(lineas), 10)        # 12 lanzamientos; las 2 iniciales de P3 detenidas no dejan carpeta
        self.assertEqual(sorted(x.split("/", 1)[1] for x in lineas), esperadas)
        self.assertTrue(all(x.startswith("corridas/") for x in lineas))

    def test_tope_de_gasto_detiene(self):
        with mock.patch.object(lg, "costo_acumulado", lambda: 5.0):
            cod, sal = self.lote_main()
        self.assertIn(cod, (2, 6), sal[-3000:])
        self.assertEqual(self.resultados(), {"r1-P-base": "falla"})
        self.assertIn("tope", self.estado()["casos"]["r1-P-base"]["motivo"])
        self.assertEqual(self.lanzamientos(), [])

    def test_respaldo_no_es_falla_y_se_registra(self):
        self.fallas_llm = (cll.JSON_INVALIDO,) * 3       # los 3 intentos invalidos -> respaldo (5000)
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        casos = self.estado()["casos"]
        self.assertEqual((casos["r1-P-P1"]["deadline_aplicado_ms"], casos["r1-P-P1"]["uso_respaldo"]),
                         ("5000", "True"))
        self.assertEqual(casos["r1-P-P3"]["n_corridas_java"], 1)      # 5000 = vigente: P3 no reinicia
        self.assertIn("RESPALDO en r1-P-P1", sal)
        self.assertGreaterEqual(len((self.lote / "respaldos.csv").read_text(encoding="utf-8").splitlines()), 1 + 6)

    def planes_con(self, **deadlines):
        """Plan del pequeno con otros deadlines: base = deadline_ms; llm = deadline_inicial de P1-P3."""
        plan_juguete(self.plan, solo=[p for p, _, esc in PASOS if esc == "pequeno"])
        d = json.loads(self.plan.read_text(encoding="utf-8"))
        for p in d["pasos"]:
            k, v = ("deadline_ms", "base") if p["pipeline"] == "base" else ("deadline_inicial", "llm")
            p["config"][k] = deadlines.get(v, 5000)
        self.plan.write_text(json.dumps(d), encoding="utf-8")

    def test_x8a_5_ms_inicial_y_respuesta_50(self):
        self.planes_con(base=5, llm=5)
        self.valor = 50
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        self.assertEqual(set(self.resultados().values()), {"ok"})
        for p in ("P1", "P2", "P3"):
            c = self.estado()["casos"]["r1-P-" + p]
            # P2 y P3: "5|50" y "|LLM", porque la primera consulta no decide el deadline
            self.assertEqual((c["deadline_aplicado_ms"].split("|")[-1], c["origen_deadline"].split("|")[-1]), ("50", "LLM"))

    def test_x8a_respaldo_a_5000_queda_como_respaldo_no_llm(self):
        self.planes_con(llm=5)
        self.valor = 20000
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])
        casos = self.estado()["casos"]
        for p, cat in (("P1", "respaldo_no_llm"), ("P2", "cambio_respaldo"), ("P3", "reinicio_respaldo")):
            c = casos["r1-P-" + p]
            ult = lambda k: c[k].split("|")[-1]   # noqa: E731  (P2 y P3 hacen varias consultas)
            self.assertEqual((c["categoria"], c["deadline_recomendado_ms"].strip("|"), ult("deadline_aplicado_ms"),
                              ult("uso_respaldo"), ult("origen_deadline")),
                             (cat, "", "5000", "True", "respaldo, no LLM"))
        self.assertGreaterEqual((self.lote / "respaldos.csv").read_text(encoding="utf-8").count("respaldo, no LLM"), 3)

    def test_x8a_plan_vacio_es_no_valido(self):
        self.planes_con(base=1111)
        cod, sal = self.lote_main()
        self.assertEqual(cod, 0, sal[-3000:])                     # se anota y el lote sigue
        c = self.estado()["casos"]["r1-P-base"]
        self.assertEqual((c["resultado"], c["valido"]), ("no_valido", False))
        self.assertIn("NO VALIDA: plan vacio", c["motivo"])
        self.assertEqual(self.resultados()["r1-P-P1"], "ok")

    def test_planes_reales_vm_a_y_vm_b(self):
        lotes = REPO / "llm" / "lotes"
        a = lg.leer_plan(lotes / "plan_lote_gemini_vmA.json")
        vm_a = lg.PLAN_VM["vm"]
        ronda_a = dict(lg.RONDA)
        b = lg.leer_plan(lotes / "plan_lote_gemini_vmB.json")
        vm_b = lg.PLAN_VM["vm"]
        self.assertEqual((a[2], b[2]), ([], []))
        self.assertEqual((vm_a, vm_b), ("tds-marl-vm", "tds-marl-vm-b"))
        self.assertEqual((len(a[0]), len(b[0]), a[1], b[1]), (24, 16, 0.5, 0.5))
        self.assertEqual(sorted(set(ronda_a.values())), [1, 2, 3])
        self.assertEqual(sorted(set(lg.RONDA.values())), [4, 5])
        # juntos son el lote completo: 5 rondas x (base, P1, P2, P3 en el pequeno y luego en el mediano), en orden
        pasos = a[0] + b[0]
        esperado = ["r%d-%s-%s" % (r, L, pid) for r in range(1, 6) for L in "PM" for pid in ("base", "P1", "P2", "P3")]
        self.assertEqual([p for p, _, _ in pasos], esperado)
        for paso, pid, c in pasos:
            self.assertEqual((c["escenario"], c["repeticiones"], c["nombre"]),
                             ({"P": "pequeno", "M": "mediano"}[paso.split("-")[1]], 1, "ronda" + paso[1]))
            if pid != "base":
                self.assertEqual((c["proveedor"], c["modelo"], c["ubicacion"], c["thinking_level"], c["deadline_inicial"]),
                                 ("gemini", "gemini-3.5-flash-lite", "global", "minimal", 5000))
            else:
                self.assertEqual(c["deadline_ms"], 5000)

    def test_plan_de_otra_vm_no_arranca(self):
        datos = json.loads(self.plan.read_text(encoding="utf-8"))
        datos["vm"] = "tds-marl-vm-b"
        self.plan.write_text(json.dumps(datos), encoding="utf-8")
        cod, sal = self.lote_main("--simular")
        self.assertEqual(cod, 4)
        self.assertIn("el plan es para la VM tds-marl-vm-b y esta maquina es vm-prueba", sal)
        cod, sal = self.lote_main()
        self.assertEqual(cod, 4)
        self.assertEqual(self.lanzamientos(), [])
        datos["vm"] = "vm-prueba"
        self.plan.write_text(json.dumps(datos), encoding="utf-8")
        cod, sal = self.lote_main("--simular")
        self.assertEqual(cod, 0, sal)
        self.assertIn("VM vm-prueba (plan: vm-prueba)", sal)

if __name__ == "__main__":
    unittest.main()
