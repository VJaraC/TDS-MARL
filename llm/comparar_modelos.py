#!/usr/bin/env python3
"""Compara modelos LLM candidatos sobre los resumenes de corridas ya hechas (eleccion del modelo).

Para cada modelo, cada corrida, cada corte (por defecto: completa, al 25 % y al 5 %) y cada
repeticion, pide una recomendacion de DEADLINE_MS con el cliente de siempre
(llm/cliente_llm.py) y guarda el registro completo de cada llamada. Mide lo que se puede
medir SIN los pipelines:

  robustez       % de respuestas validas al primer intento, reintentos, % de respaldo
  determinismo   % de (corrida, corte) en que todas las repeticiones dieron el mismo valor
  sensibilidad   cuantos valores distintos propone, su rango, la mediana por escenario y
                 por corte, y cuanto cambia entre la corrida completa y los cortes (un
                 modelo que responde siempre lo mismo no aporta)
  costo          latencia p50 y p95 (sin la primera llamada), carga en frio, tokens/s,
                 tokens del prompt, VRAM y energia de la GPU

NO mide si la recomendacion mejora el plan: eso requiere definir el objetivo del prompt y
correr los pipelines (ver llm/BITACORA.md).

Antes de cada modelo se descargan de la memoria los modelos que Ollama tenga cargados
(POST /api/generate con keep_alive 0), para que la VRAM medida sea solo la del modelo y la
primera llamada mida la carga en frio.

Salidas (en --salida, que debe estar vacia o no existir):
  respuestas.csv          una fila por llamada
  resumen_modelos.csv     una fila por modelo
  comparacion_tabla.md    lo mismo en tablas
  costo.csv               agregar_registros() de cliente_llm
  parametros.json         modelos, repeticiones, cortes, num_ctx, semilla, version de Ollama...
  registros/<modelo>.json el registro completo de cada llamada (prompt, respuesta cruda, costo);
                          con --registros <carpeta> van a esa carpeta (por ejemplo
                          resultados_llm/registros_locales/..., ignorada por git)

SONDA DE DEADLINE VIGENTE (--sonda-deadlines 3000,5000,8000)
  Solo para ver si el modelo repite o "ancla" el valor que le dan. Cada resumen se duplica
  con el deadline vigente cambiado en tres lugares: resumen["deadline_ms"],
  resumen["parametros_negociacion"]["deadline_ms"] y $deadline_actual del prompt. El resto del
  resumen NO cambia: las duraciones y pct_llega_deadline se calcularon con el deadline real de
  la corrida y el bloque "plan" es el de esa corrida, asi que los datos quedan INCONSISTENTES y
  la sonda no sirve para concluir nada sobre calidad. Escribe ademas sonda_tabla.md y marca
  "sonda" en parametros.json. Debe ir en su propia carpeta de salida, separada de la ronda
  principal.

Uso (en Windows: python en vez de python3):
  python3 -m llm.comparar_modelos --corridas "<carpeta con base_*>" --salida resultados_llm/comparacion_modelos
  opciones: --modelos qwen2.5:3b,llama3.2:3b  --repeticiones 3  --fracciones 1,0.25,0.05  --num-ctx 4096
            --semilla 42  --timeout 120  --linea-base 1.0  --sin-costo  --url http://localhost:11434
            --falso 6000   (ensayo sin Ollama, con el LLM falso)
            --registros <carpeta>   --sonda-deadlines 3000,5000,8000 (ver arriba)
"""
import argparse
import copy
import csv
import glob
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request

from llm import calibrar_disparador as cb
from llm import cliente_llm as cl
from llm import resumen_logs as rl

# Lista corta acordada (llm/BITACORA.md, E13). Nombres verificados en ollama.com el 2026-12-07.
MODELOS_CANDIDATOS = ("qwen2.5:3b", "llama3.2:3b", "qwen3:4b-instruct-2507-q4_K_M", "phi4-mini:3.8b")
URL = "http://localhost:11434"
# Cortes por defecto: la corrida completa (como P1), el 25 % y el 5 %. El 5 % se parece a lo que
# el LLM vera en P2/P3: las reglas calibradas se disparan entre el 0,7 % y el 7,5 % de la corrida
# (llm/BITACORA.md, E12 y E15).
FRACCIONES = (1.0, 0.25, 0.05)


def nombre_archivo(modelo):
    """'qwen2.5:3b' -> 'qwen2.5_3b' (para el nombre del registro)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", modelo)


def preparar_resumenes(carpeta, fracciones=FRACCIONES, patron="base_*"):
    """Resumenes de cada corrida y corte: [{corrida, escenario, fraccion, deadline_ms, tope, resumen}]."""
    items = []
    for d in sorted(glob.glob(os.path.join(carpeta, patron))):
        if not os.path.isfile(os.path.join(d, "resumen_plan.json")):
            continue
        cfg = rl.leer_configuracion(d)
        escenario = cb.ESCENARIOS.get(cfg["escenario"]["archivo"], cfg["escenario"]["archivo"])
        for f in fracciones:
            resumen = rl.resumir_corrida(d, fraccion=None if f >= 1 else f)
            items.append({"corrida": os.path.basename(d), "escenario": escenario, "fraccion": f,
                          "deadline_ms": cfg["deadline_ms"], "tope": cfg.get("tope_negociacion_min"),
                          "resumen": resumen, "sonda": False})
    return items


def aplicar_deadline_ficticio(item, deadline_ms):
    """Copia del item con el deadline vigente cambiado (sonda). No modifica el item original.

    Cambia resumen["deadline_ms"], resumen["parametros_negociacion"]["deadline_ms"] (si existe) y
    el deadline_ms del item (que va a $deadline_actual). Nada mas: el resto del resumen queda
    calculado con el deadline real de la corrida (inconsistente a proposito, ver el docstring).
    """
    nuevo = dict(item)
    resumen = copy.deepcopy(item["resumen"])
    resumen["deadline_ms"] = deadline_ms
    if isinstance(resumen.get("parametros_negociacion"), dict):
        resumen["parametros_negociacion"]["deadline_ms"] = deadline_ms
    nuevo.update(resumen=resumen, deadline_ms=deadline_ms, deadline_real_ms=item["deadline_ms"], sonda=True)
    return nuevo


def clasificar_sonda(valores):
    """{deadline_vigente: recomendacion} -> "fija", "relativa", "otra" o "con respaldo".

    fija: el mismo valor con cualquier deadline vigente; relativa: recomendacion - vigente
    constante (por ejemplo siempre vigente - 1000); otra: ninguna de las dos.
    """
    if not valores or any(v is None for v in valores.values()):
        return "con respaldo"
    if len(set(valores.values())) == 1:
        return "fija"
    if len({v - d for d, v in valores.items()}) == 1:
        return "relativa"
    return "otra"


def tabla_sonda(filas):
    """Markdown con el valor propuesto bajo cada deadline vigente y la clase (solo filas de la sonda)."""
    sonda = [f for f in filas if f.get("sonda")]
    deadlines = sorted({f["deadline_vigente"] for f in sonda})
    grupos = {}
    for f in sonda:
        if f["repeticion"] == 1:
            grupos.setdefault((f["modelo"], f["corrida"], f["fraccion"]), {})[f["deadline_vigente"]] = f["recomendacion"]
    lineas = ["# Sonda de deadline vigente", "",
              "SOLO para ver si el modelo repite o ancla el valor que le dan. El resumen es el de una corrida "
              "real de 5000 ms con el deadline vigente cambiado; el resto de los datos no cambia, asi que es "
              "inconsistente y no sirve para concluir nada sobre calidad.", "",
              "Clases: fija = mismo valor con cualquier deadline; relativa = recomendacion - vigente constante; "
              "otra = ninguna de las dos.", "",
              "| modelo | corrida | corte | " + " | ".join("vigente %d" % d for d in deadlines) + " | clase |",
              "|---|---|---|" + "---|" * len(deadlines) + "---|"]
    conteo = {}
    for (modelo, corrida, frac), vals in grupos.items():
        clase = clasificar_sonda(vals)
        conteo.setdefault(modelo, {}).setdefault(clase, 0)
        conteo[modelo][clase] += 1
        celdas = " | ".join(str(vals.get(d, "")) for d in deadlines)
        lineas.append("| %s | %s | %g | %s | %s |" % (modelo, corrida, frac, celdas, clase))
    lineas += ["", "Resumen por modelo:", ""]
    for modelo, c in conteo.items():
        lineas.append("- %s: %s" % (modelo, ", ".join("%s %d" % (k, v) for k, v in sorted(c.items()))))
    return "\n".join(lineas) + "\n"


def _http(url, metodo, ruta, cuerpo=None, timeout_s=10.0):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
    pedido = urllib.request.Request(url.rstrip("/") + ruta, data=datos, method=metodo,
                                    headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=timeout_s) as r:
        return json.loads(r.read().decode("utf-8"))


def verificar_ollama(url, modelos):
    """(version del servidor, modelos que faltan). Lanza RuntimeError si Ollama no responde."""
    try:
        version = _http(url, "GET", "/api/version").get("version")
        instalados = _http(url, "GET", "/api/tags").get("models") or []
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise RuntimeError("Ollama no responde en %s (%s). Inicia Ollama o revisa --url." % (url, e))
    nombres = set()
    for m in instalados:
        for k in ("name", "model"):
            if m.get(k):
                nombres.add(m[k])
    faltan = [m for m in modelos if m not in nombres and m + ":latest" not in nombres]
    return version, faltan


def descargar_modelos_cargados(url):
    """Saca de la memoria los modelos que Ollama tiene cargados (keep_alive 0). Devuelve sus nombres."""
    try:
        cargados = [m.get("name") or m.get("model") for m in (_http(url, "GET", "/api/ps").get("models") or [])]
    except (urllib.error.URLError, OSError, ValueError):
        return []
    hechos = []
    for m in cargados:
        try:
            _http(url, "POST", "/api/generate", {"model": m, "keep_alive": 0}, timeout_s=30.0)
            hechos.append(m)
        except (urllib.error.URLError, OSError, ValueError):
            pass
    return hechos


def fila_respuesta(r, item, repeticion, modelo, primera):
    intentos = r["llm_intentos"]
    o = r.get("llm_ollama") or {}
    gpu = (r.get("llm_costo") or {}).get("gpu") or {}
    vram_modelo = (r.get("llm_costo") or {}).get("vram_modelo_bytes")
    just = r.get("llm_justificacion") or ""
    return {"modelo": modelo, "corrida": item["corrida"], "escenario": item["escenario"],
            "fraccion": item["fraccion"], "deadline_vigente": item["deadline_ms"], "sonda": item.get("sonda", False),
            "repeticion": repeticion, "primera_llamada": primera,
            "recomendacion": r["llm_recomendacion"], "aplicado": r["llm_deadline_aplicado_ms"],
            "respaldo": r["llm_uso_respaldo"], "n_intentos": r["llm_n_intentos"],
            "valido_primer_intento": intentos[0]["error"] is None,
            "errores": ";".join(i["error"] for i in intentos if i["error"]),
            "latencia_ms": r["llm_latencia_ms"], "carga_ms": o.get("carga_ms"),
            "tokens_prompt": o.get("tokens_prompt"), "tokens_generados": o.get("tokens_generados"),
            "tokens_por_s": o.get("tokens_por_s"), "vram_max_mib": gpu.get("vram_max_mib"),
            "vram_modelo_mib": None if vram_modelo is None else round(vram_modelo / 1048576.0, 1),
            "energia_gpu_j": gpu.get("energia_j_estimada"),
            "justificacion": just.replace("\n", " ")[:300]}


def comparar(clientes, items, repeticiones=3, al_avanzar=None, antes_de_modelo=None):
    """Corre cada cliente sobre cada item, `repeticiones` veces. Devuelve las filas de respuestas.csv.

    clientes: {modelo: ClienteLLM}. Las repeticiones van por fuera (todos los items, luego otra
    vuelta), para que el mismo prompt no se repita seguido.
    """
    filas = []
    total = len(items) * repeticiones
    for modelo, cliente in clientes.items():
        if antes_de_modelo is not None:
            antes_de_modelo(modelo)
        primera, hechas = True, 0
        for rep in range(1, repeticiones + 1):
            for item in items:
                contexto = {"uso": "comparar_modelos", "modelo": modelo, "corrida": item["corrida"],
                            "escenario": item["escenario"], "fraccion": item["fraccion"],
                            "deadline_vigente": item["deadline_ms"], "sonda": item.get("sonda", False),
                            "repeticion": rep, "primera_llamada": primera}
                r = cliente.recomendar(item["resumen"], item["deadline_ms"], contexto=contexto)
                filas.append(fila_respuesta(r, item, rep, modelo, primera))
                primera = False
                hechas += 1
                if al_avanzar is not None:
                    al_avanzar(modelo, hechas, total, filas[-1])
    return filas


def _mediana(v):
    v = [x for x in v if isinstance(x, (int, float)) and not isinstance(x, bool)]
    return rl._num(round(statistics.median(v), 1)) if v else ""


def _p(v, q):
    v = [x for x in v if isinstance(x, (int, float)) and not isinstance(x, bool)]
    return rl._num(round(cl.percentil(v, q), 1)) if v else ""


def resumir_modelos(filas):
    """Una fila por modelo con robustez, determinismo, sensibilidad y costo."""
    salida = []
    for modelo in dict.fromkeys(f["modelo"] for f in filas):
        fs = [f for f in filas if f["modelo"] == modelo]
        n = len(fs)
        validas = [f["recomendacion"] for f in fs if f["recomendacion"] is not None]
        # Una "entrada" es (corrida, corte, deadline vigente); el deadline solo varia en la sonda.
        grupos = {}
        for f in fs:
            grupos.setdefault((f["corrida"], f["fraccion"], f.get("deadline_vigente")), []).append(f["recomendacion"])
        con_rep = [v for v in grupos.values() if len(v) >= 2]
        iguales = sum(1 for v in con_rep if len(set(v)) == 1)
        # cambio entre la corrida completa y la cortada, primera repeticion, cuando ambas son validas
        por = {(f["corrida"], f["fraccion"], f.get("deadline_vigente")): f["recomendacion"]
               for f in fs if f["repeticion"] == 1}
        cambios = []
        for (corrida, frac, dv), v in por.items():
            if frac >= 1:
                for (c2, f2, dv2), v2 in por.items():
                    if c2 == corrida and dv2 == dv and f2 < 1 and v is not None and v2 is not None:
                        cambios.append(abs(v - v2))
        calientes = [f for f in fs if not f["primera_llamada"]]
        fila = {"modelo": modelo, "llamadas": n,
                "pct_valido_primer_intento": round(100.0 * sum(f["valido_primer_intento"] for f in fs) / n, 1),
                "pct_respaldo": round(100.0 * sum(bool(f["respaldo"]) for f in fs) / n, 1),
                "reintentos_promedio": round(sum(f["n_intentos"] - 1 for f in fs) / float(n), 2),
                "pct_determinista": round(100.0 * iguales / len(con_rep), 1) if con_rep else "",
                "valores_distintos": len(set(validas)),
                "recomendacion_min": min(validas) if validas else "",
                "recomendacion_mediana": _mediana(validas),
                "recomendacion_max": max(validas) if validas else ""}
        for esc in cb.ORDEN_ESCENARIOS:
            fila["mediana_" + esc] = _mediana([f["recomendacion"] for f in fs if f["escenario"] == esc])
        for frac in sorted({f["fraccion"] for f in filas}, reverse=True):     # mismas columnas en todos los modelos
            fila["mediana_corte_%g" % frac] = _mediana([f["recomendacion"] for f in fs if f["fraccion"] == frac])
        fila.update({
            "cambio_completo_vs_corte_mediana": _mediana(cambios),
            "latencia_p50_ms": _p([f["latencia_ms"] for f in calientes], 50),
            "latencia_p95_ms": _p([f["latencia_ms"] for f in calientes], 95),
            "carga_en_frio_ms": next((f["carga_ms"] for f in fs
                                      if f["primera_llamada"] and f["carga_ms"] is not None), ""),
            "tokens_prompt_mediana": _mediana([f["tokens_prompt"] for f in fs]),
            "tokens_por_s_mediana": _mediana([f["tokens_por_s"] for f in calientes]),
            "vram_max_mib": max([f["vram_max_mib"] for f in fs if f["vram_max_mib"] is not None], default=""),
            "vram_modelo_mib": max([f["vram_modelo_mib"] for f in fs if f["vram_modelo_mib"] is not None],
                                   default=""),
            "energia_gpu_j_mediana": _mediana([f["energia_gpu_j"] for f in calientes]),
        })
        salida.append(fila)
    return salida


def tabla_markdown(resumen, parametros):
    def celdas(claves):
        filas = ["| modelo | " + " | ".join(t for _, t in claves) + " |",
                 "|---|" + "---|" * len(claves)]
        for r in resumen:
            filas.append("| %s | %s |" % (r["modelo"], " | ".join(str(r[k]) for k, _ in claves)))
        return filas
    lineas = ["# Comparacion de modelos LLM", "",
              "Modelos: %s. Corridas: %d, cortes: %s, repeticiones: %d. num_ctx %s, semilla %s, "
              "temperatura 0. Ollama %s." % (", ".join(parametros["modelos"]), parametros["corridas"],
                                              ", ".join(str(x) for x in parametros["fracciones"]),
                                              parametros["repeticiones"], parametros["num_ctx"],
                                              parametros["semilla"],
                                              parametros["ollama_version"] or "no aplica (LLM falso)"), "",
              "Esta tabla NO dice que modelo mejora el plan: solo si es viable, estable y cuanto cuesta.", "",
              "## Robustez y determinismo", ""]
    lineas += celdas([("pct_valido_primer_intento", "% valido 1er intento"), ("reintentos_promedio", "reintentos"),
                      ("pct_respaldo", "% respaldo"), ("pct_determinista", "% determinista")])
    lineas += ["", "## Sensibilidad (valores propuestos, ms)", ""]
    lineas += celdas([("valores_distintos", "distintos"), ("recomendacion_min", "min"),
                      ("recomendacion_mediana", "mediana"), ("recomendacion_max", "max"),
                      ("mediana_pequeno", "med. pequeno"), ("mediana_mediano", "med. mediano"),
                      ("mediana_grande", "med. grande"),
                      ("cambio_completo_vs_corte_mediana", "cambio completo vs cortes")])
    cortes = [k for k in (resumen[0] if resumen else {}) if k.startswith("mediana_corte_")]
    if cortes:
        lineas += ["", "Mediana de la recomendacion por corte (1 = corrida completa):", ""]
        lineas += celdas([(k, "corte " + k[len("mediana_corte_"):]) for k in cortes])
    lineas += ["", "## Costo", ""]
    lineas += celdas([("latencia_p50_ms", "latencia p50 ms"), ("latencia_p95_ms", "p95 ms"),
                      ("carga_en_frio_ms", "carga en frio ms"), ("tokens_prompt_mediana", "tokens prompt"),
                      ("tokens_por_s_mediana", "tokens/s"), ("vram_modelo_mib", "VRAM modelo MiB"),
                      ("vram_max_mib", "VRAM GPU max MiB"), ("energia_gpu_j_mediana", "energia J")])
    lineas += ["", "Latencia, tokens/s y energia excluyen la primera llamada de cada modelo (carga en frio). "
               "La energia es una estimacion de la GPU completa. % determinista: (corrida, corte) con todas "
               "las repeticiones iguales; un respaldo cuenta como un valor."]
    return "\n".join(lineas) + "\n"


COLUMNAS_RESPUESTAS = ["modelo", "corrida", "escenario", "fraccion", "deadline_vigente", "sonda", "repeticion",
                       "primera_llamada", "recomendacion",
                       "aplicado", "respaldo", "n_intentos", "valido_primer_intento", "errores", "latencia_ms",
                       "carga_ms", "tokens_prompt", "tokens_generados", "tokens_por_s", "vram_max_mib",
                       "vram_modelo_mib", "energia_gpu_j", "justificacion"]


def escribir_salidas(carpeta, filas, parametros, rutas_registro):
    resumen = resumir_modelos(filas)
    cb.escribir_csv(os.path.join(carpeta, "respuestas.csv"), COLUMNAS_RESPUESTAS, filas)
    if resumen:
        cb.escribir_csv(os.path.join(carpeta, "resumen_modelos.csv"), list(resumen[0]), resumen)
    with open(os.path.join(carpeta, "comparacion_tabla.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(tabla_markdown(resumen, parametros))
    with open(os.path.join(carpeta, "parametros.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(parametros, f, ensure_ascii=False, indent=1)
    if any(f.get("sonda") for f in filas):
        with open(os.path.join(carpeta, "sonda_tabla.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(tabla_sonda(filas))
    cl.agregar_registros([r for r in rutas_registro if os.path.exists(r)], os.path.join(carpeta, "costo.csv"))
    return resumen


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Compara modelos LLM sobre los resumenes de corridas hechas.")
    p.add_argument("--corridas", required=True, help="carpeta con las corridas (base_*)")
    p.add_argument("--salida", required=True, help="carpeta de salida (vacia o nueva)")
    p.add_argument("--modelos", default=",".join(MODELOS_CANDIDATOS), help="lista separada por comas")
    p.add_argument("--repeticiones", type=int, default=3)
    p.add_argument("--fracciones", default=",".join("%g" % f for f in FRACCIONES),
                   help="cortes: 1 = corrida completa (defecto 1,0.25,0.05)")
    p.add_argument("--patron", default="base_*")
    p.add_argument("--url", default=URL)
    p.add_argument("--num-ctx", type=int, default=cl.NUM_CTX)
    p.add_argument("--semilla", type=int, default=42)
    p.add_argument("--timeout", type=float, default=120.0)
    p.add_argument("--techo", type=int, default=cl.TECHO_MS)
    p.add_argument("--linea-base", type=float, default=1.0, help="segundos de GPU en reposo antes de cada llamada")
    p.add_argument("--sin-costo", action="store_true", help="no medir GPU ni procesos")
    p.add_argument("--falso", type=int, help="ensayo sin Ollama: LLM falso con este valor fijo")
    p.add_argument("--registros", help="carpeta para los registros completos (defecto: <salida>/registros)")
    p.add_argument("--sonda-deadlines", help="sonda de anclaje: deadlines vigentes ficticios, ej. 3000,5000,8000")
    a = p.parse_args(argv)
    modelos = [m.strip() for m in a.modelos.split(",") if m.strip()]
    fracciones = [float(x) for x in a.fracciones.split(",") if x.strip()]
    if a.repeticiones < 1 or not modelos or not fracciones or any(not 0 < f <= 1 for f in fracciones):
        p.error("revisa --modelos, --repeticiones y --fracciones (0 < f <= 1)")
    if os.path.isdir(a.salida) and os.listdir(a.salida):
        p.error("la carpeta de salida %s no esta vacia: usa otra" % a.salida)
    dir_registros = a.registros or os.path.join(a.salida, "registros")
    if os.path.isdir(dir_registros) and os.listdir(dir_registros):
        p.error("la carpeta de registros %s no esta vacia: usa otra" % dir_registros)
    sonda = None
    if a.sonda_deadlines:
        try:
            sonda = [int(x) for x in a.sonda_deadlines.split(",") if x.strip()]
        except ValueError:
            p.error("--sonda-deadlines debe ser una lista de enteros, ej. 3000,5000,8000")
        if not sonda or any(not cl.MINIMO_MS <= d <= a.techo for d in sonda):
            p.error("--sonda-deadlines: cada valor debe estar entre %d y %d" % (cl.MINIMO_MS, a.techo))
    version = None
    if a.falso is None:
        try:
            version, faltan = verificar_ollama(a.url, modelos)
        except RuntimeError as e:
            p.error(str(e))
        if faltan:
            p.error("faltan modelos en Ollama: %s. Descargalos con: %s" % (
                ", ".join(faltan), " ; ".join("ollama pull " + m for m in faltan)))
    items = preparar_resumenes(a.corridas, fracciones, a.patron)
    if not items:
        p.error("no hay corridas en %s con el patron %s" % (a.corridas, a.patron))
    if sonda:
        items = [aplicar_deadline_ficticio(i, d) for i in items for d in sonda]
    os.makedirs(a.salida, exist_ok=True)
    os.makedirs(dir_registros, exist_ok=True)
    tope = items[0]["tope"]
    comunes = dict(techo_ms=a.techo, tope_negociacion_min=tope, timeout_s=a.timeout,
                   medir_costo=not a.sin_costo, linea_base_s=0 if a.sin_costo else a.linea_base)
    clientes, rutas = {}, []
    for m in modelos:
        ruta = os.path.join(dir_registros, nombre_archivo(m if a.falso is None else "falso_" + m) + ".json")
        rutas.append(ruta)
        if a.falso is not None:
            clientes[m] = cl.LLMFalso(valor=a.falso, nombre=m, ruta_registro=ruta, **comunes)
        else:
            clientes[m] = cl.ClienteOllama(m, url=a.url, semilla=a.semilla, num_ctx=a.num_ctx,
                                           ruta_registro=ruta, **comunes)
    parametros = {"modelos": modelos, "corridas": len({i["corrida"] for i in items}), "fracciones": fracciones,
                  "repeticiones": a.repeticiones, "num_ctx": a.num_ctx, "semilla": a.semilla, "temperatura": 0,
                  "keep_alive": "5m", "techo_ms": a.techo, "timeout_s": a.timeout, "linea_base_s": a.linea_base,
                  "medir_costo": not a.sin_costo, "ollama_version": version, "falso": a.falso,
                  "plantilla_version": cl.leer_version_plantilla(cl.PLANTILLA),
                  "resumen_version": rl.VERSION_RESUMEN, "registros": dir_registros,
                  "sonda": None if not sonda else {
                      "deadlines_vigentes": sonda,
                      "nota": "solo para ver anclaje; resumen real con el deadline vigente cambiado (inconsistente)"},
                  "fecha": time.strftime("%Y-%m-%d %H:%M:%S")}
    t0 = time.perf_counter()

    def avance(modelo, hechas, total, fila):
        if hechas == 1 or hechas % 10 == 0 or hechas == total:
            print("[%s] %d/%d  ultima: %s ms en %.0f ms (%.0f s en total)" % (
                modelo, hechas, total, fila["aplicado"], fila["latencia_ms"], time.perf_counter() - t0), flush=True)

    def antes(modelo):
        if a.falso is None:
            sacados = descargar_modelos_cargados(a.url)
            if sacados:
                print("descargados de memoria: %s" % ", ".join(sacados), flush=True)
    filas = comparar(clientes, items, a.repeticiones, al_avanzar=avance, antes_de_modelo=antes)
    resumen = escribir_salidas(a.salida, filas, parametros, rutas)
    print("%d llamadas en %.0f s -> %s" % (len(filas), time.perf_counter() - t0, a.salida))
    for r in resumen:
        print("  %-32s valido 1er intento %s %%, respaldo %s %%, determinista %s %%, latencia p50 %s ms" % (
            r["modelo"], r["pct_valido_primer_intento"], r["pct_respaldo"], r["pct_determinista"],
            r["latencia_p50_ms"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
