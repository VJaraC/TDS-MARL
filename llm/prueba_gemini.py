#!/usr/bin/env python3
"""Prueba suelta del cliente Gemini (bitacora G0): unas pocas llamadas con resumenes REALES, sin JADE.

Usa los resumenes de resultados_llm/ejemplos_resumen/ (corridas base del PC, version_resumen 3, deadline 5000),
el prompt vigente (v4) y la misma validacion e intentos que los pipelines. Escribe el registro completo y
muestra respuesta, tokens, latencia y costo estimado de cada llamada.

  python -m llm.prueba_gemini --salida resultados_gemini/G0_prueba_llamadas [--modelo gemini-3.5-flash-lite]
"""
import argparse
import json
import os
import sys

from llm import cliente_llm as cl

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EJEMPLOS = ("base_pequeno_r01_25", "base_mediano_r01_25", "base_grande_r01_25", "base_pequeno_r01_completo")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--modelo", default="gemini-3.5-flash-lite")
    p.add_argument("--salida", required=True, help="carpeta donde queda llm_registro.json")
    p.add_argument("--ejemplos", nargs="+", default=list(EJEMPLOS))
    a = p.parse_args(argv)
    os.makedirs(a.salida, exist_ok=True)
    registro = os.path.join(a.salida, "llm_registro.json")
    if os.path.exists(registro):
        p.error("ya existe %s" % registro)
    cliente = cl.ClienteGemini(a.modelo, ruta_registro=registro, tope_negociacion_min=None)
    filas = []
    for nombre in a.ejemplos:
        with open(os.path.join(REPO, "resultados_llm", "ejemplos_resumen", nombre + ".json"), encoding="utf-8") as f:
            resumen = json.load(f)
        r = cliente.recomendar(resumen, resumen["deadline_ms"], contexto={"prueba": "G0", "resumen": nombre})
        filas.append({"resumen": nombre, "fecha_utc": r["llm_fecha_utc"], "modelo": r["llm_modelo"],
                      "model_version": r["llm_modelo_version_respuesta"], "deadline_ms": r["llm_recomendacion"],
                      "respaldo": r["llm_uso_respaldo"], "intentos": r["llm_n_intentos"],
                      "tokens_entrada": r["llm_tokens_prompt_total"], "tokens_salida": r["llm_tokens_generados_total"],
                      "tokens_thinking": r["llm_tokens_thinking_total"], "latencia_ms": r["llm_latencia_ms"],
                      "costo_usd": r["llm_costo_usd_estimado"], "justificacion": r["llm_justificacion"],
                      "avisos": r["llm_avisos"]})
        print(json.dumps(filas[-1], ensure_ascii=False), flush=True)
    with open(os.path.join(a.salida, "resumen_llamadas.json"), "w", encoding="utf-8") as f:
        json.dump(filas, f, ensure_ascii=False, indent=1)
    total = sum(x["costo_usd"] or 0 for x in filas)
    print("TOTAL %d llamadas, costo estimado USD %.6f" % (len(filas), total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
