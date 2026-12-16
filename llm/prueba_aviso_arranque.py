#!/usr/bin/env python3
"""Prueba del aviso de "arranque" en la plantilla del prompt: v4 (vigente) contra v5 (con el aviso).

Encargo del usuario (llm/BITACORA.md, E30). Para cada corrida base, dos cortes del resumen:
  N     las primeras N negociaciones (N del disparador, opcion A, decidido en E29:
        pequeno 40, mediano 150, grande 400), como en vivo: motivo_fin_negociacion "en_curso"
        y bloque "plan" null. Es el mismo corte que usa comparar_modelos (resumir_corrida con
        fraccion = N / total), y se comprueba que el resumen vea exactamente N negociaciones.
  100   la corrida completa, como P1 (motivo "negociacion_completa"): el aviso de la v5 no aplica,
        asi que v4 y v5 deberian dar lo mismo (control).
Cada corte se pide con las dos plantillas, `repeticiones` veces, al mismo modelo (qwen3 por
defecto, temperatura 0, semilla 42, como E24).

Mide, por corrida y plantilla (mediana de las repeticiones): deadline recomendado en N y al 100 %,
la diferencia N - 100 y si en N sube respecto del vigente (5000). Compara v4 contra v5 por
escenario, revisa el control al 100 % y cuenta las justificaciones en N que mencionan el arranque
(por palabras clave: es aproximado; las justificaciones completas quedan en respuestas.csv).

NO mide si la recomendacion da un plan mejor: eso requiere correr JADE.

Salidas (en --salida, que debe estar vacia o no existir):
  respuestas.csv    una fila por llamada, con la justificacion completa
  por_corrida.csv   una fila por corrida y plantilla
  tabla.md          tablas por escenario, control al 100 %, menciones y ejemplos; si en la
                    carpeta hay un conclusion.md, va al comienzo
  parametros.json   modelo, cortes, repeticiones, version de las plantillas y de Ollama...
  registros/        registro completo de cada llamada (o --registros <carpeta>)

Uso (en Windows: python en vez de python3):
  python3 -m llm.prueba_aviso_arranque --corridas "<carpeta con base_*>" --salida resultados_llm/aviso_arranque
          --registros resultados_llm/registros_locales/aviso_arranque
  opciones: --modelo qwen3:4b-instruct-2507-q4_K_M  --repeticiones 3  --semilla 42  --num-ctx 4096
            --falso 6000 (ensayo sin Ollama)  --sin-costo
  rehacer tabla.md desde respuestas.csv (sin Ollama):
  python3 -m llm.prueba_aviso_arranque --analizar resultados_llm/aviso_arranque
"""
import argparse
import csv
import glob
import json
import os
import re
import statistics
import sys
import time

from llm import calibrar_disparador as cb
from llm import cliente_llm as cl
from llm import comparar_modelos as cm
from llm import resumen_logs as rl

MODELO = "qwen3:4b-instruct-2507-q4_K_M"
CORTES_N = {"pequeno": 40, "mediano": 150, "grande": 400}          # E29
PLANTILLAS = {"v4": cl.PLANTILLA, "v5": os.path.join(cl.DIR_PLANTILLAS, "historico", "prompt_deadline_v5.txt")}
CORTE_N, CORTE_100 = "N", "100"
ESCENARIOS = ("pequeno", "mediano", "grande")
NOMBRE_ESCENARIO = {"pequeno": "Pequeño", "mediano": "Mediano", "grande": "Grande"}
# Palabras que indican que la justificacion habla del arranque / del resumen parcial.
PATRON_ARRANQUE = re.compile(
    r"arranque|comienzo|al inicio|inicio de la corrida|primeras negociaciones|primeras|en[_ ]curso|parcial|"
    r"temprano|todavia|todavía|aun no|aún no|al final de la corrida|fase inicial", re.IGNORECASE)


# ── Preparacion ─────────────────────────────────────────────────────────────

def preparar(carpeta, cortes=None, patron="base_*"):
    """[{corrida, escenario, corte, n, total, deadline_ms, tope, resumen}], dos por corrida (N y 100)."""
    cortes = dict(CORTES_N if cortes is None else cortes)
    items = []
    for d in sorted(glob.glob(os.path.join(carpeta, patron))):
        if not os.path.isfile(os.path.join(d, "resumen_plan.json")):
            continue
        cfg = rl.leer_configuracion(d)
        escenario = cb.ESCENARIOS.get(cfg["escenario"]["archivo"], cfg["escenario"]["archivo"])
        if escenario not in cortes:
            raise ValueError("no hay N para el escenario %s (%s)" % (escenario, d))
        n = cortes[escenario]
        completo = rl.resumir_corrida(d)
        total = completo["cobertura"]["negociaciones_vistas"]
        if not 0 < n < total:
            raise ValueError("N = %d fuera de 1..%d en %s" % (n, total - 1, d))
        cortado = rl.resumir_corrida(d, fraccion=n / float(total))
        if cortado["cobertura"]["negociaciones_vistas"] != n or cortado["motivo_fin_negociacion"] != "en_curso":
            raise AssertionError("el corte de %s no vio exactamente %d negociaciones en curso" % (d, n))
        comunes = {"corrida": os.path.basename(d), "escenario": escenario, "total": total,
                   "deadline_ms": cfg["deadline_ms"], "tope": cfg.get("tope_negociacion_min")}
        items.append(dict(comunes, corte=CORTE_N, n=n, resumen=cortado))
        items.append(dict(comunes, corte=CORTE_100, n=total, resumen=completo))
    return items


# ── Ronda ───────────────────────────────────────────────────────────────────

def fila(r, item, plantilla, repeticion, primera):
    o = r.get("llm_ollama") or {}
    gpu = (r.get("llm_costo") or {}).get("gpu") or {}
    return {"plantilla": plantilla, "plantilla_version": r.get("llm_plantilla_version"),
            "corrida": item["corrida"], "escenario": item["escenario"], "corte": item["corte"],
            "n": item["n"], "total": item["total"], "deadline_vigente": item["deadline_ms"],
            "motivo_fin": item["resumen"]["motivo_fin_negociacion"], "repeticion": repeticion,
            "primera_llamada": primera, "recomendacion": r["llm_recomendacion"],
            "aplicado": r["llm_deadline_aplicado_ms"], "respaldo": r["llm_uso_respaldo"],
            "n_intentos": r["llm_n_intentos"], "valido_primer_intento": r["llm_intentos"][0]["error"] is None,
            "latencia_ms": r["llm_latencia_ms"], "tokens_prompt": o.get("tokens_prompt"),
            "tokens_generados": o.get("tokens_generados"), "energia_gpu_j": gpu.get("energia_j_estimada"),
            "justificacion": (r.get("llm_justificacion") or "").replace("\n", " ")}


def correr(clientes, items, repeticiones=3, al_avanzar=None):
    """clientes: {"v4": ClienteLLM, "v5": ClienteLLM}. Por plantilla, repeticiones por fuera (como E24)."""
    filas, total = [], len(clientes) * len(items) * repeticiones
    primera = True
    for plantilla, cliente in clientes.items():
        for rep in range(1, repeticiones + 1):
            for item in items:
                contexto = {"uso": "prueba_aviso_arranque", "plantilla": plantilla, "corrida": item["corrida"],
                            "escenario": item["escenario"], "corte": item["corte"], "n": item["n"],
                            "repeticion": rep, "primera_llamada": primera}
                r = cliente.recomendar(item["resumen"], item["deadline_ms"], contexto=contexto)
                filas.append(fila(r, item, plantilla, rep, primera))
                primera = False
                if al_avanzar is not None:
                    al_avanzar(len(filas), total, filas[-1])
    return filas


# ── Analisis ────────────────────────────────────────────────────────────────

def _entero(x):
    if x in (None, ""):
        return None
    return int(float(x))


def _mediana(v):
    v = [x for x in v if x is not None]
    if not v:
        return None
    m = statistics.median(v)
    return int(m) if float(m).is_integer() else m


def _extremo(funcion, v):
    v = [x for x in v if x is not None]
    return funcion(v) if v else None


def menciona_arranque(texto):
    return bool(PATRON_ARRANQUE.search(texto or ""))


def por_corrida(filas):
    """Una fila por (plantilla, corrida): mediana de las repeticiones en N y al 100 %, y derivados."""
    grupos = {}
    for f in filas:
        grupos.setdefault((f["plantilla"], f["corrida"]), []).append(f)
    salida = []
    for (plantilla, corrida), fs in sorted(grupos.items(), key=lambda kv: (kv[0][0], _orden(kv[1][0]), kv[0][1])):
        en_n = [_entero(f["recomendacion"]) for f in fs if f["corte"] == CORTE_N]
        al_100 = [_entero(f["recomendacion"]) for f in fs if f["corte"] == CORTE_100]
        vigente = _entero(fs[0]["deadline_vigente"])
        rn, r100 = _mediana(en_n), _mediana(al_100)
        salida.append({
            "plantilla": plantilla, "corrida": corrida, "escenario": fs[0]["escenario"],
            "n": next(_entero(f["n"]) for f in fs if f["corte"] == CORTE_N), "deadline_vigente": vigente,
            "rec_n": rn, "rec_100": r100,
            "dif_n_menos_100": None if rn is None or r100 is None else rn - r100,
            "sube_en_n": None if rn is None else rn > vigente,
            "estable_n": len(set(en_n)) == 1, "estable_100": len(set(al_100)) == 1,
            "valores_n": "/".join(str(x) for x in en_n), "valores_100": "/".join(str(x) for x in al_100),
            "menciones_arranque_n": sum(1 for f in fs if f["corte"] == CORTE_N and menciona_arranque(f["justificacion"])),
            "repeticiones_n": len(en_n)})
    return salida


def _orden(f):
    return ESCENARIOS.index(f["escenario"]) if f["escenario"] in ESCENARIOS else len(ESCENARIOS)


def por_escenario(corridas):
    """{(plantilla, escenario): resumen}: medianas entre corridas y cuantas suben en N."""
    out = {}
    for c in corridas:
        out.setdefault((c["plantilla"], c["escenario"]), []).append(c)
    res = {}
    for k, cs in out.items():
        res[k] = {"corridas": len(cs), "rec_n": _mediana([c["rec_n"] for c in cs]),
                  "rec_n_min": _extremo(min, [c["rec_n"] for c in cs]),
                  "rec_n_max": _extremo(max, [c["rec_n"] for c in cs]),
                  "rec_100": _mediana([c["rec_100"] for c in cs]),
                  "rec_100_min": _extremo(min, [c["rec_100"] for c in cs]),
                  "rec_100_max": _extremo(max, [c["rec_100"] for c in cs]),
                  "dif": _mediana([c["dif_n_menos_100"] for c in cs]),
                  "suben_n": sum(1 for c in cs if c["sube_en_n"]),
                  "menciones_n": sum(c["menciones_arranque_n"] for c in cs),
                  "llamadas_n": sum(c["repeticiones_n"] for c in cs)}
    return res


def control_100(filas):
    """Pares (corrida, repeticion) al 100 % en que v4 y v5 difieren: [(corrida, rep, v4, v5)]."""
    al_100 = {(f["plantilla"], f["corrida"], int(f["repeticion"])): _entero(f["recomendacion"])
              for f in filas if f["corte"] == CORTE_100}
    difieren, pares = [], 0
    for (p, corrida, rep), v in sorted(al_100.items()):
        if p != "v4" or ("v5", corrida, rep) not in al_100:
            continue
        pares += 1
        if al_100[("v5", corrida, rep)] != v:
            difieren.append((corrida, rep, v, al_100[("v5", corrida, rep)]))
    return pares, difieren


def ejemplos(filas, plantilla="v5", cuantos=4):
    """Justificaciones en N, distintas, repartidas entre escenarios (primero una por escenario)."""
    vistos, elegidos = set(), []
    candidatas = [f for f in filas if f["plantilla"] == plantilla and f["corte"] == CORTE_N]
    for ronda in range(2):
        for esc in ESCENARIOS:
            for f in candidatas:
                if f["escenario"] == esc and f["justificacion"] not in vistos:
                    vistos.add(f["justificacion"])
                    elegidos.append(f)
                    break
            if len(elegidos) >= cuantos:
                return elegidos
    return elegidos


# ── Salidas ─────────────────────────────────────────────────────────────────

def num(x):
    if x is None or x == "":
        return "—"
    if isinstance(x, float) and not x.is_integer():
        return ("%.1f" % x).replace(".", ",")
    s = "{:,}".format(int(x)).replace(",", ".")
    return s


def con_signo(x):
    if x is None:
        return "—"
    return ("+" if x > 0 else "") + num(x)


def tabla_md(filas, parametros, conclusion=None):
    corridas = por_corrida(filas)
    esc = por_escenario(corridas)
    pares, difieren = control_100(filas)
    plantillas = sorted({f["plantilla"] for f in filas})
    l = ["# Aviso de \"arranque\" en la plantilla: v4 contra v5", "",
         "Modelo %s, temperatura 0, semilla %s, %s repeticiones. Corte N = %s (pequeño / mediano / grande) "
         "con motivo \"en_curso\" y sin bloque `plan`, como lo vería P3; y corrida completa (100 %%), como P1. "
         "Valores: mediana de las repeticiones por corrida; entre corridas, mediana [mín.–máx.]. "
         "Deadline vigente: 5.000 ms. Generado por `llm/prueba_aviso_arranque.py` (bitácora E30)." % (
             parametros.get("modelo"), parametros.get("semilla"), parametros.get("repeticiones"),
             " / ".join(str(parametros.get("cortes_n", {}).get(e, "—")) for e in ESCENARIOS)), ""]
    if conclusion:
        l += [conclusion.strip(), ""]
    l += ["## Por escenario", "",
          "| Escenario | Plantilla | Recomendado en N | Recomendado al 100 % | N − 100 (mediana) | Corridas que suben en N | "
          "Justificaciones en N que mencionan el arranque |", "|---|---|---|---|---|---|---|"]
    for e in ESCENARIOS:
        for p in plantillas:
            r = esc.get((p, e))
            if not r:
                continue
            l.append("| %s | %s | %s [%s–%s] | %s [%s–%s] | %s | %d de %d | %d de %d |" % (
                NOMBRE_ESCENARIO[e], p, num(r["rec_n"]), num(r["rec_n_min"]), num(r["rec_n_max"]),
                num(r["rec_100"]), num(r["rec_100_min"]), num(r["rec_100_max"]), con_signo(r["dif"]),
                r["suben_n"], r["corridas"], r["menciones_n"], r["llamadas_n"]))
    l += ["", "## Control al 100 % (el aviso no aplica: v4 y v5 deberían dar lo mismo)", ""]
    if not pares:
        l.append("Sin pares v4/v5 al 100 %.")
    elif not difieren:
        l.append("Iguales en los %d pares (corrida, repetición)." % pares)
    else:
        l.append("**Difieren en %d de %d pares** (corrida, repetición):" % (len(difieren), pares))
        l.append("")
        l += ["| Corrida | Repetición | v4 | v5 |", "|---|---|---|---|"]
        l += ["| %s | %d | %s | %s |" % (c, rep, num(a), num(b)) for c, rep, a, b in difieren]
    l += ["", "## Por corrida", "",
          "| Corrida | Plantilla | En N | Al 100 % | N − 100 | Sube en N | Repeticiones iguales (N / 100) |",
          "|---|---|---|---|---|---|---|"]
    for c in sorted(corridas, key=lambda c: (ESCENARIOS.index(c["escenario"]) if c["escenario"] in ESCENARIOS else 9,
                                             c["corrida"], c["plantilla"])):
        l.append("| %s | %s | %s | %s | %s | %s | %s / %s |" % (
            c["corrida"], c["plantilla"], num(c["rec_n"]), num(c["rec_100"]), con_signo(c["dif_n_menos_100"]),
            "sí" if c["sube_en_n"] else "no", "sí" if c["estable_n"] else "no (%s)" % c["valores_n"],
            "sí" if c["estable_100"] else "no (%s)" % c["valores_100"]))
    l += ["", "## Justificaciones en N con v5 (ejemplos, texto completo del modelo)", ""]
    for f in ejemplos(filas):
        l.append("- **%s, N = %s, recomienda %s ms** (%s): %s" % (
            f["corrida"], f["n"], num(_entero(f["recomendacion"])),
            "menciona el arranque" if menciona_arranque(f["justificacion"]) else "no menciona el arranque",
            f["justificacion"]))
    l += ["", "\"Menciona el arranque\" se cuenta con palabras clave (`PATRON_ARRANQUE` del script): es aproximado. "
          "Las justificaciones completas están en `respuestas.csv`.", ""]
    return "\n".join(l)


COLUMNAS = ["plantilla", "plantilla_version", "corrida", "escenario", "corte", "n", "total", "deadline_vigente",
            "motivo_fin", "repeticion", "primera_llamada", "recomendacion", "aplicado", "respaldo", "n_intentos",
            "valido_primer_intento", "latencia_ms", "tokens_prompt", "tokens_generados", "energia_gpu_j",
            "justificacion"]
COLUMNAS_CORRIDA = ["plantilla", "corrida", "escenario", "n", "deadline_vigente", "rec_n", "rec_100",
                    "dif_n_menos_100", "sube_en_n", "estable_n", "estable_100", "valores_n", "valores_100",
                    "menciones_arranque_n", "repeticiones_n"]


def escribir_csv(ruta, filas, columnas):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


def leer_respuestas(carpeta):
    with open(os.path.join(carpeta, "respuestas.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def escribir_analisis(carpeta, filas, parametros):
    """por_corrida.csv y tabla.md (con conclusion.md al comienzo, si existe)."""
    escribir_csv(os.path.join(carpeta, "por_corrida.csv"), por_corrida(filas), COLUMNAS_CORRIDA)
    ruta_c = os.path.join(carpeta, "conclusion.md")
    conclusion = None
    if os.path.isfile(ruta_c):
        with open(ruta_c, encoding="utf-8") as f:
            conclusion = f.read()
    with open(os.path.join(carpeta, "tabla.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(tabla_md(filas, parametros, conclusion))


def escribir_salidas(carpeta, filas, parametros):
    os.makedirs(carpeta, exist_ok=True)
    escribir_csv(os.path.join(carpeta, "respuestas.csv"), filas, COLUMNAS)
    with open(os.path.join(carpeta, "parametros.json"), "w", encoding="utf-8") as f:
        json.dump(parametros, f, ensure_ascii=False, indent=2)
    escribir_analisis(carpeta, leer_respuestas(carpeta), parametros)


# ── Comando ─────────────────────────────────────────────────────────────────

def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Prueba del aviso de arranque: plantilla v4 contra v5.")
    p.add_argument("--corridas", default=os.environ.get("TDS_CORRIDAS"), help="carpeta con las corridas base_*")
    p.add_argument("--salida", help="carpeta de salida (vacia o nueva)")
    p.add_argument("--analizar", help="rehacer por_corrida.csv y tabla.md de esta carpeta, sin Ollama")
    p.add_argument("--modelo", default=MODELO)
    p.add_argument("--repeticiones", type=int, default=3)
    p.add_argument("--patron", default="base_*")
    p.add_argument("--url", default=cm.URL)
    p.add_argument("--num-ctx", type=int, default=cl.NUM_CTX)
    p.add_argument("--semilla", type=int, default=42)
    p.add_argument("--timeout", type=float, default=120.0)
    p.add_argument("--linea-base", type=float, default=1.0, help="segundos de GPU en reposo antes de cada llamada")
    p.add_argument("--sin-costo", action="store_true")
    p.add_argument("--falso", type=int, help="ensayo sin Ollama: LLM falso con este valor fijo")
    p.add_argument("--registros", help="carpeta para los registros completos (defecto: <salida>/registros)")
    a = p.parse_args(argv)
    if a.analizar:
        with open(os.path.join(a.analizar, "parametros.json"), encoding="utf-8") as f:
            parametros = json.load(f)
        escribir_analisis(a.analizar, leer_respuestas(a.analizar), parametros)
        print("tabla.md y por_corrida.csv rehechos en %s" % a.analizar)
        return 0
    if not a.corridas or not a.salida:
        p.error("faltan --corridas (o TDS_CORRIDAS) y --salida")
    if a.repeticiones < 1:
        p.error("--repeticiones debe ser >= 1")
    if os.path.isdir(a.salida) and os.listdir(a.salida):
        p.error("la carpeta de salida %s no esta vacia: usa otra" % a.salida)
    dir_registros = a.registros or os.path.join(a.salida, "registros")
    if os.path.isdir(dir_registros) and os.listdir(dir_registros):
        p.error("la carpeta de registros %s no esta vacia: usa otra" % dir_registros)
    for ruta in PLANTILLAS.values():
        if not os.path.isfile(ruta):
            p.error("falta la plantilla %s" % ruta)
    version = None
    if a.falso is None:
        try:
            version, faltan = cm.verificar_ollama(a.url, [a.modelo])
        except RuntimeError as e:
            p.error(str(e))
        if faltan:
            p.error("falta el modelo en Ollama: %s" % a.modelo)
    items = preparar(a.corridas, patron=a.patron)
    if not items:
        p.error("no hay corridas en %s con el patron %s" % (a.corridas, a.patron))
    os.makedirs(a.salida, exist_ok=True)
    os.makedirs(dir_registros, exist_ok=True)
    comunes = dict(techo_ms=cl.TECHO_MS, tope_negociacion_min=items[0]["tope"], timeout_s=a.timeout,
                   medir_costo=not a.sin_costo, linea_base_s=0 if a.sin_costo else a.linea_base)
    clientes = {}
    for nombre, ruta in PLANTILLAS.items():
        registro = os.path.join(dir_registros, "%s_%s.json" % (cm.nombre_archivo(
            a.modelo if a.falso is None else "falso"), nombre))
        if a.falso is not None:
            clientes[nombre] = cl.LLMFalso(valor=a.falso, nombre=a.modelo, ruta_registro=registro,
                                           plantilla=ruta, **comunes)
        else:
            clientes[nombre] = cl.ClienteOllama(a.modelo, url=a.url, semilla=a.semilla, num_ctx=a.num_ctx,
                                                ruta_registro=registro, plantilla=ruta, **comunes)
    parametros = {"modelo": a.modelo, "corridas": len({i["corrida"] for i in items}), "cortes_n": CORTES_N,
                  "repeticiones": a.repeticiones, "llamadas": len(items) * len(clientes) * a.repeticiones,
                  "num_ctx": a.num_ctx, "semilla": a.semilla, "temperatura": 0, "keep_alive": "5m",
                  "techo_ms": cl.TECHO_MS, "timeout_s": a.timeout, "medir_costo": not a.sin_costo,
                  "linea_base_s": a.linea_base, "ollama_version": version, "falso": a.falso,
                  "plantillas": {k: {"archivo": os.path.relpath(v, os.path.dirname(os.path.dirname(cl.DIR_PLANTILLAS))).replace("\\", "/"),
                                     "version": cl.leer_version_plantilla(v)} for k, v in PLANTILLAS.items()},
                  "resumen_version": rl.VERSION_RESUMEN, "registros": dir_registros,
                  "fecha": time.strftime("%Y-%m-%d %H:%M:%S")}
    if a.falso is None:
        sacados = cm.descargar_modelos_cargados(a.url)
        if sacados:
            print("descargados de memoria: %s" % ", ".join(sacados), flush=True)
    t0 = time.perf_counter()

    def avance(hechas, total, f):
        if hechas == 1 or hechas % 10 == 0 or hechas == total:
            print("%d/%d  %s %s %s: %s ms en %.0f ms (%.0f s en total)" % (
                hechas, total, f["plantilla"], f["corrida"], f["corte"], f["aplicado"], f["latencia_ms"],
                time.perf_counter() - t0), flush=True)
    filas = correr(clientes, items, a.repeticiones, al_avanzar=avance)
    parametros["duracion_s"] = round(time.perf_counter() - t0, 1)
    escribir_salidas(a.salida, filas, parametros)
    pares, difieren = control_100(filas)
    print("%d llamadas en %.0f s -> %s. Control al 100 %%: %d de %d pares difieren." % (
        len(filas), parametros["duracion_s"], a.salida, len(difieren), pares))
    return 0


if __name__ == "__main__":
    sys.exit(main())
