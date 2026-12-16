"""Regresion del resumen (llm/resumen_logs.py): con UN solo deadline debe salir identico, byte por byte, al de la
fase 1 (commit 20d6a13), salvo lo que agrego la version 4: el numero de version y el bloque
respuestas_camiones (ver sin_version_4). Lo usan P1 y el evaluador offline del prompt, no solo P2 y P3 (bitacora Gemini, F2).

Dos partes:
  1. Datos del repo (siempre): pruebas/datos/regresion_resumen/. Crudos de dos corridas del piloto G1 de la linea
     Gemini (VM, un pequeno y un mediano, 5000 ms) y los resumenes que daba el codigo de 20d6a13. El piloto es la
     linea base: no llamo al LLM, asi que esos resumenes no los guardo el lote, se generaron con ese commit.
  2. Corridas guardadas (solo si se indica): recalcula el resumen de cada caso P1, P2 y P3 desde sus crudos y lo
     compara con el resumen.json que guardo el pipeline. Sirve para el lote Gemini real en cuanto este en el PC:
       TDS_REGRESION_CORRIDAS=<carpeta corridas/> python -m unittest pruebas.test_regresion_resumen -v
     Varias carpetas: separadas por os.pathsep (";" en Windows). Sin la variable, queda omitida.
"""
import gzip
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from llm import resumen_logs as rl  # noqa: E402

DATOS = REPO / "pruebas" / "datos" / "regresion_resumen"
VARIABLE = "TDS_REGRESION_CORRIDAS"
CORTES = {"pequeno": 40, "mediano": 150}


def armar_corrida(origen, destino):
    """Deja en destino la carpeta de una corrida (como corridas/<etiqueta>/) desde los datos comprimidos."""
    reg = Path(destino) / "registros_negociacion"
    reg.mkdir(parents=True)
    for n in ("configuracion.json", "resumen_plan.json"):
        shutil.copy(str(Path(origen) / n), str(Path(destino) / n))
    with gzip.open(str(Path(origen) / "negotiations.csv.gz"), "rb") as f:
        (reg / "negotiations.csv").write_bytes(f.read())


def sin_version_4(texto):
    """El resumen sin el bloque respuestas_camiones y con version 3: lo demas no puede cambiar ni un byte."""
    r = json.loads(texto)
    r.pop("respuestas_camiones", None)
    if r["version_resumen"] == 4:
        r["version_resumen"] = 3
    return rl.serializar(r)


def resumenes(corrida, corte):
    """{nombre: texto serializado}: como P1 (completo), como el evaluador (fraccion) y como P2/P3 (primeras N)."""
    d = rl.leer_corrida(str(corrida))
    cfg = d["configuracion"]
    vivo = rl.resumir(d["negociaciones"][:corte], cfg["deadline_ms"], escenario=cfg["escenario"],
                      parametros=cfg["parametros"], motivo_fin="en_curso")
    return {"completo": rl.serializar(rl.resumir_corrida(str(corrida))),
            "fraccion_25": rl.serializar(rl.resumir_corrida(str(corrida), fraccion=0.25, ultimas_k=3)),
            "primeras_n": rl.serializar(vivo)}


def _crudo(carpeta):
    if not Path(carpeta).is_dir():
        return None
    return next(iter(sorted(Path(carpeta).glob("*negotiations.csv"))), None)


def recalcular_caso(ruta_caso, raiz):
    """(resumen guardado, resumen recalculado con el codigo actual), como textos; None si faltan los crudos."""
    ruta_caso = Path(ruta_caso)
    guardado = ruta_caso.parent / "resumen.json"
    caso = json.loads(ruta_caso.read_text(encoding="utf-8"))
    if not guardado.is_file():
        return None
    guardado = json.loads(guardado.read_text(encoding="utf-8"))
    if caso.get("pipeline") in ("P2", "P3"):
        c, d = caso["corridas"][0], caso["disparos"][0]
        csv = _crudo(Path(raiz) / c["etiqueta"] / "registros_negociacion")
        csv = csv or _crudo(ruta_caso.parent / "jade_ini" / "crudos_detenida")
        if csv is None:
            return None
        negs = [x for x in rl.leer_negociaciones(str(csv)) if x.inicio_ms >= c["inicio_epoch_ms"]]
        nuevo = rl.resumir(negs[:d["n_vistas"]], d["deadline_vigente_ms"],
                           escenario={k: caso["escenario_resumen"][k] for k in ("archivo", "palas", "camiones")},
                           parametros=c["config_log"]["parametros"] if c.get("config_log") else None,
                           motivo_fin="en_curso")
    else:
        corrida = Path(raiz) / caso["inicial"]["etiqueta"]
        if _crudo(corrida / "registros_negociacion") is None:
            return None
        nuevo = rl.resumir_corrida(str(corrida))
    return rl.serializar(guardado), rl.serializar(nuevo)


class RegresionResumen(unittest.TestCase):
    maxDiff = 2000

    def test_datos_del_repo(self):
        for esc, corte in CORTES.items():
            d = Path(tempfile.mkdtemp(prefix="test_regresion_"))
            self.addCleanup(shutil.rmtree, d, True)
            armar_corrida(DATOS / esc, d / "c")
            esperados = json.loads((DATOS / esc / "resumenes_20d6a13.json").read_text(encoding="utf-8"))
            for nombre, texto in resumenes(d / "c", corte).items():
                with self.subTest(escenario=esc, resumen=nombre):
                    self.assertEqual(json.loads(texto)["version_resumen"], 4)
                    self.assertIn("respuestas_camiones", json.loads(texto))
                    self.assertEqual(sin_version_4(texto), esperados[nombre])

    @unittest.skipUnless(os.environ.get(VARIABLE), "sin %s: no hay corridas guardadas que comparar" % VARIABLE)
    def test_corridas_guardadas(self):
        comparados, sin_crudos = 0, []
        for raiz in os.environ[VARIABLE].split(os.pathsep):
            for ruta in sorted(Path(raiz).rglob("caso.json")):
                if "_descartados" in ruta.parts:
                    continue
                par = recalcular_caso(ruta, raiz)
                if par is None:
                    sin_crudos.append(str(ruta))
                    continue
                comparados += 1
                with self.subTest(caso=str(ruta)):
                    self.assertEqual(sin_version_4(par[1]), sin_version_4(par[0]))
        print("\nresumenes guardados comparados: %d; sin crudos o sin resumen: %d %s"
              % (comparados, len(sin_crudos), sin_crudos), file=sys.stderr)
        self.assertGreater(comparados, 0, "no se encontro ningun caso con resumen guardado y crudos")


if __name__ == "__main__":
    unittest.main()
