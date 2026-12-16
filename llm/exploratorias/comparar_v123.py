#!/usr/bin/env python3
"""X5b: compara las plantillas x1_v1, x1_v2 y x1_v3 con el corte de 40. Sin red.

Corridas de X5 (10: 2001, 5000 y 7000) y corridas nuevas (3: dos a 3000 y una a 4000).
Direccion correcta: igual que en evaluar_x1.py; a 4000, bajar; a 3000, bajar o mantener (criterio fijado antes de
llamar, porque 3000 dura casi lo mismo que 2001). Fuera de rango = incorrecta.
Trampa (leida a mano): cita "sin propuesta valida" y lo lee como falta de tiempo, subiendo el deadline.
  python -m llm.exploratorias.comparar_v123
"""
import collections
import csv
import json
import os

from llm.exploratorias import evaluar_offline as eo
from llm.exploratorias import evaluar_x1 as e1

R = os.path.join(eo.REPO, "resultados_gemini")
FUENTES = (("v1", "x1/evaluaciones", e1.TRAMPA), ("v2", "x5/evaluaciones", set()),
           ("v3", "x5b/v3", {4, 30, 33}),        # 31 es dudosa: lo cita y sube, pero no los relaciona
           ("v1", "x5b/nuevas_v1", set()), ("v2", "x5b/nuevas_v2", set()), ("v3", "x5b/nuevas_v3", set()))


def correcta(r):
    if r["deadline_real_ms"] == 3000:
        return not r["error"] and r["deadline_recomendado_ms"] <= 3000
    return e1.direccion_correcta(r)


def main():
    todo = []
    for v, ruta, trampa in FUENTES:
        with open(os.path.join(R, ruta + "_detalle.jsonl"), encoding="utf-8") as f:
            for i, r in enumerate(map(json.loads, f)):
                if str(r["corte"]) != "40":
                    continue
                r.update(v=v, trampa=i in trampa, datos=[])
                for e in json.loads(r["eventos_citados"] or "[]"):
                    ok = (e1.revisar_resumen if r["modo"] == "resumen" else e1.revisar_csv)(e["evidencia"], r["prompt"])
                    r["datos"].append("sin_dato" if not ok else "correcto" if all(ok) else "con_error")
                    if "x5b" in ruta and not (ok and all(ok)):
                        print("revisar %s #%d %s | %s" % (ruta, i, r["datos"][-1], e["evidencia"][:260]))
                todo.append(r)
    assert collections.Counter(r["v"] for r in todo) == {"v1": 78, "v2": 78, "v3": 78}
    filas = []
    for modo in eo.MODOS + ("ambos",):
        for v in ("v1", "v2", "v3"):
            g = [r for r in todo if r["v"] == v and modo in (r["modo"], "ambos")]
            f = {"modo": modo, "plantilla": v}
            for dl in (2001, 3000, 4000, 5000, 7000):
                h = [r for r in g if r["deadline_real_ms"] == dl]
                f["direccion_%d" % dl] = "%d/%d" % (sum(map(correcta, h)), len(h))
            for nombre, dls in (("x5", (2001, 5000, 7000)), ("nuevas", (3000, 4000))):
                h = [r for r in g if r["deadline_real_ms"] in dls]
                d = collections.Counter(x for r in h for x in r["datos"])
                f.update({nombre + "_direccion": "%d/%d (%s %%)" % (sum(map(correcta, h)), len(h),
                                                                     e1.pct(sum(map(correcta, h)), len(h))),
                          nombre + "_suben": sum(r["deadline_recomendado_ms"] > r["deadline_real_ms"] for r in h),
                          nombre + "_fuera_de_rango": sum(bool(r["error"]) for r in h),
                          nombre + "_trampa": sum(r["trampa"] for r in h),
                          nombre + "_datos": "%d/%d (error %d)" % (d["correcto"], sum(d.values()), d["con_error"]),
                          nombre + "_usd": round(sum(r["costo_usd_estimado"] for r in h), 4)})
            filas.append(f)
    with open(os.path.join(R, "x5b", "x5b_tabla.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    for k in filas[0]:
        print(k, *(f[k] for f in filas), sep=" | ")


if __name__ == "__main__":
    main()
