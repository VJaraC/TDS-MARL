"""Pruebas de la Fase 2 (el LLM decide cuando volver a mirar; llm/BITACORA_GEMINI.md, F2). Sin red, sin modelo y sin JADE
real: LLMFalso y el java falso en vivo de test_pipelines.

    python -m unittest pruebas.test_fase2
"""
import csv
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from llm import cliente_llm as cll  # noqa: E402
from llm import miradas as mi  # noqa: E402
from llm import pipeline_p2 as p2  # noqa: E402
from llm import pipeline_p3 as p3  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402
from pruebas import test_pipelines as tp  # noqa: E402

JAVA = tp.JAVA_VIVO          # ya reintenta la lectura del archivo del deadline, como DeadlineEnVivo.java


VARS = {"consultas_json": '{"maximo":10,"actual":2,"restantes":8}', "regla_cambio": ""}


def respuesta(deadline, volver, just="porque si"):
    return json.dumps({"deadline_ms": deadline, "volver_a_mirar_en": volver, "justificacion": just})


class Validacion(unittest.TestCase):
    """validar_mirada: si un valor no sirve, se rechaza la respuesta completa."""

    def codigo(self, texto, mirada=cll.SIGUIENTE):
        return cll.validar_mirada(texto, mirada)[3]

    def test_siguiente(self):
        self.assertEqual(cll.validar_mirada(respuesta(8000, 25), cll.SIGUIENTE), (8000, 25, "porque si", None, None))
        self.assertEqual(cll.validar_mirada(respuesta(8000, None), cll.SIGUIENTE)[:2], (8000, None))
        self.assertIsNone(self.codigo(respuesta(1, 10)))
        self.assertIsNone(self.codigo(respuesta(15000, 10)))
        for texto, codigo in ((respuesta(0, 25), cll.BAJO_MINIMO), (respuesta(15001, 25), cll.SOBRE_TECHO),
                              (respuesta(8000, 9), cll.MIRADA_BAJO_MINIMO), (respuesta(8000, 0), cll.MIRADA_BAJO_MINIMO),
                              (respuesta(8000, -5), cll.MIRADA_BAJO_MINIMO), (respuesta(8000, 10.0), cll.MIRADA_INVALIDA),
                              (respuesta(8000, "20"), cll.MIRADA_INVALIDA), (respuesta(8000, True), cll.MIRADA_INVALIDA),
                              ('{"deadline_ms": 8000, "justificacion": "x"}', cll.MIRADA_INVALIDA),
                              ("[8000, 10]", self.codigo("[8000, 10]")), ("no json", cll.JSON_INVALIDO)):
            self.assertIsNotNone(codigo, texto)
            self.assertEqual(self.codigo(texto), codigo, texto)

    def test_primera(self):
        self.assertEqual(cll.validar_mirada('{"volver_a_mirar_en": 60, "justificacion": "x"}', cll.PRIMERA),
                         (None, 60, "x", None, None))
        for v, codigo in (("null", cll.MIRADA_INVALIDA), ("9", cll.MIRADA_BAJO_MINIMO), ("12.5", cll.MIRADA_INVALIDA)):
            self.assertEqual(self.codigo('{"volver_a_mirar_en": %s, "justificacion": "x"}' % v, cll.PRIMERA), codigo, v)
        self.assertEqual(self.codigo('{"justificacion": "x"}', cll.PRIMERA), cll.MIRADA_INVALIDA)
        self.assertEqual(self.codigo("3", cll.PRIMERA), cll.MIRADA_INVALIDA)


class Cliente(unittest.TestCase):

    def cliente(self, **kw):
        kw.setdefault("valor", 5000)
        return cll.LLMFalso(medir_costo=False, linea_base_s=0, comando_gpu=None, modulo_psutil=None,
                            tope_negociacion_min=None, **kw)

    def test_sin_mirada_es_la_fase_1(self):
        """P1 no cambia: plantilla v4, esquema de siempre y ningun campo nuevo en el registro."""
        c = self.cliente(valor=8000)
        r = c.recomendar({"a": 1}, 5000)
        self.assertEqual((r["llm_recomendacion"], r["llm_deadline_aplicado_ms"], r["llm_uso_respaldo"]),
                         (8000, 8000, False))
        self.assertFalse([k for k in r if "mirar" in k or "mirada" in k])
        self.assertNotIn("minimo_mirada", r["llm_limites"])
        self.assertNotIn("volver_a_mirar_en", r["llm_prompt"] + json.dumps(r["llm_intentos"]))
        self.assertIs(cll.ESQUEMAS[None], cll.ESQUEMA_RESPUESTA)
        self.assertEqual(set(cll.ESQUEMA_RESPUESTA["properties"]), {"deadline_ms", "justificacion"})

    def test_reintenta_y_respalda(self):
        c = self.cliente(valor=8000, volver=30, fallas=(cll.MIRADA_BAJO_MINIMO, cll.MIRADA_INVALIDA),
                         plantilla=cll.PLANTILLA_FASE2)
        r = c.recomendar({"a": 1}, 5000, mirada=cll.SIGUIENTE, respaldo_mirada=40, variables=VARS)
        self.assertEqual([x["error"] for x in r["llm_intentos"]], [cll.MIRADA_BAJO_MINIMO, cll.MIRADA_INVALIDA, None])
        self.assertEqual((r["llm_deadline_aplicado_ms"], r["llm_volver_a_mirar_en"], r["llm_volver_a_mirar_aplicado"],
                          r["llm_uso_respaldo"]), (8000, 30, 30, False))
        # tres fallas de la mirada: se rechaza tambien el deadline, que era valido
        c = self.cliente(valor=8000, fallas=(cll.MIRADA_BAJO_MINIMO,) * 3, plantilla=cll.PLANTILLA_FASE2)
        r = c.recomendar({"a": 1}, 5000, mirada=cll.SIGUIENTE, respaldo_mirada=40, variables=VARS)
        self.assertEqual((r["llm_recomendacion"], r["llm_deadline_aplicado_ms"], r["llm_volver_a_mirar_en"],
                          r["llm_volver_a_mirar_aplicado"], r["llm_uso_respaldo"]), (None, 5000, None, 40, True))

    def test_null_no_es_respaldo(self):
        r = self.cliente(valor=5000, plantilla=cll.PLANTILLA_FASE2).recomendar(
            {}, 5000, mirada=cll.SIGUIENTE, respaldo_mirada=40, variables=VARS)
        self.assertEqual((r["llm_uso_respaldo"], r["llm_volver_a_mirar_aplicado"]), (False, None))

    def test_primera(self):
        r = self.cliente(volver=70).recomendar({"deadline_ms": 5000}, 5000, mirada=cll.PRIMERA, respaldo_mirada=40,
                                                                  variables=VARS)
        self.assertEqual((r["llm_mirada"], r["llm_recomendacion"], r["llm_deadline_aplicado_ms"],
                          r["llm_volver_a_mirar_aplicado"], r["llm_uso_respaldo"]), ("primera", None, 5000, 70, False))
        r = self.cliente(fallas=(cll.MIRADA_INVALIDA,) * 3).recomendar({}, 5000, mirada=cll.PRIMERA, respaldo_mirada=40,
                                                                  variables=VARS)
        self.assertEqual((r["llm_volver_a_mirar_aplicado"], r["llm_uso_respaldo"]), (40, True))
        for malo in (None, 9, True, 10.0):
            with self.assertRaises(ValueError):
                self.cliente().recomendar({}, 5000, mirada=cll.PRIMERA, respaldo_mirada=malo)

    def test_esquema_enviado(self):
        """Ollama recibe el esquema de la mirada en curso."""
        c = cll.ClienteOllama("m", medir_costo=False, linea_base_s=0, comando_gpu=None, modulo_psutil=None)
        for m in (None, cll.PRIMERA, cll.SIGUIENTE):
            c.mirada = m
            self.assertIs(c.cuerpo("hola")["format"], cll.ESQUEMAS[m])


class Plantillas(unittest.TestCase):

    def test_solo_agrega_la_instruccion(self):
        """La plantilla de P2 y P3, sin lo de cuando volver a mirar, es IDENTICA a la de P1, caracter por caracter."""
        texto = cll.leer_plantilla(cll.PLANTILLA_FASE2)
        i, j = texto.index("Cuando volver a mirar: "), texto.index("Responde solo con un objeto JSON")
        agregado = texto[i:j]
        self.assertIn("volver_a_mirar_en", agregado)
        self.assertEqual(agregado.rstrip().splitlines()[-1], "$consultas_json")
        clave = ' "volver_a_mirar_en": <entero o null>,'
        self.assertEqual(texto.count(clave), 1)
        self.assertEqual((texto[:i] + texto[j:]).replace(clave, ""), cll.leer_plantilla(cll.PLANTILLA_P1))

    def test_sin_pista_en_ninguna(self):
        """Ninguna consulta de P2 o P3 (ni la primera) dice como responden los camiones; las tres describen igual el deadline."""
        bloque = lambda t: t[t.index("Objetivo: "):t.index("- El valor vigente es")]   # noqa: E731
        p1 = bloque(cll.leer_plantilla(cll.PLANTILLA_P1))
        for p, version in ((cll.PLANTILLA_FASE2, "final_sin_pista_miradas"),
                           (cll.PLANTILLA_FASE2_CSV, "final_sin_pista_miradas_csv"),
                           (cll.PLANTILLA_PRIMERA, "final_sin_pista_primera")):
            texto = cll.leer_plantilla(p)
            self.assertEqual(cll.leer_version_plantilla(p), version)
            self.assertIn("volver_a_mirar_en", texto)
            self.assertEqual(bloque(texto), p1)
            for pista in ("2000 ms", "una vez por segundo", "2001"):
                self.assertNotIn(pista, texto)
        self.assertNotIn("volver_a_mirar_en", cll.leer_plantilla(cll.PLANTILLA_P1))


class Resumen(unittest.TestCase):

    def test_historial_solo_si_hubo_cambios(self):
        negs = tp.negociaciones_ejemplo()
        base = rl.resumir(negs, 5000, motivo_fin="en_curso")
        self.assertEqual(json.dumps(rl.resumir(negs, 5000, motivo_fin="en_curso", cambios=[])), json.dumps(base))
        self.assertNotIn("historial_deadline", base)
        c = [{"de": 5000, "a": 8000, "epoch_ms": negs[0].inicio_ms - 1, "negociaciones_cerradas": 10}]
        r = rl.resumir(negs, 8000, motivo_fin="en_curso", cambios=c)
        self.assertEqual(r["historial_deadline"], [{"de_ms": 5000, "a_ms": 8000, "negociaciones_cerradas": 10}])
        self.assertEqual([k for k in r if k != "historial_deadline"], list(base))     # campo aparte; lo demas igual

    def test_deadline_de_cada_negociacion(self):
        n = mock.Mock(inicio_ms=1500)
        cambios = [{"de": 5000, "a": 8000, "epoch_ms": 1000}, {"de": 8000, "a": 3000, "epoch_ms": 2000}]
        for inicio, esperado in ((500, 5000), (1500, 8000), (2500, 3000)):
            n.inicio_ms = inicio
            self.assertEqual(rl.deadline_al_iniciar(n, 3000, cambios), esperado)
        self.assertEqual(rl.deadline_al_iniciar(n, 3000), 3000)


class Vivo(tp.RepoVivo):
    """Base: P2 o P3 con el java falso en vivo."""

    def setUp(self):
        super().setUp()
        (self.d / "java_vivo.py").write_text(JAVA)
        self.mensajes = []
        self.resumenes = []
        self.prompts = []

    def config(self, **kw):
        c = {"escenario": "pequeno", "nombre": "t", "compilar": False, "intervalo_lectura_s": 0.02,
             "espera_puertos_s": 5, "salida": str(self.d / "corridas" / self.SALIDA)}
        c.update(kw)
        return c

    def correr(self, deadlines=(), volver=(), primera=10, fallas=None, filas=200, env=None, pausa="0.02", **cfg):
        """deadlines y volver: lo que responde el LLM en cada mirada (agotada la lista: el vigente y null)."""
        prueba = self
        it = {"n": 0}

        class Guion(cll.LLMFalso):
            def recomendar(yo, resumen, actual, *a, **k):
                if k.get("mirada") == cll.SIGUIENTE:
                    it["n"] += 1
                    prueba.resumenes.append(json.loads(json.dumps(resumen)))
                yo.fallas = (fallas or {}).get(it["n"], ())           # 0 = la primera consulta
                res = super().recomendar(resumen, actual, *a, **k)
                prueba.prompts.append(res["llm_prompt"])
                return res

        def pedir(resumen, actual):
            i = it["n"] - 1
            return primera if i < 0 else (volver[i] if i < len(volver) else None)

        def fabrica(c):
            return Guion(funcion=lambda r, actual: deadlines[it["n"] - 1] if it["n"] <= len(deadlines) else actual,
                         volver=pedir, medir_costo=False, linea_base_s=0, comando_gpu=None, modulo_psutil=None,
                         ruta_registro=c["_ruta_registro"], tope_negociacion_min=None, plantilla=c["plantilla_ruta"],
                         plantilla_primera=c["plantilla_primera_ruta"])
        e = {"JAVA_VIVO_FILAS": str(filas), "JAVA_VIVO_PAUSA": pausa, "JAVA_VIVO_PUERTO": str(self.puerto)}
        e.update(env or {})
        with self.callado(), mock.patch.dict(os.environ, e):
            r = self.EJECUTAR(self.config(**cfg), lanzador=self.lanzador(), fabrica_cliente=fabrica,
                              avisar=self.mensajes.append)
        self.carpeta = Path(r["carpeta"])
        return r["casos"][0]

    def csv(self, nombre):
        with open(self.carpeta / nombre, encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def vistas(self, caso):
        return [d["n_vistas"] for d in caso["disparos"]]


class P2Miradas(Vivo):
    SALIDA = "_p2"
    EJECUTAR = staticmethod(p2.ejecutar_p2)

    def config(self, **kw):
        return super().config(**dict({"espera_confirmacion_s": 5, "margen_mezcla_ms": 30}, **kw))

    def test_varios_cambios_ida_y_vuelta(self):
        """5000 -> 8000 -> 5000 -> 8000 en una sola corrida: cada cambio se confirma con SU linea de Java."""
        caso = self.correr(deadlines=(8000, 5000, 5000, 8000), volver=(20, 25, 15, 10), primera=12)
        self.assertEqual(caso["categoria"], "cambio", caso.get("motivo"))
        self.assertEqual(len(self.llamadas()), 1)                                     # sin reiniciar
        self.assertEqual(self.vistas(caso), [12, 32, 57, 72, 82])                     # se cuenta desde lo que vio
        self.assertEqual([d["accion"] for d in caso["disparos"]],
                         ["cambio", "cambio", "sin_cambio", "cambio", "sin_cambio"])
        self.assertEqual([d["deadline_vigente_ms"] for d in caso["disparos"]], [5000, 8000, 5000, 5000, 8000])
        epocas = [d["cambio"]["epoch_ms_java"] for d in caso["disparos"] if d["accion"] == "cambio"]
        self.assertEqual(len(set(epocas)), 3)
        self.assertEqual(epocas, sorted(epocas))
        self.assertEqual(caso["fin_miradas"]["motivo"], "llm_null")
        cor = caso["corridas"][0]
        self.assertTrue(cor["verificacion"]["ok"], cor["verificacion"])
        self.assertEqual([(c["de"], c["a"]) for c in cor["verificacion"]["deadline_cambios"]],
                         [(5000, 8000), (8000, 5000), (5000, 8000)])
        # analisis por cambio: ninguna negociacion del tramo con otro valor, aunque los valores se repitan
        an = caso["analisis_cambio"]["cambios"]
        self.assertEqual(len(an), 3)
        for x in an:
            self.assertEqual((x["antes_con_otro_valor"], x["despues_con_otro_valor"]), ([], []))
        self.assertEqual(caso["deadline_final_ms"], 8000)
        fila = self.csv("p2_casos.csv")[0]
        self.assertEqual((fila["n_cambios"], fila["deadlines"], fila["miradas_en"], fila["consultas"], fila["fin_miradas"]),
                         ("3", "5000>8000>5000>8000", "12>32>57>72>82", "6", "llm_null"))
        filas = self.csv("p2_miradas.csv")
        self.assertEqual([f["accion"] for f in filas],
                         ["", "cambio", "cambio", "sin_cambio", "cambio", "sin_cambio"])
        self.assertEqual([f["fin_miradas"] for f in filas], [""] * 5 + ["llm_null"])

    def test_historial_en_el_resumen(self):
        caso = self.correr(deadlines=(5000, 8000, 3000), volver=(10, 10, 10))
        self.assertEqual(self.vistas(caso), [10, 20, 30, 40])
        h = [r.get("historial_deadline") for r in self.resumenes]
        self.assertEqual(h[:2], [None, None])                       # hasta el primer cambio, el resumen de siempre
        self.assertEqual(h[2], [{"de_ms": 5000, "a_ms": 8000, "negociaciones_cerradas": 20}])
        self.assertEqual([x["a_ms"] for x in h[3]], [8000, 3000])
        self.assertEqual([r["parametros_negociacion"]["deadline_ms"] for r in self.resumenes], [5000, 5000, 8000, 3000])
        self.assertEqual([r["cobertura"]["negociaciones_vistas"] for r in self.resumenes], [10, 20, 30, 40])
        for i in range(4):
            self.assertTrue((self.carpeta / "caso_c01" / ("resumen%s.json" % ("_%d" % (i + 1) if i else ""))).is_file())

    def test_null_deja_de_mirar(self):
        caso = self.correr(deadlines=(8000, 3000), volver=(None, 10))
        self.assertEqual((len(caso["disparos"]), caso["fin_miradas"]["motivo"], caso["categoria"]),
                         (1, "llm_null", "cambio"))                  # el cambio de esa misma respuesta se aplica
        self.assertEqual(caso["deadline_final_ms"], 8000)

    def test_no_confirmado_deja_de_mirar(self):
        caso = self.correr(deadlines=(8000, 9000), volver=(10, 10), env={"JAVA_VIVO_NO_VIGILA": "1"},
                           espera_confirmacion_s=0.6)
        self.assertEqual((caso["categoria"], len(caso["disparos"]), caso["fin_miradas"]["motivo"]),
                         ("cambio_no_confirmado", 1, "cambio_no_confirmado"))
        self.assertEqual(caso["fin_miradas"]["pedido"], 10)
        self.assertEqual(caso["corridas"][0]["estado"], "OK")        # la corrida sigue

    def test_fuera_de_rango_respaldo_repite_el_intervalo(self):
        malas = {0: (cll.MIRADA_BAJO_MINIMO,) * 3, 2: (cll.SOBRE_TECHO, cll.BAJO_MINIMO, cll.MIRADA_INVALIDA),
                 3: (cll.MIRADA_INVALIDA,)}
        caso = self.correr(deadlines=(5000, 9000, 8000), volver=(15, 99, None), fallas=malas)
        # primera consulta fallida: 40 (N de la fase 1); mirada 2 fallida: sigue en 5000 y repite el 15
        self.assertEqual((caso["consulta_inicial"]["llm"]["llm_uso_respaldo"], self.vistas(caso)), (True, [40, 55, 70]))
        d = caso["disparos"][1]
        self.assertEqual((d["llm"]["llm_uso_respaldo"], d["llm"]["llm_deadline_aplicado_ms"], d["accion"]),
                         (True, 5000, "sin_cambio"))
        self.assertEqual([x["error"] for x in d["llm"]["llm_intentos"]],
                         [cll.SOBRE_TECHO, cll.BAJO_MINIMO, cll.MIRADA_INVALIDA])
        self.assertEqual((caso["disparos"][2]["llm"]["llm_n_intentos"], caso["categoria"]), (2, "cambio"))
        fila = self.csv("p2_casos.csv")[0]
        self.assertEqual((fila["n_respaldos"], fila["llm_uso_respaldo"], fila["llm_n_intentos"]), ("2", "True", "9"))

    def test_cambio_del_llm_tras_el_respaldo(self):
        """5 -> 5000 (respaldo) -> 8000 (LLM): sigue siendo cambio_respaldo, pero el cambio del LLM queda anotado."""
        fallas = {1: (cll.SOBRE_TECHO,) * 3}
        caso = self.correr(deadlines=(20000, 8000), volver=(15, None), fallas=fallas, deadline_inicial=5)
        self.assertEqual((caso["categoria"], caso["deadline_final_ms"]), ("cambio_respaldo", 8000), caso.get("motivo"))
        c = caso["cambio_resumen"]["llm_tras_respaldo"]
        self.assertEqual([(x["de_ms"], x["a_ms"], x["n_vistas"], x["consulta"]) for x in c],
                         [(5000, 8000, caso["disparos"][1]["n_vistas"], 3)])
        fila = self.csv("p2_casos.csv")[0]
        self.assertEqual((fila["deadlines"], fila["cambios_llm_tras_respaldo"], fila["n_respaldos"]),
                         ("5>5000>8000", "5000>8000@%d" % c[0]["n_vistas"], "1"))
        self.assertIn("Cambios del LLM despues del respaldo", (self.carpeta / "p2_tabla.md").read_text(encoding="utf-8"))
        self.assertEqual([f["llm_origen_deadline"] for f in self.csv("p2_miradas.csv")], ["", "respaldo, no LLM", "LLM"])

    def test_respaldo_solo_no_anota_cambio_del_llm(self):
        caso = self.correr(deadlines=(20000,), volver=(None,), fallas={1: (cll.SOBRE_TECHO,) * 3}, deadline_inicial=5)
        self.assertEqual((caso["categoria"], caso["cambio_resumen"]["llm_tras_respaldo"]), ("cambio_respaldo", []))
        self.assertEqual(self.csv("p2_casos.csv")[0]["cambios_llm_tras_respaldo"], "")

    def test_tope_de_consultas(self):
        caso = self.correr(volver=(10,) * 50, filas=200)
        self.assertEqual(len(mi.consultas_de(caso)), 10)             # 1 primera + 9 miradas
        self.assertEqual(self.vistas(caso), list(range(10, 100, 10)))
        self.assertEqual((caso["fin_miradas"]["motivo"], caso["fin_miradas"]["pedido"]), ("tope_consultas", 10))
        self.assertTrue(any("TOPE de 10 consultas" in m for m in self.mensajes))
        self.assertEqual(caso["categoria"], "sin_cambio")
        # configurable, y el deadline de la ultima consulta se aplica igual
        caso = self.correr(deadlines=(5000, 8000), volver=(10,) * 50, max_consultas=3, nombre="u")
        self.assertEqual((self.vistas(caso), caso["fin_miradas"]["motivo"], caso["deadline_final_ms"]),
                         ([10, 20], "tope_consultas", 8000))

    def test_corrida_termina_antes_de_la_mirada(self):
        caso = self.correr(volver=(500,), filas=40)
        self.assertEqual((caso["categoria"], caso["fin_miradas"]["motivo"], caso["fin_miradas"]["mirada_pendiente_en"]),
                         ("sin_cambio", "corrida_termino", 510))
        caso = self.correr(primera=500, filas=40, nombre="u")
        self.assertEqual((caso["categoria"], caso["fin_miradas"]["mirada_pendiente_en"]), ("sin_disparo", 500))

    def test_cambio_tarde(self):
        """La corrida termina mientras responde el LLM: no es una falla de Java."""
        original = cll.LLMFalso._llamar

        def lento(yo, *a, **k):
            if yo.mirada == cll.SIGUIENTE:
                import time
                time.sleep(1.5)
            return original(yo, *a, **k)
        with mock.patch.object(cll.LLMFalso, "_llamar", lento):
            caso = self.correr(deadlines=(8000,), volver=(10,), filas=15)
        self.assertEqual((caso["categoria"], caso["disparos"][0]["accion"], caso["fin_miradas"]["motivo"]),
                         ("sin_cambio", "cambio_tarde", "corrida_termino"))
        self.assertIn("termino antes de aplicarlo", caso["motivo"])
        self.assertFalse(Path(caso["archivo_deadline"]).exists())


    def test_consultas_restantes_sin_regla_de_p3(self):
        self.correr(volver=(10, 10, 10), max_consultas=4)
        self.assertEqual(len(self.prompts), 4)
        for i, p in enumerate(self.prompts, 1):
            self.assertIn('\n{"maximo":4,"actual":%d,"restantes":%d}\n' % (i, 4 - i), p)
            self.assertNotIn("se reinicia", p)
            self.assertNotIn("$", p)
        self.assertFalse(any("restantes" in json.dumps(r) for r in self.resumenes))      # fuera del resumen

    def test_csv_todo_con_cambio(self):
        caso = self.correr(deadlines=(5000, 8000, 8000), volver=(10, 15, None), entrada_miradas="csv")
        self.assertEqual((caso["categoria"], self.vistas(caso)), ("cambio", [10, 20, 35]), caso.get("motivo"))
        carpeta = self.carpeta / "caso_c01"
        textos = [(carpeta / n).read_text(encoding="utf-8").splitlines()
                  for n in ("negociaciones.csv", "negociaciones_2.csv", "negociaciones_3.csv")]
        self.assertEqual([len(t) for t in textos], [11, 21, 36])
        crudo = next((self.d / "corridas" / "p2_pequeno_t_c01_r01" / "registros_negociacion").glob("*negotiations.csv"))
        crudo = crudo.read_text(encoding="utf-8").splitlines()
        self.assertEqual(textos[1], crudo[:21])                      # tal cual el archivo, hasta la ultima de la mirada
        # tras el cambio: la columna con el deadline con que empezo cada una, y el historial en el JSON corto
        self.assertEqual([x.rsplit(",", 1)[0] for x in textos[2]], crudo[:36])
        col = [x.rsplit(",", 1)[1] for x in textos[2]]
        self.assertEqual((col[0], col[1], set(col[1:])), ("deadline_ms", "5000", {"5000", "8000"}))
        self.assertNotIn("historial_deadline", self.prompts[2])
        self.assertIn('"historial_deadline":[{"de_ms":5000,"a_ms":8000', self.prompts[3])
        for p, t in zip(self.prompts[1:], textos):
            self.assertIn("\n" + "\n".join(t) + "\n", p)
            self.assertNotIn("pct_llega_deadline", p)                 # no va el resumen
            self.assertNotIn("$", p)
        self.assertTrue((carpeta / "resumen_3.json").is_file())       # igual se guarda, para comparar
        filas = self.csv("p2_miradas.csv")
        self.assertEqual([(f["entrada"], f["filas_csv"]) for f in filas],
                         [("", ""), ("csv", "10"), ("csv", "20"), ("csv", "35")])
        self.assertEqual(self.csv("p2_casos.csv")[0]["ventana_csv"], "todo")


class P3Miradas(Vivo):
    SALIDA = "_p3"
    EJECUTAR = staticmethod(p3.ejecutar_p3)

    def test_regla_del_reinicio(self):
        self.correr(volver=(10,))
        regla = "Si cambias el deadline, la corrida se reinicia con ese valor fijo y no habra mas miradas."
        self.assertEqual([regla in p for p in self.prompts], [False, True, True])

    def test_csv_con_ventana_y_columnas(self):
        cols = ["finNegociacion", "agent", "content", "deadline_ms"]
        caso = self.correr(deadlines=(5000, 8000), volver=(20,), entrada_miradas="csv", ventana_csv=12,
                           columnas_csv=cols)
        self.assertEqual((caso["categoria"], self.vistas(caso)), ("reinicio", [10, 30]), caso.get("motivo"))
        t = (self.carpeta / "caso_c01" / "negociaciones_2.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual((t[0], len(t)), (",".join(cols), 13))
        self.assertTrue(all(len(x.split(",")) == 4 and x.endswith(",5000") for x in t[1:]), t)
        self.assertEqual([d["entrada"]["filas"] for d in caso["disparos"]], [10, 12])     # hay menos que K: todas
        self.assertIn('"negociaciones_cerradas":30,"filas_csv":12}', self.prompts[2])

    def test_una_bala(self):
        """Mira las veces que quiera; al primer cambio reinicia y no se consulta nunca mas."""
        caso = self.correr(deadlines=(5000, 5000, 8000, 3000), volver=(20, 10, 10, 10))
        self.assertEqual(caso["categoria"], "reinicio", caso.get("motivo"))
        self.assertEqual(self.vistas(caso), [10, 30, 40])
        self.assertEqual([d["accion"] for d in caso["disparos"]], ["sin_cambio", "sin_cambio", "reinicio"])
        self.assertEqual(len(self.llamadas()), 2)
        self.assertEqual([c["vigilada"] for c in caso["corridas"]], [True, False])
        self.assertEqual((caso["reinicios"], caso["deadline_final_ms"]), (1, 8000))
        self.assertEqual((caso["fin_miradas"]["motivo"], caso["fin_miradas"]["pedido"]), ("reinicio", 10))
        self.assertTrue(all("historial_deadline" not in r for r in self.resumenes))
        self.assertEqual([f["accion"] for f in self.csv("p3_miradas.csv")], ["", "sin_cambio", "sin_cambio", "reinicio"])

    def test_null_y_tope(self):
        caso = self.correr(deadlines=(5000, 5000, 8000), volver=(10, None))
        self.assertEqual((caso["categoria"], self.vistas(caso), caso["fin_miradas"]["motivo"]),
                         ("sin_reinicio", [10, 20], "llm_null"))
        caso = self.correr(volver=(10,) * 9, max_consultas=4, nombre="u")
        self.assertEqual((caso["categoria"], self.vistas(caso), caso["fin_miradas"]["motivo"]),
                         ("sin_reinicio", [10, 20, 30], "tope_consultas"))

    def test_ctrl_c_en_la_primera_consulta(self):
        with mock.patch.object(cll.LLMFalso, "_llamar", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.correr()
        caso = json.loads(next((self.d / "corridas" / "_p3").glob("t_*/caso_c01/caso.json")).read_text(encoding="utf-8"))
        self.assertEqual((caso["categoria"], caso["corridas"]), ("interrumpido", []))
        self.assertTrue(caso["terminado"])
        self.assertFalse((self.d / "llamadas.txt").exists())


class Configuracion(unittest.TestCase):

    def test_limites(self):
        for val in (p2.validar_config_p2, p3.validar_config_p3):
            c = val({"escenario": "mediano"})
            self.assertEqual((c["primera_mirada_respaldo"], c["max_consultas"]), (150, 10))
            for malo in ({"max_consultas": 1}, {"primera_mirada_respaldo": 9}, {"n_disparo": 40},
                         {"plantilla": cll.PLANTILLA},                 # la v4 no pide volver_a_mirar_en
                         {"plantilla": cll.PLANTILLA_FASE2_CSV},       # usa $registros_csv, que no hay en "resumen"
                         {"entrada_miradas": "csv", "plantilla": cll.PLANTILLA_FASE2},
                         {"entrada_miradas": "json"}, {"ventana_csv": 40}, {"columnas_csv": ["agent"]},
                         {"entrada_miradas": "csv", "ventana_csv": 0}, {"entrada_miradas": "csv", "ventana_csv": True},
                         {"entrada_miradas": "csv", "columnas_csv": ["pala"]},
                         {"entrada_miradas": "csv", "columnas_csv": ["agent", "agent"]},
                         {"entrada_miradas": "csv", "columnas_csv": []}):
                with self.assertRaises(ValueError, msg=malo):
                    val(dict({"escenario": "mediano"}, **malo))
            self.assertEqual((c["entrada_miradas"], c["plantilla_ruta"]), ("resumen", cll.PLANTILLA_FASE2))
            c = val({"escenario": "mediano", "entrada_miradas": "csv", "ventana_csv": 40})
            self.assertEqual((c["ventana_csv"], c["plantilla_ruta"]), (40, cll.PLANTILLA_FASE2_CSV))
        with self.assertRaises(ValueError):
            p3.validar_config_p3({"escenario": "mediano", "max_reinicios": 2})

    def test_plantilla_propia(self):
        """El prompt de Dani: P3 exige la regla del reinicio; las variables desconocidas se detectan antes de lanzar."""
        d = Path(tempfile.mkdtemp(prefix="test_fase2_"))
        self.addCleanup(shutil.rmtree, d, True)
        ruta = d / "dani.txt"
        base = "volver_a_mirar_en $registros_csv $consultas_json"
        cfg = {"escenario": "pequeno", "entrada_miradas": "csv", "plantilla": str(ruta)}
        ruta.write_text(base, encoding="utf-8")
        self.assertEqual(p2.validar_config_p2(cfg)["plantilla_ruta"], str(ruta))
        with self.assertRaisesRegex(ValueError, "regla_cambio"):
            p3.validar_config_p3(cfg)
        for malo, texto in ((base + " $otra", "otra"), (base + " $ 5", "suelto"), ("volver_a_mirar_en $registros_csv",
                                                                                 "consultas_json")):
            ruta.write_text(malo, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, texto):
                p2.validar_config_p2(cfg)


class RecorteCSV(unittest.TestCase):

    def test_filas_exactas(self):
        d = Path(tempfile.mkdtemp(prefix="test_fase2_"))
        self.addCleanup(shutil.rmtree, d, True)
        ruta = d / "n.csv"
        filas = ["m,PA01,%d,%d,PA01 C-%d,%s,10,null,1,2,0,0,-1" % (i, i + 10, i, "motivo, con coma" if i == 2 else "x")
                 for i in range(1, 6)]
        cab = "timestamp,agent,inicioNegociacion,finNegociacion,conversationId,content, duracion, ganador, " \
              "proposesRecibidas, refusesRecibidas, informRecibidos, cancelRecibidos, t_sim_ms"
        ruta.write_bytes(("\r\n".join([cab] + filas) + "\r\nincompleta,PA").encode())
        negs = rl.leer_negociaciones(str(ruta))
        self.assertEqual(rl.recortar_csv(ruta, negs[:3], 5000).split("\n"), [cab] + filas[:3])
        self.assertEqual(rl.recortar_csv(ruta, negs[1:3], 5000, ["content", "duracion"]),
                         "content,duracion\nmotivo, con coma,10\nx,10")
        ruta.write_text(cab + "\n" + filas[4] + "\n")               # el archivo se reemplazo: no se envia otra cosa
        with self.assertRaises(ValueError):
            rl.recortar_csv(ruta, negs[:1], 5000)


if __name__ == "__main__":
    unittest.main()
