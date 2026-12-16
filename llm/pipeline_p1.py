"""Pipeline P1: corrida inicial -> resumen -> el LLM recomienda DEADLINE_MS -> segunda corrida -> comparar.

Por caso (repeticion), siempre con corridas NUEVAS (no reutiliza las corridas base):
  1. corrida inicial con el deadline vigente (deadline_inicial, defecto 5000), SIN tope de la
     negociacion inicial (tope_negociacion_min null) y con USAR_PLAN_INICIAL_FIJO = false
     (fijo en Java; se verifica en configuracion.json);
  2. resumen de la corrida con la plantilla vigente (llm/resumen_logs.py);
  3. el LLM recomienda (llm/cliente_llm.py): entero en [1, techo_ms]; si los intentos
     fallan, respaldo = se mantiene el deadline inicial (5000 si es menor que 2001), y queda registrado;
  4. segunda corrida con el deadline aplicado;
  5. comparacion: toneladas_descargadas_en_turno (principal); validez = corrida_valida,
     0 solapes por pala y toneladas > 0.

Salida: corridas/_p1/<nombre>_<fecha_hora>/
  p1_config.json          configuracion completa (con defectos) e inicio
  caso_cNN/caso.json      todo el caso: corridas, verificacion de configuracion.json, resumen,
                          precalentamiento, resultado del LLM (prompt, respuestas crudas,
                          recomendacion, respaldo, latencia), comparacion y categoria
  caso_cNN/resumen.json   el resumen que vio el LLM
  caso_cNN/jade_ini/, jade_llm/   registro de correr_lote de cada corrida (lote.json, logs)
  llm_registro.json       todas las llamadas al LLM (formato de cliente_llm.Registro)
  p1_casos.csv            una fila por caso
  p1_tabla.md             comparacion principal y, aparte, los casos excluidos
Las corridas quedan en corridas/p1_<escenario>_<nombre>_cNN_ini_r01/ y ..._llm_r01/.

Categorias (solo "principal" entra en la comparacion principal):
  principal                  las dos corridas validas y configuracion verificada
  respaldo_no_llm            el LLM fallo los intentos y el respaldo cambio el deadline (vigente menor
                             que 2001 -> 5000): no cuenta como acierto del LLM
  inicial_no_valida          la corrida inicial no es valida (NO VALIDA, con solapes o plan vacio): se
                             sigue si seguir_si_inicial_no_valida = true, pero se excluye y
                             se informa aparte
  inicial_fallida            la corrida inicial no dejo resumen_plan.json (no se llama al LLM)
  llm_no_valida              la corrida con el deadline del LLM no es valida
  llm_fallida                la corrida con el deadline del LLM no dejo resumen_plan.json
  omitida_igual              omitir_si_igual = true y el deadline aplicado = el inicial
  configuracion_no_verificada   configuracion.json no muestra lo pedido (ver verificacion)

Retomar: python -m llm.pipeline_p1 --retomar corridas/_p1/<carpeta>. Los casos terminados se
saltan; una corrida cuya carpeta ya existe se toma tal cual; si el LLM ya respondio en ese
caso, se usa esa respuesta (no se vuelve a llamar). Detener despues del caso en curso: crear
el archivo DETENER en la carpeta de P1.

Uso:
  python -m llm.pipeline_p1 --escenario pequeno --deadline 5000 --repeticiones 1 --nombre prueba
  python -m llm.pipeline_p1 --config p1.json            (claves: ver DEFECTOS)
  python -m llm.pipeline_p1 --escenario pequeno --simular   (muestra que haria, sin ejecutar)
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm import cliente_llm as cl  # noqa: E402
from llm import comparar_modelos as cm  # noqa: E402
from llm import pipelines as pl  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402

VERSION_P1 = 1
MODELO_POR_DEFECTO = "qwen3:4b-instruct-2507-q4_K_M"
DEFECTOS = {
    "escenario": None,                    # obligatorio: pequeno, mediano, grande o un .owl
    "deadline_inicial": 5000,             # ms
    "repeticiones": 1,
    "nombre": "prueba",
    "salida": None,                       # None = corridas/_p1
    "modelo": MODELO_POR_DEFECTO,
    "url": "http://127.0.0.1:11434",
    "semilla": 42,
    "temperatura": 0,
    "keep_alive": "5m",
    "num_ctx": cl.NUM_CTX,
    "techo_ms": cl.TECHO_MS,
    "plantilla": None,                    # None = cl.PLANTILLA_P1; o una ruta (relativa al repo)
    "intentos": cl.INTENTOS,
    "timeout_s": 120,
    "precalentar": True,
    "medir_costo": True,
    "omitir_si_igual": False,
    "seguir_si_inicial_no_valida": True,
    "tiempo_maximo_por_corrida_min": 360,  # seguro contra corridas colgadas (no es el tope de la negociacion)
    "compilar": True,
    **cl.DEFECTOS_PROVEEDOR,             # "proveedor": "ollama" | "gemini" (linea llm-gemini)
}
CATEGORIAS = ("principal", "inicial_no_valida", "inicial_fallida", "llm_no_valida", "llm_fallida",
              "omitida_igual", "respaldo_no_llm", "configuracion_no_verificada")
DESCRIPCION = {
    "inicial_no_valida": "la corrida inicial no es valida (NO VALIDA, con solapes o plan vacio)",
    "inicial_fallida": "la corrida inicial no dejo resumen_plan.json",
    "llm_no_valida": "la corrida con el deadline del LLM no es valida",
    "llm_fallida": "la corrida con el deadline del LLM no dejo resumen_plan.json",
    "omitida_igual": "deadline aplicado igual al inicial y omitir_si_igual = true",
    "respaldo_no_llm": "el LLM fallo los intentos y el deadline nuevo lo puso el respaldo, no el LLM",
    "configuracion_no_verificada": "configuracion.json no muestra lo pedido",
}


# ───────────────────────── configuracion ─────────────────────────

def nombre_escenario(archivo):
    """Nombre corto para las etiquetas: pequeno / mediano / grande, o el nombre del .owl sin extension."""
    for corto, owl in pl.cl.ESCENARIOS.items():
        if owl == archivo:
            return corto
    return Path(archivo).stem


def validar_config_p1(datos):
    """Configuracion completa (con defectos) o ValueError con TODOS los errores."""
    if not isinstance(datos, dict):
        raise ValueError("la configuracion de P1 debe ser un objeto JSON")
    errores = []
    desconocidas = sorted(set(datos) - set(DEFECTOS))
    if desconocidas:
        errores.append("claves desconocidas: %s" % desconocidas)
    c = dict(DEFECTOS)
    c.update({k: v for k, v in datos.items() if k in DEFECTOS})
    try:
        c["escenario_archivo"] = pl.cl.resolver_escenario(c["escenario"])
    except pl.ErrorLote as e:
        errores.append(str(e))
    pl.validar_entero(c, "deadline_inicial", errores, 1)
    pl.validar_entero(c, "repeticiones", errores, 1, 99)
    pl.validar_nombre(c, "nombre", errores)
    if c["salida"] is not None and (not isinstance(c["salida"], str) or not c["salida"].strip()):
        errores.append("'salida' debe ser una carpeta o null")
    for k in ("modelo", "url"):
        if not isinstance(c[k], str) or not c[k].strip():
            errores.append("'%s' debe ser un texto no vacio" % k)
    pl.validar_entero(c, "semilla", errores)
    if isinstance(c["temperatura"], bool) or not isinstance(c["temperatura"], (int, float)) or c["temperatura"] < 0:
        errores.append("'temperatura' debe ser un numero >= 0")
    if isinstance(c["keep_alive"], bool) or not isinstance(c["keep_alive"], (str, int)):
        errores.append("'keep_alive' debe ser un texto (ej. \"5m\") o un entero de segundos")
    if c["num_ctx"] is not None:
        pl.validar_entero(c, "num_ctx", errores, 512)
    pl.validar_entero(c, "techo_ms", errores, cl.MINIMO_MS)
    pl.validar_entero(c, "intentos", errores, 1)
    if isinstance(c["timeout_s"], bool) or not isinstance(c["timeout_s"], (int, float)) or c["timeout_s"] <= 0:
        errores.append("'timeout_s' debe ser un numero > 0")
    for k in ("precalentar", "medir_costo", "omitir_si_igual", "seguir_si_inicial_no_valida", "compilar"):
        pl.validar_booleano(c, k, errores)
    t = c["tiempo_maximo_por_corrida_min"]
    if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or t <= 0):
        errores.append("'tiempo_maximo_por_corrida_min' debe ser un numero de minutos > 0 o null")
    cl.validar_proveedor(c, errores)
    if c["plantilla"] is None:                  # queda escrita en p1_config.json: al retomar no cambia de prompt
        c["plantilla"] = os.path.relpath(cl.PLANTILLA_P1, str(pl.REPO)).replace("\\", "/")
    if not isinstance(c["plantilla"], str) or not (Path(pl.REPO) / c["plantilla"]).is_file():
        errores.append("no existe la plantilla %r" % (c["plantilla"],))
    if errores:
        raise ValueError("la configuracion de P1 tiene errores:\n  - " + "\n  - ".join(errores))
    c["escenario_corto"] = nombre_escenario(c["escenario_archivo"])
    c["plantilla_ruta"] = str(Path(pl.REPO) / c["plantilla"])
    return cl.ajustar_config_proveedor(c)


def nombres_corridas(cfg, n):
    """(nombre de la configuracion inicial, nombre de la del LLM) del caso n; correr_lote agrega _r01."""
    base = "p1_%s_%s_c%02d" % (cfg["escenario_corto"], cfg["nombre"], n)
    return base + "_ini", base + "_llm"


def etiquetas(cfg, n):
    return tuple(x + "_r01" for x in nombres_corridas(cfg, n))


def cliente_ollama(cfg):
    """Cliente real (qwen3 por defecto). Sin tope de la negociacion: P1 corre con tope null."""
    return cl.ClienteOllama(cfg["modelo"], url=cfg["url"], semilla=cfg["semilla"], temperatura=cfg["temperatura"],
                            keep_alive=cfg["keep_alive"], num_ctx=cfg["num_ctx"], techo_ms=cfg["techo_ms"],
                            tope_negociacion_min=None, intentos=cfg["intentos"], timeout_s=cfg["timeout_s"],
                            ruta_registro=cfg.get("_ruta_registro"), medir_costo=cfg["medir_costo"],
                            plantilla=cfg["plantilla_ruta"])


# ───────────────────────── un caso ─────────────────────────

def _guardar(dir_caso, caso):
    pl.escribir_json(Path(dir_caso) / "caso.json", caso)


def _corrida(lanzador, nombre, cfg, deadline, dir_lote, previa=None):
    """Corre (o retoma) una corrida y agrega verificacion y plan. previa: el registro anterior de la misma
    corrida en caso.json (al retomar, conserva su duracion)."""
    r = lanzador.correr(nombre, cfg["escenario_archivo"], {"deadline_ms": deadline}, dir_lote,
                        tope_negociacion_min=None)
    r["deadline_pedido_ms"] = deadline
    r["verificacion"] = (pl.verificar_configuracion(r["carpeta"], deadline, None)
                         if r["estado"] in pl.ESTADOS_CON_PLAN else None)
    r["plan"] = pl.datos_plan(r["carpeta"])
    if r.get("retomada") and previa and previa.get("etiqueta") == r["etiqueta"] and r.get("duracion_s") is None:
        r["duracion_s"] = previa.get("duracion_s")
    return r


def ejecutar_caso(cfg, n, dir_caso, lanzador, cliente, avisar=print):
    """Ejecuta (o retoma) el caso n. Devuelve el dict de caso.json."""
    dir_caso = Path(dir_caso)
    dir_caso.mkdir(parents=True, exist_ok=True)
    caso = pl.leer_json(dir_caso / "caso.json") or {}
    if caso.get("terminado"):
        avisar("Caso %d: ya terminado (%s), se salta." % (n, caso.get("categoria")))
        return caso
    retomado = bool(caso)
    nom_ini, nom_llm = nombres_corridas(cfg, n)
    caso.update({"pipeline": "P1", "version_p1": VERSION_P1, "caso": n, "escenario": cfg["escenario_archivo"],
                 "deadline_inicial_ms": cfg["deadline_inicial"], "terminado": False})
    caso.setdefault("inicio", pl.cl.ahora())
    if retomado:
        caso.setdefault("retomas", []).append(pl.cl.ahora())
    t0 = time.time()
    tiempos = caso.setdefault("tiempos", {})

    def cerrar(categoria, motivo=None):
        caso["categoria"] = categoria
        caso["excluido_de_principal"] = categoria != "principal"
        caso["motivo_exclusion"] = motivo if categoria != "principal" else None
        caso["fin"] = pl.cl.ahora()
        tiempos["caso_s"] = round(time.time() - t0, 1)      # al retomar: solo la ultima sesion (ver "retomas")
        caso["terminado"] = True
        _guardar(dir_caso, caso)
        avisar("Caso %d: %s%s" % (n, categoria.upper(), " (%s)" % motivo if motivo else ""))
        return caso

    # 1. corrida inicial
    avisar("Caso %d: corrida inicial %s con deadline %d ms (sin tope) ..."
           % (n, nom_ini + "_r01", cfg["deadline_inicial"]))
    ini = _corrida(lanzador, nom_ini, cfg, cfg["deadline_inicial"], dir_caso / "jade_ini", caso.get("inicial"))
    caso["inicial"] = ini
    tiempos["corrida_inicial_s"] = ini.get("duracion_s")
    _guardar(dir_caso, caso)
    if ini["estado"] not in pl.ESTADOS_CON_PLAN or ini["plan"] is None:
        return cerrar("inicial_fallida", "%s: %s" % (ini["estado"], ini.get("motivo")))
    if not ini["verificacion"]["ok"]:
        return cerrar("configuracion_no_verificada", "corrida inicial: " + "; ".join(ini["verificacion"]["problemas"]))
    inicial_no_valida = not ini["plan"]["valida_p1"]
    caso["inicial_no_valida"] = inicial_no_valida
    if inicial_no_valida and not cfg["seguir_si_inicial_no_valida"]:
        return cerrar("inicial_no_valida", pl.motivo_invalidez(ini["plan"], DESCRIPCION["inicial_no_valida"])
                      + "; no se siguio")

    # 2. resumen
    ts = time.time()
    resumen = rl.resumir_corrida(ini["carpeta"])
    tiempos["resumen_s"] = round(time.time() - ts, 3)
    pl.escribir_json(dir_caso / "resumen.json", resumen)
    caso["resumen"] = {"archivo": "resumen.json", "version_resumen": resumen.get("version_resumen"),
                       "tamano": rl.tamano_resumen(resumen)}

    # 3. LLM (si ya respondio en este caso, se usa esa respuesta)
    if caso.get("llm") is None:
        pre = None
        if cfg["precalentar"]:
            avisar("Caso %d: precalentando el modelo %s ..." % (n, cfg["modelo"]))
            pre = cliente.precalentar()
            if pre.get("precalentado") is False:
                avisar("AVISO: no se pudo precalentar (%s); la carga quedara dentro de la latencia." % pre["motivo"])
        avisar("Caso %d: pidiendo la recomendacion al LLM ..." % n)
        r = cliente.recomendar(resumen, cfg["deadline_inicial"],
                               contexto={"pipeline": "P1", "caso": n, "corrida": ini["etiqueta"],
                                         "nombre": cfg["nombre"]})
        caso["llm"] = {"precalentamiento": pre, "resultado": r}
        _guardar(dir_caso, caso)
    r = caso["llm"]["resultado"]
    pre = caso["llm"]["precalentamiento"]
    tiempos["precalentamiento_ms"] = pre.get("tiempo_ms") if pre else None
    tiempos["llm_latencia_ms"] = r["llm_latencia_ms"]
    aplicado = r["llm_deadline_aplicado_ms"]
    avisar("Caso %d: LLM -> %s ms%s (latencia %.1f s)" % (
        n, aplicado, " (RESPALDO: %s)" % r["llm_motivo_respaldo"] if r["llm_uso_respaldo"] else "",
        r["llm_latencia_ms"] / 1000.0))

    # 4. segunda corrida
    if cfg["omitir_si_igual"] and aplicado == cfg["deadline_inicial"]:
        caso["con_llm"] = {"omitida": True, "motivo": DESCRIPCION["omitida_igual"]}
        caso["comparacion"] = pl.comparar_planes(ini["plan"], None)
        return cerrar("omitida_igual", DESCRIPCION["omitida_igual"])
    avisar("Caso %d: corrida %s con deadline %d ms (sin tope) ..." % (n, nom_llm + "_r01", aplicado))
    seg = _corrida(lanzador, nom_llm, cfg, aplicado, dir_caso / "jade_llm", caso.get("con_llm"))
    caso["con_llm"] = seg
    tiempos["corrida_llm_s"] = seg.get("duracion_s")

    # 5. comparacion y categoria
    caso["comparacion"] = pl.comparar_planes(ini["plan"], seg["plan"])
    if inicial_no_valida:
        return cerrar("inicial_no_valida", pl.motivo_invalidez(ini["plan"], DESCRIPCION["inicial_no_valida"]))
    if seg["estado"] not in pl.ESTADOS_CON_PLAN or seg["plan"] is None:
        return cerrar("llm_fallida", "%s: %s" % (seg["estado"], seg.get("motivo")))
    if not seg["verificacion"]["ok"]:
        return cerrar("configuracion_no_verificada",
                      "corrida con el LLM: " + "; ".join(seg["verificacion"]["problemas"]))
    if not seg["plan"]["valida_p1"]:
        return cerrar("llm_no_valida", pl.motivo_invalidez(seg["plan"], DESCRIPCION["llm_no_valida"]))
    if r["llm_uso_respaldo"] and aplicado != cfg["deadline_inicial"]:      # lo cambio el respaldo, no el LLM
        return cerrar("respaldo_no_llm", "%s: %s" % (DESCRIPCION["respaldo_no_llm"], r["llm_motivo_respaldo"]))
    return cerrar("principal")


# ───────────────────────── salidas ─────────────────────────

COLUMNAS_CSV = [
    "caso", "categoria", "excluido_de_principal", "motivo_exclusion",
    "etiqueta_inicial", "estado_inicial", "deadline_inicial_ms", "toneladas_inicial", "solapes_inicial",
    "valida_inicial", "configuracion_inicial_ok",
    "llm_modelo", "llm_plantilla_version", "llm_recomendacion", "llm_deadline_aplicado_ms", "llm_origen_deadline",
    "llm_uso_respaldo", "llm_motivo_respaldo", "llm_n_intentos", "llm_latencia_ms",
    "llm_reintentos_api", "llm_reintentos_api_espera_s", "precalentamiento_ms", "precalentado",
    "etiqueta_llm", "estado_llm", "toneladas_llm", "solapes_llm", "valida_llm", "configuracion_llm_ok",
    "diferencia_toneladas", "diferencia_pct", "corrida_inicial_s", "resumen_s", "corrida_llm_s", "caso_s",
    "carpeta_inicial", "carpeta_llm",
]


def fila_caso(caso):
    ini, seg = caso.get("inicial") or {}, caso.get("con_llm") or {}
    llm = caso.get("llm") or {}
    r, pre = llm.get("resultado") or {}, llm.get("precalentamiento") or {}
    comp, t = caso.get("comparacion") or {}, caso.get("tiempos") or {}
    ver = lambda c: (c.get("verificacion") or {}).get("ok") if c.get("verificacion") else None  # noqa: E731
    return {
        "caso": caso.get("caso"), "categoria": caso.get("categoria"),
        "excluido_de_principal": caso.get("excluido_de_principal"), "motivo_exclusion": caso.get("motivo_exclusion"),
        "etiqueta_inicial": ini.get("etiqueta"), "estado_inicial": ini.get("estado"),
        "deadline_inicial_ms": caso.get("deadline_inicial_ms"),
        "toneladas_inicial": (ini.get("plan") or {}).get("toneladas_descargadas_en_turno"),
        "solapes_inicial": (ini.get("plan") or {}).get("solapes_total"),
        "valida_inicial": (ini.get("plan") or {}).get("valida_p1"), "configuracion_inicial_ok": ver(ini),
        "llm_modelo": r.get("llm_modelo"), "llm_plantilla_version": r.get("llm_plantilla_version"),
        "llm_recomendacion": r.get("llm_recomendacion"), "llm_deadline_aplicado_ms": r.get("llm_deadline_aplicado_ms"),
        "llm_origen_deadline": r.get("llm_origen_deadline"),
        "llm_uso_respaldo": r.get("llm_uso_respaldo"), "llm_motivo_respaldo": r.get("llm_motivo_respaldo"),
        "llm_n_intentos": r.get("llm_n_intentos"), "llm_latencia_ms": r.get("llm_latencia_ms"),
        "llm_reintentos_api": r.get("llm_reintentos_api"),
        "llm_reintentos_api_espera_s": r.get("llm_reintentos_api_espera_s"),
        "precalentamiento_ms": pre.get("tiempo_ms"), "precalentado": pre.get("precalentado"),
        "etiqueta_llm": seg.get("etiqueta"), "estado_llm": "omitida" if seg.get("omitida") else seg.get("estado"),
        "toneladas_llm": (seg.get("plan") or {}).get("toneladas_descargadas_en_turno"),
        "solapes_llm": (seg.get("plan") or {}).get("solapes_total"),
        "valida_llm": (seg.get("plan") or {}).get("valida_p1"), "configuracion_llm_ok": ver(seg),
        "diferencia_toneladas": comp.get("diferencia_toneladas"), "diferencia_pct": comp.get("diferencia_pct"),
        "corrida_inicial_s": t.get("corrida_inicial_s"), "resumen_s": t.get("resumen_s"),
        "corrida_llm_s": t.get("corrida_llm_s"), "caso_s": t.get("caso_s"),
        "carpeta_inicial": ini.get("carpeta"), "carpeta_llm": seg.get("carpeta"),
    }


def escribir_csv(ruta, casos):
    tmp = Path(str(ruta) + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS_CSV)
        w.writeheader()
        for c in casos:
            w.writerow({k: ("" if v is None else v) for k, v in fila_caso(c).items()})
    os.replace(tmp, ruta)


def _f(v, fmt="%s"):
    return "—" if v is None or v == "" else fmt % v


def tabla_md(cfg, casos):
    """p1_tabla.md: comparacion principal y, aparte, los casos excluidos (por categoria)."""
    filas = [fila_caso(c) for c in casos]
    princ = [f for f in filas if f["categoria"] == "principal"]
    excl = [f for f in filas if f["categoria"] not in (None, "principal")]
    pend = [f for f in filas if f["categoria"] is None]
    l = ["# P1 · %s · escenario %s" % (cfg["nombre"], cfg["escenario_corto"]), "",
         "- Deadline inicial: %d ms; tope de la negociacion: ninguno (null); modelo: `%s` "
         "(temperatura %s, semilla %s); techo %d ms; %d intentos antes del respaldo."
         % (cfg["deadline_inicial"], cfg["modelo"], cfg["temperatura"], cfg["semilla"], cfg["techo_ms"],
            cfg["intentos"]),
         "- Casos: %d de %d terminados; %d en la comparacion principal; %d excluidos (abajo)."
         % (len(filas) - len(pend), cfg["repeticiones"], len(princ), len(excl)),
         "- Principal: `toneladas_descargadas_en_turno`. Valida = `corrida_valida`, 0 solapes por pala y toneladas > 0.", "",
         "## Comparacion principal", ""]
    cab = ("| caso | deadline LLM (ms) | respaldo | t inicial | t con LLM | diferencia | dif. % | "
           "latencia LLM (s) | precalentamiento (s) |")
    sep = "|---:|---:|:---:|---:|---:|---:|---:|---:|---:|"

    def linea(f):
        return "| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            f["caso"], _f(f["llm_deadline_aplicado_ms"]), "si" if f["llm_uso_respaldo"] else "no",
            _f(f["toneladas_inicial"]), _f(f["toneladas_llm"]), _f(f["diferencia_toneladas"], "%+d"),
            _f(f["diferencia_pct"], "%+.2f"), _f(f["llm_latencia_ms"] and f["llm_latencia_ms"] / 1000.0, "%.1f"),
            _f(f["precalentamiento_ms"] and f["precalentamiento_ms"] / 1000.0, "%.1f"))
    if princ:
        l += [cab, sep] + [linea(f) for f in princ]
        difs = [f["diferencia_toneladas"] for f in princ if f["diferencia_toneladas"] is not None]
        if difs:
            l += ["", "Diferencia media: %+.1f t en %d casos (%d con mas toneladas, %d con menos, %d iguales)."
                  % (sum(difs) / len(difs), len(difs), sum(d > 0 for d in difs), sum(d < 0 for d in difs),
                     sum(d == 0 for d in difs))]
    else:
        l.append("Ningun caso en la comparacion principal.")
    l += ["", "## Casos excluidos de la comparacion principal (informados aparte)", ""]
    if excl:
        for cat in CATEGORIAS[1:]:
            grupo = [f for f in excl if f["categoria"] == cat]
            if not grupo:
                continue
            l += ["### %s: %s (%d)" % (cat, DESCRIPCION[cat], len(grupo)), "",
                  "| caso | estado inicial | valida inicial | solapes inicial | deadline LLM (ms) | estado con LLM | "
                  "valida con LLM | t inicial | t con LLM | diferencia | motivo |",
                  "|---:|---|:---:|---:|---:|---|:---:|---:|---:|---:|---|"]
            for f in grupo:
                l.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    f["caso"], _f(f["estado_inicial"]), _f(f["valida_inicial"]), _f(f["solapes_inicial"]),
                    _f(f["llm_deadline_aplicado_ms"]), _f(f["estado_llm"]), _f(f["valida_llm"]),
                    _f(f["toneladas_inicial"]), _f(f["toneladas_llm"]), _f(f["diferencia_toneladas"], "%+d"),
                    _f(f["motivo_exclusion"])))
            l.append("")
    else:
        l += ["Ninguno.", ""]
    resp = [f for f in filas if f["llm_uso_respaldo"]]
    l += ["## Respaldo del LLM", "",
          "%d de %d llamadas usaron el respaldo (se mantuvo el deadline inicial, o 5000 ms si era menor que 2001)."
          % (len(resp), sum(f["llm_modelo"] is not None for f in filas))]
    for f in resp:
        l.append("- caso %s: %s" % (f["caso"], f["llm_motivo_respaldo"]))
    if pend:
        l += ["", "Casos sin terminar: %s." % ", ".join(str(f["caso"]) for f in pend)]
    return "\n".join(l) + "\n"


def escribir_salidas(dir_p1, cfg, casos):
    escribir_csv(Path(dir_p1) / "p1_casos.csv", casos)
    tmp = Path(dir_p1) / "p1_tabla.md.tmp"
    tmp.write_text(tabla_md(cfg, casos), encoding="utf-8")
    os.replace(tmp, Path(dir_p1) / "p1_tabla.md")


# ───────────────────────── entrada ─────────────────────────

def _config_publica(cfg):
    return {k: v for k, v in cfg.items() if not k.startswith("_")}


def preparar(config=None, retomar=None):
    """(cfg, carpeta de P1, es_nueva). Valida; en una ejecucion nueva comprueba que las etiquetas no existan."""
    if retomar is not None:
        dir_p1 = Path(retomar)
        guardado = pl.leer_json(dir_p1 / "p1_config.json")
        if guardado is None:
            raise ValueError("no hay p1_config.json legible en %s" % dir_p1)
        datos = {k: v for k, v in guardado["config"].items() if k in DEFECTOS}
        if not datos.get("plantilla"):           # ejecuciones anteriores a esta clave: usaban la v4
            datos["plantilla"] = "llm/plantillas/prompt_deadline.txt"
        return validar_config_p1(datos), dir_p1, False
    cfg = validar_config_p1(config)
    existentes = [et for n in range(1, cfg["repeticiones"] + 1) for et in etiquetas(cfg, n)
                  if pl.carpeta_corrida(et).exists()]
    if existentes:
        raise ValueError("ya existen corridas con el nombre '%s' (%s): usa otro nombre o --retomar <carpeta de P1>"
                         % (cfg["nombre"], ", ".join(existentes[:3]) + (" ..." if len(existentes) > 3 else "")))
    salida = Path(cfg["salida"]) if cfg["salida"] else Path(pl.cl.REPO) / "corridas" / "_p1"
    return cfg, salida / ("%s_%s" % (cfg["nombre"], pl.marca_fecha())), True


def ejecutar_p1(config=None, *, retomar=None, lanzador=None, fabrica_cliente=None, avisar=print):
    """Ejecuta P1 completo. config: dict (ver DEFECTOS); retomar: carpeta de una ejecucion anterior.

    lanzador: objeto con correr(nombre, escenario, parametros, dir_lote, tope_negociacion_min)
              (defecto pipelines.LanzadorJade). fabrica_cliente: funcion(cfg) -> cliente LLM
              (defecto ClienteOllama; con el defecto se comprueba antes que Ollama tenga el modelo).
    Devuelve {"carpeta", "casos": [caso.json...], "por_categoria", "tabla", "csv", "detenido"}.
    """
    cfg, dir_p1, nueva = preparar(config, retomar)
    if fabrica_cliente is None and cfg["proveedor"] == "gemini":
        fabrica_cliente = cl.cliente_gemini_de_config
    elif fabrica_cliente is None:
        version, faltan = cm.verificar_ollama(cfg["url"], [cfg["modelo"]])
        if faltan:
            raise ValueError("Ollama (%s) no tiene el modelo %s: instalalo con 'ollama pull %s'"
                             % (version, cfg["modelo"], cfg["modelo"]))
        fabrica_cliente = cliente_ollama
    if lanzador is None:
        lanzador = pl.LanzadorJade(tiempo_maximo_min=cfg["tiempo_maximo_por_corrida_min"], compilar=cfg["compilar"])
    dir_p1.mkdir(parents=True, exist_ok=True)
    if nueva:
        pl.escribir_json(dir_p1 / "p1_config.json", {"version_p1": VERSION_P1, "inicio": pl.cl.ahora(),
                                                     "config": _config_publica(cfg)})
    cfg["_ruta_registro"] = str(dir_p1 / "llm_registro.json")
    cliente = fabrica_cliente(cfg)
    if cfg["proveedor"] == "gemini":
        cliente.info_modelo()            # el modelo existe y responde (ErrorAPILLM -> se detiene)
    avisar("P1 %s: %d caso(s), escenario %s, deadline inicial %d ms, modelo %s. Carpeta: %s"
           % (cfg["nombre"], cfg["repeticiones"], cfg["escenario_corto"], cfg["deadline_inicial"],
              cfg["modelo"], dir_p1))
    casos, detenido = [], False
    for n in range(1, cfg["repeticiones"] + 1):
        dir_caso = dir_p1 / ("caso_c%02d" % n)
        if (dir_p1 / "DETENER").exists():
            avisar("Se pidio detener P1: no se ejecutan mas casos.")
            detenido = True
            casos.append(pl.leer_json(dir_caso / "caso.json") or {"caso": n, "categoria": None})
            continue
        casos.append(ejecutar_caso(cfg, n, dir_caso, lanzador, cliente, avisar))
        escribir_salidas(dir_p1, cfg, casos)
    escribir_salidas(dir_p1, cfg, casos)
    por_cat = {}
    for c in casos:
        por_cat[c.get("categoria")] = por_cat.get(c.get("categoria"), 0) + 1
    avisar("P1 terminado: %s. Tabla: %s" % (", ".join("%s %d" % kv for kv in sorted(por_cat.items(), key=str)),
                                             dir_p1 / "p1_tabla.md"))
    return {"carpeta": str(dir_p1), "casos": casos, "por_categoria": por_cat, "detenido": detenido,
            "tabla": str(dir_p1 / "p1_tabla.md"), "csv": str(dir_p1 / "p1_casos.csv")}


def simular(config=None, retomar=None, avisar=print):
    """Muestra que haria P1, sin compilar, correr ni llamar al LLM. Devuelve la lista de corridas."""
    cfg, dir_p1, nueva = preparar(config, retomar)
    avisar("SIMULACION de P1: no se compila, no se corre JADE ni se llama al LLM.")
    avisar("Carpeta: %s%s" % (dir_p1, "" if nueva else " (se retoma)"))
    avisar("Escenario: %s (%s); deadline inicial %d ms; tope de la negociacion: ninguno (null); "
           "tiempo maximo por corrida: %s" % (cfg["escenario_corto"], cfg["escenario_archivo"], cfg["deadline_inicial"],
                                              "sin limite" if cfg["tiempo_maximo_por_corrida_min"] is None
                                              else "%g min" % cfg["tiempo_maximo_por_corrida_min"]))
    avisar("LLM: %s en %s (temperatura %s, semilla %s, keep_alive %s, num_ctx %s); techo %d ms; %d intentos; "
           "precalentar %s" % (cfg["modelo"], cfg["url"], cfg["temperatura"], cfg["semilla"], cfg["keep_alive"],
                               cfg["num_ctx"], cfg["techo_ms"], cfg["intentos"], "si" if cfg["precalentar"] else "no"))
    avisar("omitir_si_igual = %s; seguir_si_inicial_no_valida = %s"
           % (str(cfg["omitir_si_igual"]).lower(), str(cfg["seguir_si_inicial_no_valida"]).lower()))
    plan = []
    for n in range(1, cfg["repeticiones"] + 1):
        e_ini, e_llm = etiquetas(cfg, n)
        plan.append({"caso": n, "inicial": e_ini, "con_llm": e_llm})
        avisar("  caso %d: corridas/%s (deadline %d)  ->  LLM  ->  corridas/%s (deadline del LLM)"
               % (n, e_ini, cfg["deadline_inicial"], e_llm))
    avisar("Duracion: 2 corridas por caso + el LLM. En pequeno, ~25 min con 5000 ms; con deadlines mayores, "
           "mas (49 min con 8000 ms en la verificacion de la bitacora E27).")
    return plan


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Pipeline P1: corrida inicial -> LLM -> corrida con el deadline "
                                            "recomendado -> comparar.")
    p.add_argument("--config", help="JSON con la configuracion (claves de DEFECTOS); las opciones la sobrescriben")
    p.add_argument("--escenario", help="pequeno, mediano, grande o un .owl")
    p.add_argument("--deadline", type=int, dest="deadline_inicial", help="deadline inicial en ms (defecto 5000)")
    p.add_argument("--repeticiones", type=int)
    p.add_argument("--nombre")
    p.add_argument("--modelo", help="modelo de Ollama (defecto %s)" % MODELO_POR_DEFECTO)
    p.add_argument("--salida", help="carpeta de salida (defecto corridas/_p1)")
    p.add_argument("--retomar", help="carpeta de una ejecucion anterior de P1 (corridas/_p1/<nombre>_<fecha>)")
    p.add_argument("--simular", action="store_true", help="muestra que haria, sin ejecutar nada")
    a = p.parse_args(argv)
    if a.retomar and (a.config or any(getattr(a, k) is not None for k in
                                      ("escenario", "deadline_inicial", "repeticiones", "nombre", "modelo", "salida"))):
        p.error("--retomar usa la configuracion guardada; no se combina con otras opciones")
    try:
        datos = {}
        if a.config:
            with open(a.config, encoding="utf-8") as f:
                datos = json.load(f)
        for k in ("escenario", "deadline_inicial", "repeticiones", "nombre", "modelo", "salida"):
            if getattr(a, k) is not None:
                datos[k] = getattr(a, k)
        if a.simular:
            simular(datos if not a.retomar else None, a.retomar)
            return 0
        ejecutar_p1(datos if not a.retomar else None, retomar=a.retomar)
        return 0
    except (ValueError, RuntimeError, pl.ErrorLote, OSError) as e:
        print("ERROR: %s" % e, file=sys.stderr, flush=True)
        return 2
    except (KeyboardInterrupt, SystemExit) as e:
        if isinstance(e, SystemExit) and e.code in (0, None):
            raise
        print("\nP1 interrumpido. Para seguir: python -m llm.pipeline_p1 --retomar <carpeta de P1>", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
