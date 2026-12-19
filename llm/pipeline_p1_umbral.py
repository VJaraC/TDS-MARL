"""P1 con UMBRAL_CONFIRMACION_MS (rama llm-umbral, 2026-12-19): el LLM recomienda el umbral, DEADLINE_MS fijo.

Por que solo P1: el umbral (-Dtds.umbralConfirmacionMs, TruckAgent.java:477) se lee UNA vez al arrancar
(ParametrosConfiguracion.java:13); el cambio en vivo existe solo para DEADLINE_MS (DeadlineEnVivo.java). Sin tocar
Java, P2 y P3 no se pueden hacer con el umbral.

Que es el umbral (codigo leido, no ejecutado): al recibir el REQUEST de la pala, el camion libre responde
DISCONFIRM si el tiempo inactivo de la pala antes de esa carga (ShovelAgent.java:1069-1074) es <= umbral Y tiene
otro CFP pendiente, ya respondido, que se solapa y cuyo viaje es mas corto (TruckAgent.java:390-436), con
probabilidad PROB_DISCONFIRM (0,5). NO existe un plazo de tiempo para el CONFIRM: el umbral es una condicion.

Por caso, igual que llm/pipeline_p1.py:
  1. corrida inicial con deadline_fijo y umbral_inicial (defecto 60000, el del codigo), sin tope;
  2. resumen de la corrida (llm/resumen_logs.py, el mismo de P1: trae pct_disconfirm, pct_refuse_tras_request y
     parametros_negociacion con el umbral);
  3. el LLM recomienda el umbral (plantilla llm/plantillas/prompt_umbral.txt): entero en [minimo_umbral,
     techo_umbral] (defecto [0, 600000]). Lo que queda fuera se rechaza ANTES de aplicarlo y se reintenta (hasta
     3 intentos); si todos fallan, respaldo = se mantiene el umbral inicial y el caso queda "respaldo_no_llm";
  4. segunda corrida con el mismo deadline_fijo y el umbral del LLM;
  5. comparacion (toneladas_descargadas_en_turno; validez = negociacion completa, 0 solapes por pala, t > 0).
La corrida inicial es la base pareada (umbral por defecto, mismo deadline).

Salida: corridas/_p1u/<nombre>_<fecha_hora>/ con p1u_config.json, caso_cNN/caso.json, llm_registro.json,
p1u_casos.csv y p1u_tabla.md. Corridas: corridas/p1u_<escenario>_<nombre>_cNN_ini_r01/ y ..._llm_r01/.

Uso:
  python -m llm.pipeline_p1_umbral --config plan.json [--simular]
  python -m llm.pipeline_p1_umbral --retomar corridas/_p1u/<carpeta>
En la VM, por llm/lotes/lote_gemini.py con un paso "P1U".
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
from llm import pipeline_p1 as p1  # noqa: E402
from llm import pipelines as pl  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402

VERSION_P1U = 1
PLANTILLA_UMBRAL = "llm/plantillas/prompt_umbral.txt"
UMBRAL_CODIGO_MS = 60000             # ParametrosConfiguracion.java:13
MINIMO_UMBRAL_MS = 0                 # ConfiguracionCorrida.java:20 acepta enteros >= 0
TECHO_UMBRAL_MS = 600000             # 10 min simulados; propuesta 19-12, se fija en el prerregistro

PROPIAS = {
    "deadline_fijo": 2001,           # ms; no cambia en todo el caso
    "umbral_inicial": UMBRAL_CODIGO_MS,
    "minimo_umbral": MINIMO_UMBRAL_MS,
    "techo_umbral": TECHO_UMBRAL_MS,
}
# Las de P1 que no aplican: deadline_inicial (es deadline_fijo) y techo_ms (es techo_umbral).
HEREDADAS = {k: v for k, v in p1.DEFECTOS.items() if k not in ("deadline_inicial", "techo_ms")}
DEFECTOS = dict(HEREDADAS, **PROPIAS)
DEFECTOS["plantilla"] = PLANTILLA_UMBRAL

CATEGORIAS = p1.CATEGORIAS
DESCRIPCION = dict(p1.DESCRIPCION,
                   respaldo_no_llm="el LLM fallo los intentos: se mantuvo el umbral inicial (no es recomendacion del LLM)",
                   inicial_no_valida="la corrida inicial (umbral por defecto) no es valida",
                   llm_no_valida="la corrida con el umbral del LLM no es valida",
                   llm_fallida="la corrida con el umbral del LLM no dejo resumen_plan.json",
                   omitida_igual="umbral aplicado igual al inicial y omitir_si_igual = true")


def _entero(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validar_config(datos):
    """Configuracion completa o ValueError con TODOS los errores. Reutiliza la validacion de P1."""
    if not isinstance(datos, dict):
        raise ValueError("la configuracion de P1U debe ser un objeto JSON")
    errores = []
    desconocidas = sorted(set(datos) - set(DEFECTOS))
    if desconocidas:
        errores.append("claves desconocidas: %s" % desconocidas)
    c = dict(DEFECTOS)
    c.update({k: v for k, v in datos.items() if k in DEFECTOS})
    for k in PROPIAS:
        if not _entero(c[k]):
            errores.append("'%s' debe ser un entero" % k)
    if not errores:
        if c["minimo_umbral"] < 0:
            errores.append("'minimo_umbral' debe ser >= 0")
        if c["techo_umbral"] < c["minimo_umbral"]:
            errores.append("'techo_umbral' debe ser >= minimo_umbral")
        if not c["minimo_umbral"] <= c["umbral_inicial"] <= c["techo_umbral"]:
            errores.append("'umbral_inicial' debe estar en [minimo_umbral, techo_umbral]")
    base = {k: c[k] for k in HEREDADAS}
    base.update(deadline_inicial=c["deadline_fijo"] if _entero(c["deadline_fijo"]) else c["deadline_fijo"],
                techo_ms=c["techo_umbral"] if _entero(c["techo_umbral"]) else c["techo_umbral"])
    try:
        cfg = p1.validar_config_p1(base)
    except ValueError as e:
        errores.append(str(e))
        cfg = None
    if errores:
        raise ValueError("la configuracion de P1U tiene errores:\n  - " + "\n  - ".join(errores))
    cfg.update({k: c[k] for k in PROPIAS})
    cfg.update(clave_parametro=cl.CLAVE_UMBRAL, minimo_ms=c["minimo_umbral"])
    return cfg


def nombres_corridas(cfg, n):
    base = "p1u_%s_%s_c%02d" % (cfg["escenario_corto"], cfg["nombre"], n)
    return base + "_ini", base + "_llm"


def etiquetas(cfg, n):
    return tuple(x + "_r01" for x in nombres_corridas(cfg, n))


def cliente_ollama(cfg):
    return cl.ClienteOllama(cfg["modelo"], url=cfg["url"], semilla=cfg["semilla"], temperatura=cfg["temperatura"],
                            keep_alive=cfg["keep_alive"], num_ctx=cfg["num_ctx"], techo_ms=cfg["techo_ms"],
                            tope_negociacion_min=None, intentos=cfg["intentos"], timeout_s=cfg["timeout_s"],
                            ruta_registro=cfg.get("_ruta_registro"), medir_costo=cfg["medir_costo"],
                            plantilla=cfg["plantilla_ruta"], clave=cl.CLAVE_UMBRAL, minimo_ms=cfg["minimo_ms"])


def verificar_umbral(carpeta, umbral_esperado):
    """Problemas de configuracion.json con el umbral (vacia = calza): valor y origen "propiedad"."""
    cfg = pl.leer_json(Path(carpeta) / "configuracion.json")
    if cfg is None:
        return ["no hay configuracion.json legible"]
    p = []
    if cfg.get("umbral_confirmacion_ms") != umbral_esperado:
        p.append("umbral_confirmacion_ms = %s, se esperaba %s"
                 % (json.dumps(cfg.get("umbral_confirmacion_ms")), umbral_esperado))
    origen = (cfg.get("origen_parametros") or {}).get("umbral_confirmacion_ms")
    if origen != "propiedad":
        p.append("origen de umbral_confirmacion_ms = %s, se esperaba \"propiedad\"" % json.dumps(origen))
    if cfg.get("prob_disconfirm") != 0.5:
        p.append("prob_disconfirm = %s, se esperaba 0.5" % json.dumps(cfg.get("prob_disconfirm")))
    return p


def _corrida(lanzador, nombre, cfg, umbral, dir_lote, previa=None):
    deadline = cfg["deadline_fijo"]
    r = lanzador.correr(nombre, cfg["escenario_archivo"],
                        {"deadline_ms": deadline, "umbral_confirmacion_ms": umbral}, dir_lote,
                        tope_negociacion_min=None)
    r["deadline_pedido_ms"] = deadline
    r["umbral_pedido_ms"] = umbral
    if r["estado"] in pl.ESTADOS_CON_PLAN:
        v = pl.verificar_configuracion(r["carpeta"], deadline, None)
        extra = verificar_umbral(r["carpeta"], umbral)
        v = dict(v, ok=v["ok"] and not extra, problemas=list(v["problemas"]) + extra, umbral_ok=not extra)
        r["verificacion"] = v
    else:
        r["verificacion"] = None
    r["plan"] = pl.datos_plan(r["carpeta"])
    if r.get("retomada") and previa and previa.get("etiqueta") == r["etiqueta"] and r.get("duracion_s") is None:
        r["duracion_s"] = previa.get("duracion_s")
    return r


def ejecutar_caso(cfg, n, dir_caso, lanzador, cliente, avisar=print):
    """Ejecuta (o retoma) el caso n. Misma logica que pipeline_p1.ejecutar_caso, con el umbral."""
    dir_caso = Path(dir_caso)
    dir_caso.mkdir(parents=True, exist_ok=True)
    caso = pl.leer_json(dir_caso / "caso.json") or {}
    if caso.get("terminado"):
        avisar("Caso %d: ya terminado (%s), se salta." % (n, caso.get("categoria")))
        return caso
    retomado = bool(caso)
    nom_ini, nom_llm = nombres_corridas(cfg, n)
    u0, d = cfg["umbral_inicial"], cfg["deadline_fijo"]
    caso.update({"pipeline": "P1U", "version_p1u": VERSION_P1U, "caso": n, "escenario": cfg["escenario_archivo"],
                 "parametro": cl.CLAVE_UMBRAL, "deadline_fijo_ms": d, "umbral_inicial_ms": u0,
                 # deadline_inicial_ms se conserva para las herramientas de P1 (lote_gemini): es el deadline fijo
                 "deadline_inicial_ms": d, "terminado": False})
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
        tiempos["caso_s"] = round(time.time() - t0, 1)
        caso["terminado"] = True
        pl.escribir_json(dir_caso / "caso.json", caso)
        avisar("Caso %d: %s%s" % (n, categoria.upper(), " (%s)" % motivo if motivo else ""))
        return caso

    avisar("Caso %d: corrida inicial %s (deadline %d ms, umbral %d ms) ..." % (n, nom_ini + "_r01", d, u0))
    ini = _corrida(lanzador, nom_ini, cfg, u0, dir_caso / "jade_ini", caso.get("inicial"))
    caso["inicial"] = ini
    tiempos["corrida_inicial_s"] = ini.get("duracion_s")
    pl.escribir_json(dir_caso / "caso.json", caso)
    if ini["estado"] not in pl.ESTADOS_CON_PLAN or ini["plan"] is None:
        return cerrar("inicial_fallida", "%s: %s" % (ini["estado"], ini.get("motivo")))
    if not ini["verificacion"]["ok"]:
        return cerrar("configuracion_no_verificada", "corrida inicial: " + "; ".join(ini["verificacion"]["problemas"]))
    inicial_no_valida = not ini["plan"]["valida_p1"]
    caso["inicial_no_valida"] = inicial_no_valida
    if inicial_no_valida and not cfg["seguir_si_inicial_no_valida"]:
        return cerrar("inicial_no_valida", pl.motivo_invalidez(ini["plan"], DESCRIPCION["inicial_no_valida"])
                      + "; no se siguio")

    ts = time.time()
    resumen = rl.resumir_corrida(ini["carpeta"])
    tiempos["resumen_s"] = round(time.time() - ts, 3)
    pl.escribir_json(dir_caso / "resumen.json", resumen)
    caso["resumen"] = {"archivo": "resumen.json", "version_resumen": resumen.get("version_resumen"),
                       "tamano": rl.tamano_resumen(resumen)}

    if caso.get("llm") is None:
        pre = None
        if cfg["precalentar"]:
            pre = cliente.precalentar()
        avisar("Caso %d: pidiendo el umbral al LLM ..." % n)
        r = cliente.recomendar(resumen, u0, contexto={"pipeline": "P1U", "caso": n, "corrida": ini["etiqueta"],
                                                      "nombre": cfg["nombre"]},
                               variables={"umbral_actual": u0, "deadline_fijo": d})
        caso["llm"] = {"precalentamiento": pre, "resultado": r}
        pl.escribir_json(dir_caso / "caso.json", caso)
    r = caso["llm"]["resultado"]
    pre = caso["llm"]["precalentamiento"]
    tiempos["precalentamiento_ms"] = pre.get("tiempo_ms") if pre else None
    tiempos["llm_latencia_ms"] = r["llm_latencia_ms"]
    aplicado = r["llm_deadline_aplicado_ms"]          # con clave umbral, este campo guarda el umbral
    if not _entero(aplicado) or not cfg["minimo_umbral"] <= aplicado <= cfg["techo_umbral"]:
        raise pl.ErrorLote("umbral aplicado %r fuera de [%d, %d]" % (aplicado, cfg["minimo_umbral"],
                                                                     cfg["techo_umbral"]))
    caso["umbral_aplicado_ms"] = aplicado
    avisar("Caso %d: LLM -> umbral %s ms%s (latencia %.1f s)" % (
        n, aplicado, " (RESPALDO: %s)" % r["llm_motivo_respaldo"] if r["llm_uso_respaldo"] else "",
        r["llm_latencia_ms"] / 1000.0))

    if cfg["omitir_si_igual"] and aplicado == u0:
        caso["con_llm"] = {"omitida": True, "motivo": DESCRIPCION["omitida_igual"]}
        caso["comparacion"] = pl.comparar_planes(ini["plan"], None)
        return cerrar("omitida_igual", DESCRIPCION["omitida_igual"])
    avisar("Caso %d: corrida %s (deadline %d ms, umbral %d ms) ..." % (n, nom_llm + "_r01", d, aplicado))
    seg = _corrida(lanzador, nom_llm, cfg, aplicado, dir_caso / "jade_llm", caso.get("con_llm"))
    caso["con_llm"] = seg
    tiempos["corrida_llm_s"] = seg.get("duracion_s")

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
    if r["llm_uso_respaldo"]:                       # el umbral no lo eligio el LLM
        return cerrar("respaldo_no_llm", "%s: %s" % (DESCRIPCION["respaldo_no_llm"], r["llm_motivo_respaldo"]))
    return cerrar("principal")


# ───────────────────────── salidas ─────────────────────────

def fila_caso(caso):
    f = p1.fila_caso(caso)
    f["llm_umbral_aplicado_ms"] = f.pop("llm_deadline_aplicado_ms")
    f["llm_origen_umbral"] = f.pop("llm_origen_deadline")
    f.pop("deadline_inicial_ms")
    ini, seg = caso.get("inicial") or {}, caso.get("con_llm") or {}
    f.update(deadline_fijo_ms=caso.get("deadline_fijo_ms"), umbral_inicial_ms=caso.get("umbral_inicial_ms"),
             duracion_negociacion_inicial_ms=(ini.get("plan") or {}).get("duracion_negociacion_inicial_ms"),
             duracion_negociacion_llm_ms=(seg.get("plan") or {}).get("duracion_negociacion_inicial_ms"))
    return f


COLUMNAS_CSV = ["caso", "categoria", "excluido_de_principal", "motivo_exclusion", "deadline_fijo_ms",
                "umbral_inicial_ms", "etiqueta_inicial", "estado_inicial", "toneladas_inicial", "solapes_inicial",
                "valida_inicial", "configuracion_inicial_ok", "llm_modelo", "llm_plantilla_version",
                "llm_recomendacion", "llm_umbral_aplicado_ms", "llm_origen_umbral", "llm_uso_respaldo",
                "llm_motivo_respaldo", "llm_n_intentos", "llm_latencia_ms", "llm_reintentos_api",
                "llm_reintentos_api_espera_s", "precalentamiento_ms", "precalentado", "etiqueta_llm", "estado_llm",
                "toneladas_llm", "solapes_llm", "valida_llm", "configuracion_llm_ok", "diferencia_toneladas",
                "diferencia_pct", "duracion_negociacion_inicial_ms", "duracion_negociacion_llm_ms",
                "corrida_inicial_s", "resumen_s", "corrida_llm_s", "caso_s", "carpeta_inicial", "carpeta_llm"]


def escribir_csv(ruta, casos):
    tmp = Path(str(ruta) + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS_CSV, extrasaction="ignore")
        w.writeheader()
        for c in casos:
            w.writerow({k: ("" if v is None else v) for k, v in fila_caso(c).items()})
    os.replace(tmp, ruta)


def tabla_md(cfg, casos):
    filas = [fila_caso(c) for c in casos]
    _f = p1._f
    l = ["# P1U (umbral) · %s · escenario %s" % (cfg["nombre"], cfg["escenario_corto"]), "",
         "- DEADLINE_MS fijo %d ms; umbral inicial %d ms; intervalo del LLM [%d, %d] ms; modelo `%s`; %d intentos."
         % (cfg["deadline_fijo"], cfg["umbral_inicial"], cfg["minimo_umbral"], cfg["techo_umbral"], cfg["modelo"],
            cfg["intentos"]),
         "- Principal: `toneladas_descargadas_en_turno`. Valida = negociacion completa, 0 solapes por pala, t > 0.",
         "- La corrida inicial es la base pareada (umbral del codigo, mismo deadline).", "",
         "| caso | categoria | umbral LLM (ms) | respaldo | t base | t con LLM | diferencia | dif. % | latencia (s) |",
         "|---:|---|---:|:---:|---:|---:|---:|---:|---:|"]
    for f in filas:
        l.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            f["caso"], _f(f["categoria"]), _f(f["llm_umbral_aplicado_ms"]), "si" if f["llm_uso_respaldo"] else "no",
            _f(f["toneladas_inicial"]), _f(f["toneladas_llm"]), _f(f["diferencia_toneladas"], "%+d"),
            _f(f["diferencia_pct"], "%+.2f"), _f(f["llm_latencia_ms"] and f["llm_latencia_ms"] / 1000.0, "%.1f")))
    excl = [f for f in filas if f["categoria"] not in (None, "principal")]
    if excl:
        l += ["", "Excluidos de la comparacion principal:"]
        l += ["- caso %s: %s (%s)" % (f["caso"], f["categoria"], f["motivo_exclusion"]) for f in excl]
    return "\n".join(l) + "\n"


def escribir_salidas(d, cfg, casos):
    escribir_csv(Path(d) / "p1u_casos.csv", casos)
    tmp = Path(d) / "p1u_tabla.md.tmp"
    tmp.write_text(tabla_md(cfg, casos), encoding="utf-8")
    os.replace(tmp, Path(d) / "p1u_tabla.md")


# ───────────────────────── entrada ─────────────────────────

def preparar(config=None, retomar=None):
    if retomar is not None:
        d = Path(retomar)
        guardado = pl.leer_json(d / "p1u_config.json")
        if guardado is None:
            raise ValueError("no hay p1u_config.json legible en %s" % d)
        return validar_config({k: v for k, v in guardado["config"].items() if k in DEFECTOS}), d, False
    cfg = validar_config(config)
    existentes = [et for n in range(1, cfg["repeticiones"] + 1) for et in etiquetas(cfg, n)
                  if pl.carpeta_corrida(et).exists()]
    if existentes:
        raise ValueError("ya existen corridas con el nombre '%s' (%s): usa otro nombre o --retomar"
                         % (cfg["nombre"], ", ".join(existentes[:3])))
    salida = Path(cfg["salida"]) if cfg["salida"] else Path(pl.REPO) / "corridas" / "_p1u"
    return cfg, salida / ("%s_%s" % (cfg["nombre"], pl.marca_fecha())), True


def _config_publica(cfg):
    return {k: v for k, v in cfg.items() if not k.startswith("_") and k in DEFECTOS}


def ejecutar_p1u(config=None, *, retomar=None, lanzador=None, fabrica_cliente=None, avisar=print):
    """Misma interfaz que pipeline_p1.ejecutar_p1 (la usa lote_gemini.py)."""
    cfg, d, nueva = preparar(config, retomar)
    if fabrica_cliente is None:
        fabrica_cliente = cl.cliente_gemini_de_config if cfg["proveedor"] == "gemini" else cliente_ollama
    if lanzador is None:
        lanzador = pl.LanzadorJade(tiempo_maximo_min=cfg["tiempo_maximo_por_corrida_min"], compilar=cfg["compilar"])
    d.mkdir(parents=True, exist_ok=True)
    if nueva:
        pl.escribir_json(d / "p1u_config.json", {"version_p1u": VERSION_P1U, "inicio": pl.cl.ahora(),
                                                 "config": _config_publica(cfg)})
    cfg["_ruta_registro"] = str(d / "llm_registro.json")
    cliente = fabrica_cliente(cfg)
    if getattr(cliente, "clave", None) != cl.CLAVE_UMBRAL:
        raise ValueError("el cliente LLM no recomienda %s (clave %r)" % (cl.CLAVE_UMBRAL, getattr(cliente, "clave", None)))
    if cfg["proveedor"] == "gemini":
        cliente.info_modelo()
    avisar("P1U %s: %d caso(s), escenario %s, deadline fijo %d ms, umbral inicial %d ms, modelo %s. Carpeta: %s"
           % (cfg["nombre"], cfg["repeticiones"], cfg["escenario_corto"], cfg["deadline_fijo"],
              cfg["umbral_inicial"], cfg["modelo"], d))
    casos, detenido = [], False
    for n in range(1, cfg["repeticiones"] + 1):
        dir_caso = d / ("caso_c%02d" % n)
        if (d / "DETENER").exists():
            avisar("Se pidio detener P1U: no se ejecutan mas casos.")
            detenido = True
            casos.append(pl.leer_json(dir_caso / "caso.json") or {"caso": n, "categoria": None})
            continue
        casos.append(ejecutar_caso(cfg, n, dir_caso, lanzador, cliente, avisar))
        escribir_salidas(d, cfg, casos)
    escribir_salidas(d, cfg, casos)
    por_cat = {}
    for c in casos:
        por_cat[c.get("categoria")] = por_cat.get(c.get("categoria"), 0) + 1
    return {"carpeta": str(d), "casos": casos, "por_categoria": por_cat, "detenido": detenido,
            "tabla": str(d / "p1u_tabla.md"), "csv": str(d / "p1u_casos.csv")}


def simular(config=None, retomar=None, avisar=print):
    cfg, d, nueva = preparar(config, retomar)
    avisar("SIMULACION de P1U (no se corre nada). Carpeta: %s%s" % (d, "" if nueva else " (se retoma)"))
    avisar("Escenario %s; deadline fijo %d ms; umbral inicial %d ms; LLM %s (%s) en [%d, %d] ms; plantilla %s"
           % (cfg["escenario_corto"], cfg["deadline_fijo"], cfg["umbral_inicial"], cfg["modelo"], cfg["proveedor"],
              cfg["minimo_umbral"], cfg["techo_umbral"], cfg["plantilla"]))
    plan = []
    for n in range(1, cfg["repeticiones"] + 1):
        e_ini, e_llm = etiquetas(cfg, n)
        plan.append({"caso": n, "inicial": e_ini, "con_llm": e_llm})
        avisar("  caso %d: corridas/%s (umbral %d) -> LLM -> corridas/%s (umbral del LLM)"
               % (n, e_ini, cfg["umbral_inicial"], e_llm))
    return plan


def main(argv=None):
    p = argparse.ArgumentParser(description="P1 con UMBRAL_CONFIRMACION_MS (DEADLINE_MS fijo).")
    p.add_argument("--config", help="JSON con la configuracion (claves de DEFECTOS)")
    p.add_argument("--retomar", help="carpeta de una ejecucion anterior (corridas/_p1u/<nombre>_<fecha>)")
    p.add_argument("--simular", action="store_true")
    a = p.parse_args(argv)
    if bool(a.config) == bool(a.retomar):
        p.error("usar --config o --retomar (uno de los dos)")
    try:
        datos = None
        if a.config:
            with open(a.config, encoding="utf-8") as f:
                datos = json.load(f)
        if a.simular:
            simular(datos, a.retomar)
        else:
            ejecutar_p1u(datos, retomar=a.retomar)
        return 0
    except (ValueError, RuntimeError, pl.ErrorLote, OSError) as e:
        print("ERROR: %s" % e, file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
