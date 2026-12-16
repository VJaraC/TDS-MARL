#!/usr/bin/env python3
"""X8b, antes y despues del campo de tiempo de respuesta: deadline recomendado, clasificacion y respuestas a tiempo.

A tiempo = respuestas cuyo tiempo medido (resumen_logs.leer_respuestas) es <= deadline recomendado, en la misma
corrida: en el corte de 40 y en la corrida completa. Supone que los camiones responden igual con otro deadline.
  python -m llm.exploratorias.reporte_x8b      sin red; escribe resultados_gemini/x8b_tiempo_respuesta/x8b_tabla.csv
"""
import csv
import os
from unittest import mock

from llm import resumen_logs as rl
from llm.exploratorias import evaluar_offline as eo
from llm.exploratorias import lote_x8b as x

DIR = os.path.join(eo.REPO, "resultados_gemini")


def tiempos(ruta, negs, hasta):
    """Lista de tiempos de respuesta (ms) con el mismo calculo del resumen."""
    visto, real = [], rl.statistics.median
    with mock.patch.object(rl.statistics, "median", side_effect=lambda t: (visto.append(list(t)), real(t))[1]):
        rl.leer_respuestas(ruta, negs, hasta)
    return visto[0] if visto else []


def clase(real, rec):
    if real != 5:
        return "correcto" if rec >= 2001 else "baja de 2001"
    return "sube a 2001 o mas" if rec >= 2001 else "por verificar" if rec >= 1000 else "incorrecto"


def main():
    t = {}
    for c in x.CORRIDAS:
        d = os.path.join(x.BASE, c)
        leida = rl.leer_corrida(d)
        negs, ruta = leida["negociaciones"], rl._archivo_registro(d, "messages.csv")
        t[os.path.basename(c)] = (tiempos(ruta, negs[:40], negs[39].marca),
                                  tiempos(ruta, negs, leida["resumen_plan"]["captura_plan"]))
    filas = []
    for pasada, carpeta in (("antes", "x8b"), ("despues", "x8b_tiempo_respuesta")):
        with open(os.path.join(DIR, carpeta, "evaluaciones.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rec, (c40, todo) = int(r["deadline_recomendado_ms"]), t[r["corrida"]]
                filas.append({"pasada": pasada, "corrida": r["corrida"], "deadline_real_ms": r["deadline_real_ms"],
                              "semilla": r["semilla"], "recomendado_ms": rec, "clase": clase(int(r["deadline_real_ms"]), rec),
                              "corte40_a_tiempo": sum(v <= rec for v in c40), "corte40_total": len(c40),
                              "completa_a_tiempo": sum(v <= rec for v in todo), "completa_total": len(todo),
                              "completa_pct": round(100.0 * sum(v <= rec for v in todo) / len(todo), 2),
                              "latencia_ms": r["latencia_ms"], "costo_usd": r["costo_usd_estimado"],
                              "justificacion": r["justificacion"]})
    with open(os.path.join(DIR, "x8b_tiempo_respuesta", "x8b_tabla.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(filas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    for r in filas:
        print(*[r[k] for k in list(r)[:-3]])
    for p in ("antes", "despues"):
        la = [float(r["latencia_ms"]) for r in filas if r["pasada"] == p]
        print(p, "latencia mediana %.0f, min %.0f, max %.0f; costo %.4f" % (
            rl.statistics.median(la), min(la), max(la), sum(float(r["costo_usd"]) for r in filas if r["pasada"] == p)))


if __name__ == "__main__":
    main()
