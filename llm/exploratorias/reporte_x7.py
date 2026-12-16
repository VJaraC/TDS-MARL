"""X7 (5 ms, pequeno): cuanto tardan en llegar las respuestas a la pala y que deja el resumen de P1. Solo lee.
  python -X utf8 -m llm.exploratorias.reporte_x7       (desde la raiz del repo; corridas en ..)
Las horas de messages.csv estan en UTC (VM) e inicioNegociacion en epoch ms."""
import csv
import datetime as dt
import glob
import json
import os
import statistics as st

from llm import resumen_logs as rl

csv.field_size_limit(10 ** 9)
CORRIDAS = ["../x7_5ms/corridas/gbase_pequeno_x7d5r%d_c01_r01" % i for i in (1, 2)] + [
    "../x6_pequeno/corridas/gbase_pequeno_x6d2001r%d_c01_r01" % i for i in range(1, 6)]


def leer(d, sufijo):
    with open(glob.glob(d + "/registros_negociacion/*" + sufijo)[0], encoding="utf-8") as f:
        return list(csv.DictReader(f, skipinitialspace=True))


for d in CORRIDAS:
    n = leer(d, "negotiations.csv")
    ini = {r["conversationId"].strip(): int(r["inicioNegociacion"]) for r in n}
    todas, primera, tipo = [], {}, {"PROPOSE": 0, "REFUSE": 0}
    for r in leer(d, "messages.csv"):
        c = (r["conversationId"] or "").strip()
        if c in ini and r["agentAction"] == "RECEIVE" and r["agent"].startswith("PA") and r["performative"] in tipo:
            t = dt.datetime.fromisoformat(r["timestamp"].strip()).replace(tzinfo=dt.timezone.utc).timestamp() * 1000 - ini[c]
            tipo[r["performative"]] += 1
            todas.append(t)
            primera[c] = min(primera.get(c, 1e12), t)
    todas.sort()
    print(os.path.basename(d), "negociaciones", len(n), "| enviadas por camiones", tipo,
          "| contadas en negotiations.csv", sum(int(r["proposesRecibidas"]) for r in n), sum(int(r["refusesRecibidas"]) for r in n),
          "| respuesta ms: min %d mediana %d p95 %d max %d" % (todas[0], st.median(todas), todas[int(len(todas) * .95)], todas[-1]),
          "| primera de cada negociacion: mediana %d" % st.median(primera.values()))
    if "x7" in d:
        with open("resultados_gemini/x7/resumen_%s.json" % os.path.basename(d), "w", encoding="utf-8") as f:
            json.dump(rl.resumir_corrida(d), f, ensure_ascii=False, indent=1)
