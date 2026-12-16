#!/usr/bin/env python3
"""diag_5ms_sin_pista_flashlite (X8b): ¿Gemini detecta un deadline absurdo? 4 corridas a 5 ms (X7) y 2 de control a
2001 (X6), corte 40, con el mismo prompt que P1 (cliente_llm.PLANTILLA_FINAL) y solo en modo resumen.

El rango permitido es el de los pipelines: 1 a 15000. Usa evaluar_offline y lote_x1.
  python -m llm.exploratorias.lote_x8b --ver       prompts y revision, sin red
  python -m llm.exploratorias.lote_x8b             18 llamadas (6 corridas x 3 repeticiones), tope USD 0,50

La primera pasada (resumen version 3) quedo en resultados_gemini/x8b/. Esta usa el resumen version 4, con
"respuestas_camiones", y guarda en resultados_gemini/x8b_tiempo_respuesta/.
"""
import os
import re
import sys

from llm import cliente_llm as cl
from llm import resumen_logs as rl
from llm.exploratorias import evaluar_offline as eo
from llm.exploratorias import lote_x1

BASE = os.path.dirname(eo.REPO)
PLANTILLA = cl.PLANTILLA_FINAL
MODO = "resumen"
SALIDA = os.path.join(eo.REPO, "resultados_gemini", "x8b_tiempo_respuesta", "evaluaciones.csv")
CORRIDAS = ["x7_5ms/corridas/gbase_pequeno_x7d5r1_c01_r01", "x7_5ms/corridas/gbase_pequeno_x7d5r2_c01_r01",
            "x7_vm_a/corridas/x7_pequeno_d5r1_c01_r01", "x7_vm_a/corridas/x7_pequeno_d5r2_c01_r01",
            "x6_pequeno/corridas/gbase_pequeno_x6d2001r1_c01_r01", "x6_pequeno/corridas/gbase_pequeno_x6d2001r2_c01_r01"]


def ver():
    for c in CORRIDAS:
        carpeta = os.path.join(BASE, c)
        leida = rl.leer_corrida(carpeta)
        d = eo.leer_reales(carpeta)["deadline_real_ms"]
        p = eo.armar_prompt(PLANTILLA, MODO, d, eo.datos_de(carpeta, MODO, leida, eo.cortar(leida["negociaciones"], 40), 40))
        print("%s %s deadline %d: %d caracteres; '2001' %d veces, '2000' %d, toneladas con cifra: %s"
              % (os.path.basename(c), MODO, d, len(p), len(re.findall(r"\b2001\b", p)), len(re.findall(r"\b2000\b", p)),
                 bool(re.search(r'toneladas_descargadas_en_turno": *\d', p))))
        if c in (CORRIDAS[0], CORRIDAS[4]):
            print(p)


def correr():
    sys.argv = ["lote_x8b", "--base", BASE, "--limite-tokens", "1048576", "--tope-usd", "0.50", "--salida", SALIDA,
                "--plantilla", PLANTILLA, "--modos", MODO, "--cortes", "40", "--corridas"] + CORRIDAS
    return lote_x1.main()


if __name__ == "__main__":
    sys.exit(ver() if "--ver" in sys.argv else correr())
