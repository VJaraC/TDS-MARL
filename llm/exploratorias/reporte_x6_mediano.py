#!/usr/bin/env python3
"""X6 del mediano: 2001 contra 5000 sin LLM. Solo lee corridas terminadas; usa el Mann-Whitney de reporte_x6.

Las bases r1-r3 del lote (tds-marl-vm) se leen del resumen_corridas.csv que trae el paquete de X6.
  python -m llm.exploratorias.reporte_x6_mediano --base ..
"""
import argparse
import csv
import glob
import json
import os
import statistics as st
from collections import Counter

from llm.exploratorias import evaluar_offline as eo
from llm.exploratorias.reporte_x6 import mann_whitney

SALIDA = os.path.join(eo.REPO, "resultados_gemini", "x6_mediano")
COMMIT = "8015254"


def fila(origen, nombre, deadline, p, validez):
    assert validez and int(p["solapes_total"]) == 0, nombre
    return {"origen": origen, "corrida": nombre, "deadline_ms": int(deadline),
            "toneladas": round(float(p["toneladas_descargadas_en_turno"])), "ciclos": int(p["ciclos_planificados_en_turno"]),
            "duracion_min": round(int(p["duracion_negociacion_inicial_ms"]) / 6e4, 2),
            "mensajes": int(p["mensajes_total"]), "negociaciones": int(p["negociaciones_total"])}


def leer(base):
    filas = []
    for origen, patron in (("X6 (VM A)", "x6_mediano/corridas/x6_mediano_d*"), ("X0b (VM B)", "x0b_2001_mediano/corridas/gbase_mediano_x0b*"),
                           ("lote, base (VM B)", "lote_gemini/corridas/gbase_mediano_ronda*")):
        for c in sorted(glob.glob(os.path.join(base, patron))):
            with open(c + "/configuracion.json", encoding="utf-8") as f:
                g = json.load(f)
            with open(c + "/resumen_plan.json", encoding="utf-8") as f:
                p = json.load(f)
            assert (g["deadline_cambios"], g["usar_plan_inicial_fijo"], g["metodo_rescheduling"],
                    g["tope_negociacion_min"], g["git_commit"][:7]) == ([], False, "NINGUNO", None, COMMIT), c
            # git_sucio solo se acepta en X6: su lote exige que lo unico sin commit sea la bitacora
            assert not g["git_sucio"] or origen.startswith("X6"), c
            filas.append(fila(origen, os.path.basename(c), g["deadline_ms"], p,
                              p["corrida_valida"] and p["motivo_fin_negociacion"] == "negociacion_completa"))
    with open(os.path.join(base, "x6_mediano/corridas/_x6_mediano/respaldo_csv/resumen_corridas.csv"), encoding="utf-8") as f:
        for p in csv.DictReader(f):
            if p["etiqueta"].startswith("gbase_mediano_"):
                if p["git_commit"][:7] != COMMIT:
                    print("excluida por ser piloto de otro commit:", p["etiqueta"], p["git_commit"][:7], p["toneladas_descargadas_en_turno"])
                    continue
                assert (p["git_sucio"], p["usar_plan_inicial_fijo"], p["metodo_rescheduling"], p["tope_negociacion_min"]) == ("false", "false", "NINGUNO", "")
                filas.append(fila("lote, base (VM A)", p["etiqueta"], p["deadline_ms"], p,
                                  p["corrida_valida"] == "true" and p["motivo_fin_negociacion"] == "negociacion_completa"))
    return filas


def escribir(nombre, filas):
    with open(os.path.join(SALIDA, nombre), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print("|".join(filas[0]))
    for f in filas:
        print("|".join(map(str, f.values())))


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--base", required=True)
    filas = sorted(leer(a.parse_args().base), key=lambda f: f["deadline_ms"])
    os.makedirs(SALIDA, exist_ok=True)
    escribir("x6_mediano_corridas.csv", filas)
    resumen = []
    for nombre, sel in (("solo X6", lambda f: f["origen"].startswith("X6")), ("X6 + X0b + bases", lambda f: True)):
        g = {d: [f for f in filas if f["deadline_ms"] == d and sel(f)] for d in (2001, 5000)}
        t = {d: [f["toneladas"] for f in g[d]] for d in g}
        u, pv, prob = mann_whitney(t[2001], t[5000])
        for d in g:
            m = [f["duracion_min"] for f in g[d]]
            resumen.append({"grupo": nombre, "deadline_ms": d, "n": len(m), "ton_mediana": st.median(t[d]), "ton_min": min(t[d]),
                            "ton_max": max(t[d]), "ton_media": round(st.mean(t[d])), "min_mediana": round(st.median(m), 2),
                            "min_min": min(m), "min_max": max(m), "U_2001": u, "p_exacto": round(pv, 4), "prob_2001_mayor": round(prob, 3)})
    escribir("x6_mediano_resumen.csv", resumen)
    print("toneladas repetidas:", {k: v for k, v in Counter(f["toneladas"] for f in filas).items() if v > 1})


if __name__ == "__main__":
    main()
