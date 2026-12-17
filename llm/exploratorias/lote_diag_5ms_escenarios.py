#!/usr/bin/env python3
"""diag_5ms_tiempo_respuesta_flashlite en el mediano y el grande (Fase 3, 17-12, pedido de Vito).

Replica la segunda pasada de diag_5ms (llm/exploratorias/lote_x8b.py) cambiando SOLO el escenario: mismo prompt
(cliente_llm.PLANTILLA_FINAL), modo resumen (version 4, con respuestas_camiones), corte 40 (decision de Vito,
17-12: el corte respaldado por X1, X5 y X5b; en el grande 40 es una fraccion menor de la corrida, se anota como
limitacion), las mismas repeticiones por corrida y el mismo rango [1, 15000]. Las corridas se pasan por linea de
comandos, relativas a --base: las de 5 ms (base_5ms_mediano, base_5ms_grande) y los controles a 2001.

  python -m llm.exploratorias.lote_diag_5ms_escenarios --base <carpeta> --ver <corrida> [<corrida> ...]
  python -m llm.exploratorias.lote_diag_5ms_escenarios --base <carpeta> <corrida> [<corrida> ...]   tope USD 0,50
"""
import argparse
import os
import re
import sys

from llm import cliente_llm as cl
from llm import resumen_logs as rl
from llm.exploratorias import evaluar_offline as eo
from llm.exploratorias import lote_x1

PLANTILLA = cl.PLANTILLA_FINAL
MODO = "resumen"
CORTE = 40
SALIDA = os.path.join(eo.REPO, "resultados_gemini", "diag_5ms_escenarios", "evaluaciones.csv")


def ver(base, corridas):
    for c in corridas:
        carpeta = os.path.join(base, c)
        leida = rl.leer_corrida(carpeta)
        d = eo.leer_reales(carpeta)["deadline_real_ms"]
        p = eo.armar_prompt(PLANTILLA, MODO, d,
                            eo.datos_de(carpeta, MODO, leida, eo.cortar(leida["negociaciones"], CORTE), CORTE))
        print("%s deadline %d: %d caracteres; '2001' %d veces, '2000' %d, respuestas_camiones: %s"
              % (os.path.basename(c), d, len(p), len(re.findall(r"\b2001\b", p)), len(re.findall(r"\b2000\b", p)),
                 "respuestas_camiones" in p))
    return 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--base", required=True, help="carpeta que contiene las corridas")
    a.add_argument("--ver", action="store_true", help="solo arma los prompts, sin red")
    a.add_argument("corridas", nargs="+", help="carpetas de corridas, relativas a --base")
    x = a.parse_args(argv)
    if x.ver:
        return ver(x.base, x.corridas)
    sys.argv = ["lote_diag_5ms_escenarios", "--base", x.base, "--limite-tokens", "1048576", "--tope-usd", "0.50",
                "--salida", SALIDA, "--plantilla", PLANTILLA, "--modos", MODO, "--cortes", str(CORTE),
                "--corridas"] + x.corridas
    return lote_x1.main()


if __name__ == "__main__":
    sys.exit(main())
