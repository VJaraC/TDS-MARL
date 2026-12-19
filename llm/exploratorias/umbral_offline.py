"""Offline: que UMBRAL_CONFIRMACION_MS recomienda Gemini sobre corridas que ya existen (rama llm-umbral, 19-12).

No corre Java: solo resume cada corrida (llm/resumen_logs.py, el mismo resumen de P1) y le pide el umbral a Gemini
con la plantilla de P1U (llm/plantillas/prompt_umbral.txt), varias semillas por corrida. Sirve para ver que valor
elige, si cambia entre semillas y que justifica, antes de gastar VM en vivo. NO mide el efecto en las toneladas.

El umbral y el deadline que van en el prompt salen de configuracion.json de cada corrida (umbral_confirmacion_ms,
deadline_ms). Se recomienda usar corridas con el umbral por defecto (60000).

Uso (con credenciales de Gemini: VM o PC con ADC y GOOGLE_CLOUD_PROJECT):
  python -m llm.exploratorias.umbral_offline corridas/<corrida1> corridas/<corrida2> ... \\
         --salida corridas/_umbral_offline/<nombre> --semillas 1 2 3
  ... --falso 30000      LLM falso que responde 30000 (prueba sin Gemini, sin costo)

Salida: <salida>/llamadas.csv (una fila por corrida y semilla), <salida>/llm_registro.json (todo: prompt, respuestas
crudas, tokens, costo) y <salida>/resumen_<corrida>.json (lo que vio el modelo).
"""
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from llm import cliente_llm as cl  # noqa: E402
from llm import pipeline_p1_umbral as pu  # noqa: E402
from llm import pipelines as pl  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402

MODELO = "gemini-3.5-flash-lite"     # el de la linea (llm/lotes/lote_gemini.py)
COLUMNAS = ["corrida", "semilla", "deadline_ms", "umbral_vigente_ms", "pct_disconfirm", "toneladas_corrida",
            "recomendado", "aplicado", "uso_respaldo", "n_intentos", "latencia_ms", "costo_usd", "justificacion"]


def cliente(semilla, ruta_registro, falso=None, modelo=None):
    comunes = dict(techo_ms=pu.TECHO_UMBRAL_MS, minimo_ms=pu.MINIMO_UMBRAL_MS, clave=cl.CLAVE_UMBRAL,
                   tope_negociacion_min=None, ruta_registro=ruta_registro, medir_costo=False,
                   plantilla=str(Path(pl.REPO) / pu.PLANTILLA_UMBRAL))
    if falso is not None:
        return cl.LLMFalso(valor=falso, linea_base_s=0, **comunes)
    return cl.ClienteGemini(modelo or MODELO, thinking_level=cl.GEMINI_THINKING_LEVEL, semilla=semilla,
                            ubicacion=cl.GEMINI_UBICACION, **comunes)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("corridas", nargs="+", help="carpetas de corridas (con configuracion.json y registros)")
    p.add_argument("--salida", required=True)
    p.add_argument("--semillas", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--falso", type=int, help="LLM falso con este valor (sin Gemini)")
    p.add_argument("--modelo", help="modelo de Gemini (defecto el de la linea: gemini-3.5-flash-lite)")
    a = p.parse_args(argv)
    sal = Path(a.salida)
    if sal.exists() and any(sal.iterdir()):
        print("ERROR: %s ya existe y no esta vacia" % sal, file=sys.stderr)
        return 2
    sal.mkdir(parents=True, exist_ok=True)
    registro = str(sal / "llm_registro.json")
    filas = []
    for carpeta in a.corridas:
        carpeta = Path(carpeta)
        cfg = pl.leer_json(carpeta / "configuracion.json") or {}
        u, d = cfg.get("umbral_confirmacion_ms"), cfg.get("deadline_ms")
        if not isinstance(u, int) or not isinstance(d, int):
            print("ERROR: %s sin umbral_confirmacion_ms o deadline_ms en configuracion.json" % carpeta, file=sys.stderr)
            return 2
        resumen = rl.resumir_corrida(str(carpeta))
        pl.escribir_json(sal / ("resumen_%s.json" % carpeta.name), resumen)
        plan = pl.datos_plan(str(carpeta)) or {}
        for s in a.semillas:
            c = cliente(s, registro, a.falso, a.modelo)
            r = c.recomendar(resumen, u, contexto={"offline": True, "corrida": carpeta.name, "semilla": s},
                             variables={"umbral_actual": u, "deadline_fijo": d})
            filas.append({"corrida": carpeta.name, "semilla": s, "deadline_ms": d, "umbral_vigente_ms": u,
                          "pct_disconfirm": (resumen.get("totales") or {}).get("pct_disconfirm"),
                          "toneladas_corrida": plan.get("toneladas_descargadas_en_turno"),
                          "recomendado": r["llm_recomendacion"], "aplicado": r["llm_deadline_aplicado_ms"],
                          "uso_respaldo": r["llm_uso_respaldo"], "n_intentos": r["llm_n_intentos"],
                          "latencia_ms": r["llm_latencia_ms"], "costo_usd": r.get("llm_costo_usd_estimado"),
                          "justificacion": r["llm_justificacion"]})
            print("%s semilla %d -> %s%s" % (carpeta.name, s, r["llm_deadline_aplicado_ms"],
                                             " (RESPALDO)" if r["llm_uso_respaldo"] else ""), flush=True)
    with open(sal / "llamadas.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    vals = [f["aplicado"] for f in filas if not f["uso_respaldo"]]
    costo = sum(f["costo_usd"] or 0 for f in filas)
    print("Listo: %d llamadas, %d sin respaldo; umbral min %s, mediana %s, max %s; costo USD %.4f. %s"
          % (len(filas), len(vals), min(vals) if vals else None, statistics.median(vals) if vals else None,
             max(vals) if vals else None, costo, sal / "llamadas.csv"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
