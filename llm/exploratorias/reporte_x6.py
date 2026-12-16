#!/usr/bin/env python3
"""X6: 2001 contra 5000 sin LLM en el escenario pequeno. Solo lee corridas terminadas.

Mann-Whitney bilateral EXACTO: se enumeran todas las reparticiones posibles de los datos (con rangos medios en los
empates), asi que no usa la aproximacion normal.
  python -m llm.exploratorias.reporte_x6 --base ..
"""
import argparse
import csv
import glob
import itertools
import json
import os
import statistics as st

from llm.exploratorias import evaluar_offline as eo

SALIDA = os.path.join(eo.REPO, "resultados_gemini", "x6")
FUENTES = (("X6", "x6_pequeno/corridas/gbase_pequeno_x6d*"), ("X0", "x0_2001/corridas/gbase_pequeno_x0d2001*"),
           ("lote Gemini, base", "lote_gemini/corridas/gbase_pequeno_ronda*"),
           ("lote Gemini, P1/P2 a 5000", "lote_gemini/corridas/p[12]_pequeno_*"))

RESUMEN_VMA = "x6_mediano/corridas/_x6_mediano/respaldo_csv/resumen_corridas.csv"


def leer(base):
    filas = []
    for origen, patron in FUENTES:
        for c in sorted(glob.glob(os.path.join(base, patron))):
            with open(c + "/configuracion.json", encoding="utf-8") as f:
                g = json.load(f)
            with open(c + "/resumen_plan.json", encoding="utf-8") as f:
                p = json.load(f)
            if g["deadline_cambios"]:                       # P2 con cambio en vivo: no es comparable
                print("excluida por cambio de deadline:", os.path.basename(c))
                continue
            assert (g["usar_plan_inicial_fijo"], g["metodo_rescheduling"], g["tope_negociacion_min"], g["git_sucio"],
                    g["git_commit"][:7]) == (False, "NINGUNO", None, False, "8015254"), c
            filas.append({"origen": origen, "corrida": os.path.basename(c), "deadline_ms": g["deadline_ms"],
                          "valida": p["corrida_valida"] and p["motivo_fin_negociacion"] == "negociacion_completa",
                          "solapes": p["solapes_total"], "toneladas": p["toneladas_descargadas_en_turno"],
                          "ciclos": p["ciclos_planificados_en_turno"],
                          "duracion_min": round(p["duracion_negociacion_inicial_ms"] / 6e4, 2),
                          "mensajes": p["mensajes_total"], "negociaciones": p["negociaciones_total"],
                          "advertencias": len(p["advertencias"])})
    # Bases de las rondas 1-3 (tds-marl-vm): se leen del resumen que trae el paquete de X6 del mediano
    with open(os.path.join(base, RESUMEN_VMA), encoding="utf-8") as f:
        for p in csv.DictReader(f):
            if not p["etiqueta"].startswith("gbase_pequeno_ronda"):
                continue
            assert (p["usar_plan_inicial_fijo"], p["metodo_rescheduling"], p["tope_negociacion_min"], p["git_sucio"],
                    p["git_commit"][:7]) == ("false", "NINGUNO", "", "false", "8015254"), p["etiqueta"]
            filas.append({"origen": "lote Gemini, base", "corrida": p["etiqueta"], "deadline_ms": int(p["deadline_ms"]),
                          "valida": p["corrida_valida"] == "true" and p["motivo_fin_negociacion"] == "negociacion_completa",
                          "solapes": int(p["solapes_total"]), "toneladas": round(float(p["toneladas_descargadas_en_turno"])),
                          "ciclos": int(p["ciclos_planificados_en_turno"]),
                          "duracion_min": round(int(p["duracion_negociacion_inicial_ms"]) / 6e4, 2),
                          "mensajes": int(p["mensajes_total"]), "negociaciones": int(p["negociaciones_total"]),
                          "advertencias": ""})      # ese resumen no trae las advertencias
    return filas


def mann_whitney(a, b):
    """(U de a, p bilateral exacto, probabilidad de que un valor de a supere a uno de b, contando empates como 1/2)."""
    todo = sorted(a + b)
    rango = {v: st.mean(i + 1 for i, x in enumerate(todo) if x == v) for v in set(todo)}
    r = [rango[v] for v in todo]
    n, m = len(a), len(b)
    u = sum(rango[v] for v in a) - n * (n + 1) / 2
    centro, casos, extremos = n * m / 2, 0, 0
    for idx in itertools.combinations(range(n + m), n):
        casos += 1
        extremos += abs(sum(r[i] for i in idx) - n * (n + 1) / 2 - centro) >= abs(u - centro) - 1e-9
    return u, extremos / casos, u / (n * m)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--base", required=True)
    filas = leer(p.parse_args().base)
    os.makedirs(SALIDA, exist_ok=True)
    with open(os.path.join(SALIDA, "x6_corridas.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    for f in sorted(filas, key=lambda f: (f["deadline_ms"], f["origen"] != "X6")):
        print("|".join(map(str, f.values())))
    resumen = []
    for nombre, origenes in (("solo X6", ("X6",)), ("X6 + X0 + bases", ("X6", "X0", "lote Gemini, base")),
                             ("todas (con P1/P2 a 5000)", tuple(o for o, _ in FUENTES))):
        g = {d: [f for f in filas if f["deadline_ms"] == d and f["origen"] in origenes] for d in (2001, 5000)}
        assert all(f["valida"] and f["solapes"] == 0 for d in g for f in g[d])
        t = {d: [f["toneladas"] for f in g[d]] for d in g}
        u, pv, a = mann_whitney(t[2001], t[5000])
        for d in g:
            m = [f["duracion_min"] for f in g[d]]
            resumen.append({"grupo": nombre, "deadline_ms": d, "n": len(m), "ton_mediana": st.median(t[d]),
                            "ton_min": min(t[d]), "ton_max": max(t[d]), "ton_media": round(st.mean(t[d])),
                            "min_mediana": round(st.median(m), 2), "min_min": min(m), "min_max": max(m),
                            "mensajes_mediana": st.median(f["mensajes"] for f in g[d]),
                            "U_2001": u, "p_exacto": round(pv, 4), "prob_2001_mayor": round(a, 3)})
    with open(os.path.join(SALIDA, "x6_resumen.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(resumen[0]))
        w.writeheader()
        w.writerows(resumen)
    print("|".join(resumen[0]))
    for f in resumen:
        print("|".join(map(str, f.values())))


if __name__ == "__main__":
    main()
