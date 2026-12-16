#!/usr/bin/env python3
"""X5: compara la plantilla x1_v1 (X1, solo el corte de 40) con x1_v2 (resultados_gemini/x5/). Sin red.

Usa las mismas medidas de evaluar_x1.py (datos citados, direccion y trampa leida a mano).
  python -m llm.exploratorias.comparar_x5
"""
import collections
import csv
import json
import os
import statistics as st

from llm.exploratorias import evaluar_offline as eo
from llm.exploratorias import evaluar_x1 as e1

CARPETA = os.path.join(eo.REPO, "resultados_gemini", "x5")
TRAMPA_V2 = set()                       # leidas las 60 respuestas: ninguna cae


def leer(ruta, trampa):
    with open(ruta, encoding="utf-8") as f:
        todo = [json.loads(x) for x in f]
    for i, r in enumerate(todo):
        r["trampa"], r["datos"] = i in trampa, []
        for e in json.loads(r["eventos_citados"] or "[]"):
            ok = (e1.revisar_resumen if r["modo"] == "resumen" else e1.revisar_csv)(e["evidencia"], r["prompt"])
            r["datos"].append("sin_dato" if not ok else "correcto" if all(ok) else "con_error")
            if "v2" in r["plantilla"] and not (ok and all(ok)):
                print("revisar #%d %s: %s | %s" % (i, r["modo"], r["datos"][-1], e["evidencia"]))
    return [r for r in todo if str(r["corte"]) == "40"]


def main():
    v1 = leer(e1.DETALLE, e1.TRAMPA)
    v2 = leer(os.path.join(CARPETA, "evaluaciones_detalle.jsonl"), TRAMPA_V2)
    assert len(v1) == len(v2) == 60
    clave = lambda r: (r["corrida"], r["modo"], r["repeticion"])
    assert sorted(map(clave, v1)) == sorted(map(clave, v2))
    filas = []
    for modo in eo.MODOS + ("ambos",):
        for nombre, todo in (("v1", v1), ("v2", v2)):
            g = [r for r in todo if modo in (r["modo"], "ambos")]
            d = collections.Counter(x for r in g for x in r["datos"])
            f = {"modo": modo, "plantilla": nombre,
                 "direccion": "%d/%d" % (sum(map(e1.direccion_correcta, g)), len(g)),
                 "pct_direccion": e1.pct(sum(map(e1.direccion_correcta, g)), len(g))}
            for dl in (2001, 5000, 7000):
                h = [r for r in g if r["deadline_real_ms"] == dl]
                f["direccion_%d" % dl] = "%d/%d" % (sum(map(e1.direccion_correcta, h)), len(h))
            f.update(eventos=sum(d.values()), datos_correctos="%d/%d" % (d["correcto"], sum(d.values())),
                     pct_datos_correctos=e1.pct(d["correcto"], sum(d.values())), datos_con_error=d["con_error"],
                     datos_sin_comprobar=d["sin_dato"], trampa=sum(r["trampa"] for r in g),
                     fuera_de_rango=sum(bool(r["error"]) for r in g),
                     suben_desde_5000=sum(r["deadline_real_ms"] == 5000 and r["deadline_recomendado_ms"] > 5000 for r in g),
                     latencia_mediana_s=round(st.median(r["latencia_ms"] for r in g) / 1000, 2),
                     tokens_entrada_media=round(st.mean(r["tokens_entrada"] for r in g)),
                     costo_usd=round(sum(r["costo_usd_estimado"] for r in g), 4))
            filas.append(f)
            for dl in (2001, 5000, 7000):
                print(modo, nombre, dl, sorted(r["deadline_recomendado_ms"] for r in g if r["deadline_real_ms"] == dl))
    with open(os.path.join(CARPETA, "x5_tabla.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    for k in filas[0]:
        print(k, *(f[k] for f in filas), sep=" | ")


if __name__ == "__main__":
    main()
