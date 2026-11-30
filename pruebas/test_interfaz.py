#!/usr/bin/env python3
"""Pruebas de interfaz_lotes.py (necesita entorno grafico y tkinter).

Todo ocurre en una copia temporal de interfaz_lotes.py y correr_lote.py, con un
"java" falso (el mismo de test_correr_lote, via TDS_JAVA_CMD): no se ejecuta JADE ni se
toca corridas/ del repositorio. Los dialogos se reemplazan por funciones que
registran lo que se mostro.

Uso (desde la raiz del repo):  python3 -m unittest pruebas.test_interfaz -v
"""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from pruebas.test_correr_lote import JAVA_FALSO  # noqa: E402

try:
    import tkinter as tk
    tk.Tk().destroy()
    HAY_TK = True
except Exception:  # sin tkinter o sin pantalla
    HAY_TK = False


@unittest.skipUnless(HAY_TK, "requiere tkinter y entorno grafico")
class Interfaz(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="tds_ui_"))
        for f in ("correr_lote.py", "interfaz_lotes.py", "experimentos_ejemplo.json",
                  "experimentos_parametros_ejemplo.json"):
            shutil.copy(REPO / f, cls.d)
        import correr_lote
        for owl in correr_lote.ESCENARIOS.values():
            (cls.d / owl).write_text("x")
        (cls.d / "java_falso.py").write_text(JAVA_FALSO)
        cls.java_antes = os.environ.get("TDS_JAVA_CMD")
        os.environ["TDS_JAVA_CMD"] = json.dumps([sys.executable, str(cls.d / "java_falso.py")])
        os.environ["JAVA_FALSO_SEG"] = "2"
        # importar las COPIAS (su REPO es la carpeta temporal)
        for m in ("correr_lote", "interfaz_lotes"):
            sys.modules.pop(m, None)
        sys.path.insert(0, str(cls.d))
        cls.il = importlib.import_module("interfaz_lotes")
        assert cls.il.REPO == cls.d

    @classmethod
    def tearDownClass(cls):
        if cls.java_antes is None:
            os.environ.pop("TDS_JAVA_CMD", None)
        else:
            os.environ["TDS_JAVA_CMD"] = cls.java_antes
        os.environ.pop("JAVA_FALSO_SEG", None)
        sys.path.remove(str(cls.d))
        for m in ("correr_lote", "interfaz_lotes"):
            sys.modules.pop(m, None)
        shutil.rmtree(cls.d, ignore_errors=True)

    def setUp(self):
        self.errores, self.preguntas = [], []
        mb = self.il.messagebox
        mb.showerror = lambda t, m: self.errores.append(m)
        mb.askyesno = lambda *a, **k: True
        self.respuesta_cerrar = None
        mb.askyesnocancel = lambda *a, **k: (self.preguntas.append(a[0]), self.respuesta_cerrar)[1]
        self.raiz = tk.Tk()
        self.ui = None

    def tearDown(self):
        try:
            self.raiz.destroy()
        except tk.TclError:
            pass

    def abrir(self, archivo=None):
        self.ui = self.il.Interfaz(self.raiz, archivo)
        self.raiz.update()
        return self.ui

    def filas(self):
        return [self.ui.tabla.item(i, "values") for i in self.ui.tabla.get_children()]

    def esperar(self, condicion, maximo=90):
        t0 = time.time()
        while time.time() - t0 < maximo:
            self.raiz.update()
            if condicion():
                return True
            time.sleep(0.1)
        return False

    # ── edicion ───────────────────────────────────────────────────────
    def test_ida_y_vuelta_del_ejemplo(self):
        ui = self.abrir(self.d / "experimentos_ejemplo.json")
        self.assertEqual(ui.a_datos(), json.loads((self.d / "experimentos_ejemplo.json").read_text()))

    def test_opciones_generales_ida_y_vuelta(self):
        ui = self.abrir()
        casos = [
            {"tiempo_maximo_por_corrida_min": None, "nucleos_cpu": "0-3", "mostrar_ventana": True},
            {"tiempo_maximo_por_corrida_min": 30, "tope_negociacion_min": 2.5, "nucleos_cpu": None},
            {"tiempo_maximo_por_corrida_min": 360, "tope_negociacion_min": None, "nucleos_cpu": None},
        ]
        for gen in casos:
            d = dict(gen, configuraciones=[{"nombre": "a", "escenario": "mediano", "repeticiones": 2, "deadline_ms": 1}])
            ui.desde_datos(d)
            self.assertEqual(ui.a_datos(), d)

    def test_agregar_duplicar_quitar_mover(self):
        ui = self.abrir()
        ui.nueva_fila()
        self.assertEqual([f[0] for f in self.filas()], ["base", "config2"])
        ui.tabla.selection_set(ui.tabla.get_children()[0])
        ui.duplicar()
        self.assertEqual([f[0] for f in self.filas()], ["base", "base_copia", "config2"])
        ui.mover(1)
        self.assertEqual([f[0] for f in self.filas()], ["base", "config2", "base_copia"])
        ui.quitar()
        self.assertEqual([f[0] for f in self.filas()], ["base", "config2"])

    def test_editar_celda_con_doble_clic(self):
        ui = self.abrir()
        iid = ui.tabla.get_children()[0]
        self.raiz.update()
        x, y, w, h = ui.tabla.bbox(iid, "#4")                          # columna deadline_ms
        ui.editar_celda(type("E", (), {"x": x + 5, "y": y + 3})())
        editor = [c for c in ui.tabla.winfo_children() if c.winfo_class() in ("TEntry", "TCombobox")][-1]
        editor.focus_force()
        self.raiz.update()
        editor.delete(0, "end")
        editor.insert(0, "1234")
        editor.event_generate("<Return>", when="tail")
        self.raiz.update()
        self.assertEqual(self.filas()[0][3], "1234")
        self.assertEqual(ui.a_datos()["configuraciones"][0]["deadline_ms"], 1234)

    def test_validacion_con_mensajes_claros(self):
        ui = self.abrir()
        ui.nueva_fila({"nombre": "base", "escenario": "pequeno", "repeticiones": "x"})
        ui.nueva_fila({"nombre": "b", "escenario": "pequeno", "repeticiones": 1, "deadline_ms": "-3"})
        ui.v_tmax.set("mucho")
        self.assertIsNone(ui.validar())
        self.assertIn("'x' no es un número entero", self.errores[-1])
        self.assertIn("Tiempo máximo: 'mucho'", self.errores[-1])
        ui.v_tmax.set("60")
        ui.tabla.item(ui.tabla.get_children()[1], values=("base", "pequeno", "1", ""))
        self.assertIsNone(ui.validar())
        self.assertIn("el nombre esta repetido", self.errores[-1])
        ui.tabla.item(ui.tabla.get_children()[1], values=("otra", "pequeno", "1", "-3"))
        self.assertIsNone(ui.validar())
        self.assertIn("'deadline_ms' debe ser un entero > 0", self.errores[-1])
        n = len(self.errores)
        ui.tabla.item(ui.tabla.get_children()[1], values=("otra", "pequeno", "1", ""))
        ui.tabla.item(ui.tabla.get_children()[2], values=("b", "pequeno", "1", "2"))
        self.assertIsNotNone(ui.validar())
        self.assertEqual(len(self.errores), n)

    # ── parametros por configuracion ──────────────────────────────────
    def fila_con(self, **params):
        """Valores de una fila: nombre, escenario, repeticiones y los parametros por clave."""
        claves = [c[0] for c in self.il.COLUMNAS]
        base = {"nombre": "p", "escenario": "pequeno", "repeticiones": "1"}
        base.update(params)
        return tuple(base.get(k, "") for k in claves)

    def test_columnas_de_todos_los_parametros_con_su_defecto(self):
        ui = self.abrir()
        cl = self.il.correr_lote
        claves = [c[0] for c in self.il.COLUMNAS]
        self.assertEqual(claves[:4], ["nombre", "escenario", "repeticiones", "deadline_ms"])
        self.assertEqual(claves[3:], list(cl.PARAMETROS))
        titulos = {k: ui.tabla.heading(k, "text") for k in claves}
        for k, esperado in (("deadline_ms", "5000"), ("umbral_confirmacion_ms", "60000"), ("prob_disconfirm", "0.5"),
                            ("peso_espera_pala", "2.0"), ("peso_viaje_vacio", "1.0"), ("peso_viaje_cargado", "1.0"),
                            ("peso_espera_descarga", "1.5"), ("peso_capacidad", "1000.0"),
                            ("paso_reoferta_ms", "60000")):
            self.assertEqual(titulos[k], "%s (vacío = %s)" % (k, esperado))
        tipos = {c[0]: c[2] for c in self.il.COLUMNAS}
        self.assertEqual(tipos["umbral_confirmacion_ms"], "entero_opcional")
        self.assertEqual(tipos["paso_reoferta_ms"], "entero_opcional")
        self.assertEqual(tipos["prob_disconfirm"], "real_opcional")
        self.assertEqual(tipos["peso_capacidad"], "real_opcional")

    def test_ida_y_vuelta_con_parametros(self):
        ui = self.abrir()
        confs = [
            {"nombre": "a", "escenario": "pequeno", "repeticiones": 1},
            {"nombre": "b", "escenario": "mediano", "repeticiones": 2, "deadline_ms": 3000,
             "umbral_confirmacion_ms": 0, "prob_disconfirm": 1e-05, "peso_espera_pala": 2.5,
             "peso_viaje_vacio": 0, "peso_viaje_cargado": 1e+20, "peso_espera_descarga": 0.30000000000000004,
             "peso_capacidad": 123456.789, "paso_reoferta_ms": 2 ** 63 - 1},
            {"nombre": "c", "escenario": "grande", "repeticiones": 1, "prob_disconfirm": 1, "peso_capacidad": 0},
        ]
        d = {"tiempo_maximo_por_corrida_min": 360, "nucleos_cpu": None, "configuraciones": confs}
        ui.desde_datos(d)
        self.assertEqual(ui.a_datos(), d)
        self.assertIsNotNone(ui.validar())
        _, corridas = self.il.correr_lote.validar_datos(ui.a_datos())
        self.assertEqual(corridas[1]["propiedades"]["tds.probDisconfirm"], "1e-05")
        self.assertEqual(corridas[1]["propiedades"]["tds.pasoReofertaMs"], "9223372036854775807")

    def test_vacio_es_por_defecto(self):
        ui = self.abrir()
        iid = ui.tabla.get_children()[0]
        ui.tabla.item(iid, values=self.fila_con())
        c = ui.a_datos()["configuraciones"][0]
        self.assertEqual(c, {"nombre": "p", "escenario": "pequeno", "repeticiones": 1})
        ui.tabla.item(iid, values=self.fila_con(prob_disconfirm="0.75", paso_reoferta_ms="30000",
                                                peso_capacidad="2.0"))
        c = ui.a_datos()["configuraciones"][0]
        self.assertEqual((c["prob_disconfirm"], c["paso_reoferta_ms"], c["peso_capacidad"]), (0.75, 30000, 2))
        self.assertIsInstance(c["paso_reoferta_ms"], int)

    def test_reales_grandes_no_se_vuelven_enteros_gigantes(self):
        ui = self.abrir()
        iid = ui.tabla.get_children()[0]
        ui.tabla.item(iid, values=self.fila_con(peso_capacidad="1e300", peso_viaje_vacio="-0.0",
                                                peso_espera_pala="1e15"))
        c = ui.a_datos()["configuraciones"][0]
        self.assertEqual(json.dumps(c["peso_capacidad"]), "1e+300")          # no un entero de 301 cifras
        self.assertEqual((c["peso_viaje_vacio"], c["peso_espera_pala"]), (0, 10 ** 15))
        self.assertIsNotNone(ui.validar())

    def test_json_viejo_solo_deadline(self):
        viejo = self.d / "viejo.json"
        datos = {"tiempo_maximo_por_corrida_min": 360, "tope_negociacion_min": None, "nucleos_cpu": None,
                 "configuraciones": [{"nombre": "v", "escenario": "pequeno", "repeticiones": 3, "deadline_ms": 1000},
                                     {"nombre": "w", "escenario": "pequeno", "repeticiones": 1}]}
        viejo.write_text(json.dumps(datos))
        ui = self.abrir(viejo)
        self.assertEqual(ui.a_datos(), datos)
        self.assertTrue(ui.guardar())
        self.assertEqual(json.loads(viejo.read_text()), datos)          # no agrega claves nuevas

    def test_validacion_de_parametros_nuevos(self):
        ui = self.abrir()
        iid = ui.tabla.get_children()[0]
        casos = [
            (dict(umbral_confirmacion_ms="1.5"), "umbral_confirmacion_ms: '1.5' no es un número entero"),
            (dict(umbral_confirmacion_ms="60000.0"), "umbral_confirmacion_ms: '60000.0' no es un número entero"),
            (dict(paso_reoferta_ms="abc"), "paso_reoferta_ms: 'abc' no es un número entero"),
            (dict(peso_capacidad="mucho"), "peso_capacidad: 'mucho' no es un número"),
            (dict(umbral_confirmacion_ms="-1"), "'umbral_confirmacion_ms' debe ser un entero >= 0"),
            (dict(paso_reoferta_ms="0"), "'paso_reoferta_ms' debe ser un entero > 0"),
            (dict(prob_disconfirm="1.01"), "'prob_disconfirm' debe ser un numero entre 0 y 1"),
            (dict(prob_disconfirm="-0.1"), "'prob_disconfirm' debe ser un numero entre 0 y 1"),
            (dict(peso_espera_pala="nan"), "'peso_espera_pala' debe ser un numero >= 0"),
            (dict(peso_viaje_vacio="inf"), "'peso_viaje_vacio' debe ser un numero >= 0"),
            (dict(peso_viaje_cargado="-2"), "'peso_viaje_cargado' debe ser un numero >= 0"),
            (dict(peso_espera_descarga="1e400"), "'peso_espera_descarga' debe ser un numero >= 0"),
        ]
        for params, mensaje in casos:
            with self.subTest(params=params):
                ui.tabla.item(iid, values=self.fila_con(**params))
                self.assertIsNone(ui.validar())
                self.assertIn(mensaje, self.errores[-1])
        # varios errores a la vez, todos juntos en un mensaje
        ui.tabla.item(iid, values=self.fila_con(prob_disconfirm="2", peso_capacidad="-1", paso_reoferta_ms="0",
                                                umbral_confirmacion_ms="-5"))
        self.assertIsNone(ui.validar())
        for k in ("prob_disconfirm", "peso_capacidad", "paso_reoferta_ms", "umbral_confirmacion_ms"):
            self.assertIn("'%s' debe ser" % k, self.errores[-1])
        # bordes validos
        n = len(self.errores)
        ui.tabla.item(iid, values=self.fila_con(prob_disconfirm="0", peso_capacidad="0", paso_reoferta_ms="1",
                                                umbral_confirmacion_ms="0", peso_espera_pala="1e-05"))
        self.assertIsNotNone(ui.validar())
        ui.tabla.item(iid, values=self.fila_con(prob_disconfirm="1"))
        self.assertIsNotNone(ui.validar())
        self.assertEqual(len(self.errores), n)

    def test_simular_con_parametros(self):
        ui = self.abrir(self.d / "experimentos_parametros_ejemplo.json")
        ui.simular()
        ventanas = [w for w in self.raiz.winfo_children() if isinstance(w, tk.Toplevel)]
        texto = ventanas[-1].winfo_children()[0].get("1.0", "end")
        self.assertIn("base: todos por defecto", texto)
        for x in ("-Dtds.umbralConfirmacionMs=0", "-Dtds.probDisconfirm=0.2", "-Dtds.pasoReofertaMs=30000",
                  "-Dtds.pesoCapacidad=0"):
            self.assertIn(x, texto)

    def test_guardar_no_escribe_si_hay_errores(self):
        ui = self.abrir()
        ui.archivo = self.d / "no_debe_existir.json"
        ui.nueva_fila({"nombre": "base", "escenario": "pequeno", "repeticiones": 1})     # nombre repetido
        self.assertFalse(ui.guardar())
        self.assertFalse(ui.archivo.exists())

    def test_cargar_json_roto(self):
        roto = self.d / "roto.json"
        roto.write_text("{ no")
        ui = self.abrir()
        ui.cargar(roto)
        self.assertTrue(self.errores)
        self.assertIsNone(ui.archivo)

    def test_simular(self):
        ui = self.abrir(self.d / "experimentos_ejemplo.json")
        lotes = self.d / "corridas" / "_lotes"
        antes = sorted(lotes.iterdir()) if lotes.exists() else []
        ui.simular()
        ventanas = [w for w in self.raiz.winfo_children() if isinstance(w, tk.Toplevel)]
        texto = ventanas[-1].winfo_children()[0].get("1.0", "end")
        self.assertIn("SIMULACION: no se compila ni se ejecuta nada.", texto)
        self.assertIn("Total: 30 corridas", texto)
        self.assertEqual(sorted(lotes.iterdir()) if lotes.exists() else [], antes)   # no crea lotes

    # ── lanzar ────────────────────────────────────────────────────────
    def preparar_lote(self, nombre, reps):
        archivo = self.d / ("%s.json" % nombre)
        archivo.write_text(json.dumps({"tiempo_maximo_por_corrida_min": 5, "configuraciones": [
            {"nombre": nombre, "escenario": "pequeno", "repeticiones": reps}]}))
        ui = self.abrir(archivo)
        # el script compilaria con javac: se lanza con --sin-compilar agregando el argumento
        orig = subprocess.Popen
        self.il.subprocess.Popen = lambda cmd, **kw: orig(cmd + ["--sin-compilar"], **kw)
        self.addCleanup(setattr, self.il.subprocess, "Popen", orig)
        return ui

    def test_lanzar_progreso_y_detener(self):
        ui = self.preparar_lote("ui_ok", 3)
        ui.lanzar()
        self.assertEqual(str(ui.b_lanzar.cget("state")), "disabled")
        vistos = set()

        def mirar():
            vistos.update({ui.l_lote.cget("text"), ui.l_corrida.cget("text"), ui.l_detalle.cget("text")})
            return "Corrida 2 de 3" in ui.l_corrida.cget("text")
        self.assertTrue(self.esperar(mirar))
        ui.detener()
        self.assertIn("Se detendrá", ui.b_detener.cget("text"))
        self.assertTrue(self.esperar(lambda: (mirar(), ui.proc is None)[1]))
        estados = [ui.t_corridas.item(i, "values")[1] for i in ui.t_corridas.get_children()]
        self.assertEqual(estados, ["OK", "OK", "no ejecutada"])
        self.assertEqual(ui.pb_lote["value"], 100.0)
        self.assertTrue(any("sin estimacion" in v for v in vistos))
        self.assertTrue(any("resta: 0 min 0" in v or "resta: 0 min 1" in v or "resta: 0 min 2" in v for v in vistos))
        self.assertTrue(any(v.startswith("Palas con turno lleno: 1 de 5") for v in vistos))
        self.assertIn("Resumen del lote", ui.texto.get("1.0", "end"))
        self.assertEqual(str(ui.b_lanzar.cget("state")), "normal")

    def test_cerrar_con_lote_corriendo(self):
        # Cancelar: la ventana sigue y el lote tambien
        ui = self.preparar_lote("ui_cerrar", 2)
        ui.lanzar()
        self.esperar(lambda: "Corrida 1" in ui.l_corrida.cget("text"))
        self.respuesta_cerrar = None
        ui.al_cerrar()
        self.assertEqual(len(self.preguntas), 1)
        self.assertTrue(self.raiz.winfo_exists())
        self.assertTrue(ui.corriendo())
        # Si: pide detener tras la corrida en curso y cierra; el lote termina solo
        proc, carpeta = ui.proc, ui.dir_lote
        self.respuesta_cerrar = True
        ui.al_cerrar()
        self.assertTrue((carpeta / "DETENER").exists())
        proc.wait(60)
        estados = [c["estado"] for c in json.loads((carpeta / "estado.json").read_text())["corridas"]]
        self.assertEqual(estados, ["OK", "no ejecutada"])

    def test_cerrar_y_dejar_corriendo(self):
        ui = self.preparar_lote("ui_fondo", 2)
        ui.lanzar()
        proc, carpeta = ui.proc, ui.dir_lote
        self.respuesta_cerrar = False
        ui.al_cerrar()                                                  # No: cierra sin detener
        self.assertFalse((carpeta / "DETENER").exists())
        proc.wait(60)                                                   # el lote sigue hasta el final
        estados = [c["estado"] for c in json.loads((carpeta / "estado.json").read_text())["corridas"]]
        self.assertEqual(estados, ["OK", "OK"])

    def test_cerrar_sin_lote_no_pregunta(self):
        ui = self.abrir()
        ui.al_cerrar()
        self.assertEqual(self.preguntas, [])


if __name__ == "__main__":
    unittest.main()
