#!/usr/bin/env python3
"""X1: corre evaluar_offline.py sobre las 10 corridas x 2 modos x 4 cortes x 3 repeticiones (240 llamadas).

No simula nada: solo lee corridas terminadas. Un grupo = (corrida, modo, corte), con sus 3 repeticiones.
Se detiene si la API falla o si el gasto real mas la estimacion del grupo siguiente pasa de --tope-usd.
Se puede relanzar: salta los grupos completos. Un grupo a medias lo detiene (hay que revisarlo a mano).

  python -m llm.exploratorias.lote_x1 --base .. --limite-tokens 1048576
"""
import argparse
import collections
import csv
import os
import sys

from llm import cliente_llm as cl
from llm import resumen_logs as rl
from llm.exploratorias import evaluar_offline as eo

CORRIDAS = (
    "x0_2001/corridas/gbase_pequeno_x0d2001r1_c01_r01",
    "x0_2001/corridas/gbase_pequeno_x0d2001r2_c01_r01",
    "lote_gemini/corridas/gbase_pequeno_ronda4_c01_r01",
    "lote_gemini/corridas/gbase_pequeno_ronda5_c01_r01",
    "lote_gemini/corridas/p3_pequeno_ronda5_c01_rei_r01",
    "x0b_2001_mediano/corridas/gbase_mediano_x0bd2001r1_c01_r01",
    "x0b_2001_mediano/corridas/gbase_mediano_x0bd2001r2_c01_r01",
    "lote_gemini/corridas/gbase_mediano_ronda4_c01_r01",
    "lote_gemini/corridas/gbase_mediano_ronda5_c01_r01",
    "lote_gemini/corridas/p3_mediano_ronda5_c01_rei_r01",
)
CORTES = (20, 40, 80, eo.COMPLETA)
MODELO = "gemini-3.5-flash-lite"
REPETICIONES = 3


def hechas(salida):
    """(filas por grupo, gasto real acumulado)."""
    grupos, gasto = collections.Counter(), 0.0
    if os.path.exists(salida):
        with open(salida, encoding="utf-8", newline="") as f:
            for x in csv.DictReader(f):
                grupos[x["corrida"], x["modo"], x["corte"]] += 1
                gasto += float(x["costo_usd_estimado"] or 0)
    return grupos, gasto


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--base", required=True, help="carpeta con lote_gemini/, x0_2001/ y x0b_2001_mediano/")
    p.add_argument("--limite-tokens", type=int, required=True)
    p.add_argument("--tope-usd", type=float, default=3.0)
    p.add_argument("--salida", default=eo.SALIDA)
    p.add_argument("--plantilla", default=eo.PLANTILLA_X1)
    p.add_argument("--cortes", nargs="+", type=eo.tipo_corte, default=list(CORTES))
    p.add_argument("--corridas", nargs="+", default=list(CORRIDAS), help="carpetas relativas a --base")
    p.add_argument("--modos", nargs="+", choices=eo.MODOS, default=list(eo.MODOS))
    a = p.parse_args()
    for modo in a.modos:
        for corte in a.cortes:
            for c in a.corridas:
                carpeta = os.path.join(a.base, c)
                etiqueta = os.path.basename(c)
                grupos, gasto = hechas(a.salida)
                n = grupos[etiqueta, modo, str(corte)]
                if n == REPETICIONES:
                    continue
                if n:
                    print("DETENIDO: grupo a medias (%s, %s, %s): %d de %d" % (etiqueta, modo, corte, n, REPETICIONES))
                    return 1
                leida = rl.leer_corrida(carpeta)
                negs = eo.cortar(leida["negociaciones"], corte)
                prompt = eo.armar_prompt(a.plantilla, modo, leida["configuracion"]["deadline_ms"],
                                         eo.datos_de(carpeta, modo, leida, negs, corte))
                # cota alta de tokens: 1 por caracter util seria exagerado; lo medido es >= 1,2 caracteres por token
                estimado = REPETICIONES * cl.costo_gemini_usd(MODELO, int(len(prompt) / 1.2), 1000, 0)
                if gasto + estimado > a.tope_usd:
                    print("DETENIDO: gasto real USD %.4f + grupo siguiente USD %.4f (cota) > tope %.2f"
                          % (gasto, estimado, a.tope_usd))
                    return 5
                r = eo.main(["--corrida", carpeta, "--modo", modo, "--cortes", str(corte), "--modelo", MODELO,
                             "--repeticiones", str(REPETICIONES), "--salida", a.salida, "--plantilla", a.plantilla,
                             "--limite-tokens", str(a.limite_tokens)])
                if r not in (0, 4):                         # 4 = respuesta invalida: queda registrada y se sigue
                    print("DETENIDO: evaluar_offline devolvio %d" % r)
                    return r
    grupos, gasto = hechas(a.salida)
    print("LOTE COMPLETO: %d llamadas, gasto real USD %.4f" % (sum(grupos.values()), gasto))
    return 0


if __name__ == "__main__":
    sys.exit(main())
