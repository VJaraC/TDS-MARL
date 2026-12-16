"""Miradas decididas por el LLM: lo comun a P2 y P3 en la Fase 2 (llm/BITACORA_GEMINI.md, F2).

Reemplaza al disparador fijo (N = 40 / 150 / 400). Por caso:
  consulta 1 (primera)   antes de lanzar JADE: el LLM dice en cuantas negociaciones cerradas mirar por primera vez;
  consultas 2, 3, ...    miradas: con el resumen de todas las cerradas hasta ahi, recomienda el deadline y dice en
                         cuantas mas volver a mirar (volver_a_mirar_en), o null para no mirar mas.
Tope: max_consultas llamadas por caso, contada la primera. Los reintentos por respuesta invalida son parte de una
misma consulta. En la ultima consulta el deadline se aplica igual; solo se deja de mirar.

Entrada de cada mirada (entrada_miradas, la misma en toda la corrida):
  "resumen"  (defecto) el resumen JSON de todas las cerradas;
  "csv"      el CSV crudo hasta la ultima cerrada de la mirada, mas un JSON corto con lo que el CSV no trae.
             ventana_csv: "todo" (desde la primera) o K (las ultimas K). columnas_csv: None = las del archivo, o una
             lista (resumen_logs.recortar_csv). El CSV enviado queda en negociaciones.csv (negociaciones_2.csv, ...).
En los dos modos se escribe resumen.json, para poder compararlos. La primera consulta no cambia.

caso.json: "consulta_inicial", "disparos" (una entrada por mirada) y "fin_miradas": {"motivo", "consulta", "n_vistas",
"pedido" (volver_a_mirar_en que no se uso), "mirada_pendiente_en"}. Motivos:
  llm_null               el LLM respondio null
  tope_consultas         se llego a max_consultas
  reinicio               P3 cambio el deadline (una sola vez)
  cambio_no_confirmado   P2 escribio un cambio y Java no lo confirmo
  corrida_termino        la corrida termino antes de la mirada pendiente (o antes de aplicar el cambio pedido)
  interrumpido           Ctrl-C
"""
import csv
import os
import time
from pathlib import Path

from llm import cliente_llm as cl
from llm import pipelines as pl
from llm import resumen_logs as rl

COLUMNAS_LLM = ["entrada_miradas", "ventana_csv", "primera_mirada_en", "consultas", "miradas", "max_consultas", "miradas_en", "fin_miradas", "llm_modelo",
                "llm_plantilla_version", "llm_recomendacion", "llm_deadline_aplicado_ms", "llm_origen_deadline", "llm_uso_respaldo",
                "n_respaldos", "llm_motivo_respaldo", "llm_n_intentos", "llm_latencia_ms", "llm_reintentos_api",
                "llm_reintentos_api_espera_s"]
COLUMNAS_MIRADAS = ["caso", "consulta", "tipo", "n_vistas", "negociaciones_leidas", "segundos_desde_lanzamiento",
                    "deadline_vigente_ms", "llm_recomendacion", "llm_deadline_aplicado_ms", "llm_origen_deadline", "accion",
                    "llm_volver_a_mirar_en", "llm_volver_a_mirar_aplicado", "proxima_mirada_en", "fin_miradas",
                    "llm_uso_respaldo", "llm_motivo_respaldo", "llm_n_intentos", "llm_latencia_ms",
                    "entrada", "filas_csv", "entrada_caracteres", "llm_tokens_prompt_total",
                    "llm_reintentos_api", "llm_costo_usd_estimado", "llm_plantilla_version", "llm_justificacion"]


# ───────────────────────── durante el caso ─────────────────────────

def datos_comunes_caso(cfg):
    """Campos de caso.json sobre las miradas, iguales en P2 y P3."""
    def plantilla(k):
        ruta = cfg[k + "_ruta"]
        return {"archivo": os.path.relpath(ruta, str(pl.REPO)).replace("\\", "/"),
                "version": cl.leer_version_plantilla(ruta)}
    return {"max_consultas": cfg["max_consultas"], "primera_mirada_respaldo": cfg["primera_mirada_respaldo"],
            "entrada_miradas": cfg["entrada_miradas"], "ventana_csv": cfg["ventana_csv"],
            "columnas_csv": cfg["columnas_csv"], "plantilla": plantilla("plantilla"), "plantilla_primera": plantilla("plantilla_primera"),
            "consulta_inicial": None, "fin_miradas": None}


def consultas_json(cfg, actual):
    """Lo que se le informa al LLM del tope. restantes = las que puede hacer despues de esta; sin los reintentos."""
    return rl.serializar({"maximo": cfg["max_consultas"], "actual": actual, "restantes": cfg["max_consultas"] - actual})


def primera_consulta(cfg, caso, cliente, avisar=print):
    """Consulta 1, antes de lanzar JADE. Devuelve las negociaciones cerradas de la primera mirada (la del LLM o el
    respaldo) y deja la llamada en caso["consulta_inicial"]."""
    n, vigente = caso["caso"], cfg["deadline_inicial"]
    cliente.pid_java = None                              # todavia no hay JVM
    datos = {"escenario": {x: caso["escenario_resumen"][x] for x in ("archivo", "palas", "camiones")},
             "deadline_ms": vigente}
    r = cliente.recomendar(datos, vigente, contexto={"pipeline": caso["pipeline"], "caso": n, "disparo": 0,
                                                     "consulta": 1, "nombre": cfg["nombre"]},
                           mirada=cl.PRIMERA, respaldo_mirada=cfg["primera_mirada_respaldo"],
                           variables={"consultas_json": consultas_json(cfg, 1)})
    en = r["llm_volver_a_mirar_aplicado"]
    caso["consulta_inicial"] = {"consulta": 1, "llm": r, "primera_mirada_en": en}
    avisar("Caso %d: primera consulta: se mira al cerrar %d negociaciones%s" % (
        n, en, " (RESPALDO: %s)" % r["llm_motivo_respaldo"] if r["llm_uso_respaldo"] else ""))
    return en


def entrada_csv(cfg, dir_caso, k, negs, resumen, ruta, vigente, cambios):
    """({registros_csv, datos_json}, registro) de la mirada k en modo "csv"; escribe negociaciones.csv (o _k)."""
    ventana = cfg["ventana_csv"]
    enviadas = negs if ventana == "todo" else negs[-ventana:]
    texto = rl.recortar_csv(ruta, enviadas, vigente, cfg["columnas_csv"], cambios)
    datos = {"escenario": resumen["escenario"], "deadline_ms": vigente,
             "parametros_negociacion": resumen["parametros_negociacion"],
             "negociaciones_cerradas": len(negs), "filas_csv": len(enviadas)}
    if "historial_deadline" in resumen:
        datos["historial_deadline"] = resumen["historial_deadline"]
    archivo = "negociaciones.csv" if k == 1 else "negociaciones_%d.csv" % k
    with open(Path(dir_caso) / archivo, "w", encoding="utf-8", newline="") as f:
        f.write(texto + "\n")
    return ({"registros_csv": texto, "datos_json": rl.serializar(datos)},
            {"modo": "csv", "archivo": archivo, "filas": len(enviadas), "caracteres": len(texto),
             "columnas": texto.split("\n", 1)[0]})


def armar_disparo(cfg, caso, dir_caso, negs, d, ctx, vigente, pre, cambios=None):
    """(resumen, disparo, variables) de una mirada: escribe resumen.json (resumen_2.json, ...) y, en modo "csv", el
    CSV enviado; arma su registro y las variables de la plantilla."""
    k = len(caso["disparos"]) + 1
    cfg_log = ctx.get("config_log")
    ts = time.time()
    resumen = rl.resumir(negs, vigente, escenario={x: caso["escenario_resumen"][x]
                                                   for x in ("archivo", "palas", "camiones")},
                         parametros=cfg_log["parametros"] if cfg_log else None, motivo_fin="en_curso",
                         cambios=cambios, respuestas=rl.respuestas_en_curso(ctx.get("ruta_mensajes"), negs))
    archivo = "resumen.json" if k == 1 else "resumen_%d.json" % k
    pl.escribir_json(Path(dir_caso) / archivo, resumen)
    variables = {"consultas_json": consultas_json(cfg, k + 1), "regla_cambio": cfg["regla_cambio"]}
    entrada = {"modo": "resumen", "archivo": archivo, "filas": None,
               "caracteres": len(rl.serializar(resumen))}
    if cfg["entrada_miradas"] == "csv":
        del_csv, entrada = entrada_csv(cfg, dir_caso, k, negs, resumen, ctx["csv"], vigente, cambios)
        variables.update(del_csv)
    disparo = {"numero": k, "consulta": k + 1, "entrada": entrada, "deadline_vigente_ms": vigente,
               "n_vistas": d["n_vistas"], "negociaciones_leidas": d["negociaciones_leidas"],
               "segundos_desde_lanzamiento": d["segundos_desde_lanzamiento"],
               "fin_ultima_ms": d["fin_ultima_ms"], "hora_deteccion_ms": d["hora_deteccion_ms"],
               "resumen": {"archivo": archivo, "negociaciones_vistas": resumen["cobertura"]["negociaciones_vistas"],
                           "motivo_fin_negociacion": resumen["motivo_fin_negociacion"],
                           "parametros_desde_log": cfg_log is not None,
                           "tamano": rl.tamano_resumen(resumen), "tiempo_s": round(time.time() - ts, 3)},
               "pid_java": ctx.get("pid"),
               # con keep_alive el modelo sigue cargado solo un rato despues de precalentar
               "segundos_desde_precalentamiento": round((time.time() * 1000 - pre["inicio_epoch_ms"]) / 1000.0, 1)
               if pre and pre.get("inicio_epoch_ms") else None}
    return resumen, disparo, variables


def consultar(cfg, caso, cliente, resumen, disparo, variables, etiqueta_corrida):
    """Llama al LLM en una mirada (medicion diferida) y agrega el disparo al caso. Respaldo: el deadline vigente y
    el ultimo intervalo usado."""
    previa = caso["disparos"][-1]["llm"] if caso["disparos"] else caso["consulta_inicial"]["llm"]
    r = cliente.recomendar(resumen, disparo["deadline_vigente_ms"],
                           contexto={"pipeline": caso["pipeline"], "caso": caso["caso"], "disparo": disparo["numero"],
                                     "consulta": disparo["consulta"], "corrida": etiqueta_corrida,
                                     "nombre": cfg["nombre"]},
                           diferir_cierre=True, mirada=cl.SIGUIENTE,
                           respaldo_mirada=previa["llm_volver_a_mirar_aplicado"], variables=variables)
    disparo["llm"] = r
    caso["disparos"].append(disparo)
    return r


def decidir_siguiente(cfg, caso, disparo, terminar=None):
    """Negociaciones hasta la proxima mirada, o None si no se mira mas (motivo en caso["fin_miradas"]).
    terminar: motivo por el que el pipeline ya no debe mirar (P3 "reinicio", P2 "cambio_no_confirmado")."""
    pedido = disparo["llm"]["llm_volver_a_mirar_aplicado"]
    motivo = terminar
    if motivo is None and pedido is None:
        motivo = "llm_null"
    if motivo is None and disparo["consulta"] >= cfg["max_consultas"]:
        motivo = "tope_consultas"
    disparo["proxima_mirada_en"] = None if motivo else disparo["n_vistas"] + pedido
    if motivo:
        caso["fin_miradas"] = {"motivo": motivo, "consulta": disparo["consulta"], "n_vistas": disparo["n_vistas"],
                               "pedido": pedido, "mirada_pendiente_en": None}
        return None
    return pedido


def texto_siguiente(caso, disparo):
    """Para los avisos: cuando se vuelve a mirar, o por que no."""
    if disparo.get("proxima_mirada_en") is not None:
        return "vuelve a mirar en %d" % disparo["proxima_mirada_en"]
    motivo = caso["fin_miradas"]["motivo"]
    if motivo == "llm_null":
        return "el LLM no quiere mirar mas"
    if motivo == "tope_consultas":
        return "TOPE de %d consultas: no se mira mas" % caso["max_consultas"]
    return "no se mira mas (%s)" % motivo


def cerrar_miradas(caso, categoria=None):
    """Al cerrar el caso: si nada detuvo las miradas, la corrida termino (o se interrumpio) antes de la siguiente."""
    if caso.get("fin_miradas") is None and caso.get("consulta_inicial"):
        u = caso["disparos"][-1] if caso["disparos"] else None
        caso["fin_miradas"] = {
            "motivo": "interrumpido" if categoria == "interrumpido" else "corrida_termino",
            "consulta": u["consulta"] if u else 1, "n_vistas": u["n_vistas"] if u else None,
            "pedido": None,
            "mirada_pendiente_en": u.get("proxima_mirada_en") if u else caso["consulta_inicial"]["primera_mirada_en"]}


# ───────────────────────── salidas ─────────────────────────

def consultas_de(caso):
    """Resultados del LLM de todas las consultas del caso, en orden (la primera incluida)."""
    ini = caso.get("consulta_inicial")
    return ([ini["llm"]] if ini else []) + [d["llm"] for d in caso.get("disparos") or []]


def _total(valores):
    v = [x for x in valores if x is not None]
    return round(sum(v), 3) if v else None


def campos_llm(caso):
    """Columnas del LLM en p2_casos.csv y p3_casos.csv. llm_recomendacion y llm_deadline_aplicado_ms son de la ULTIMA
    mirada; intentos, latencia y reintentos de la API suman todas las consultas (la primera incluida);
    llm_uso_respaldo = alguna consulta uso el respaldo (n_respaldos dice cuantas)."""
    rs = consultas_de(caso)
    ds = caso.get("disparos") or []
    ult = ds[-1]["llm"] if ds else {}
    respaldos = [(i, x["llm_motivo_respaldo"]) for i, x in enumerate(rs, 1) if x["llm_uso_respaldo"]]
    csv_ = caso.get("entrada_miradas") == "csv"
    return {"entrada_miradas": caso.get("entrada_miradas"), "ventana_csv": caso.get("ventana_csv") if csv_ else None,
            "primera_mirada_en": (caso.get("consulta_inicial") or {}).get("primera_mirada_en"),
            "consultas": len(rs), "miradas": len(ds), "max_consultas": caso.get("max_consultas"),
            "miradas_en": ">".join(str(d["n_vistas"]) for d in ds) or None,
            "fin_miradas": (caso.get("fin_miradas") or {}).get("motivo"),
            "llm_modelo": rs[0].get("llm_modelo") if rs else None,
            "llm_plantilla_version": (caso.get("plantilla") or {}).get("version") if rs else None,
            "llm_recomendacion": ult.get("llm_recomendacion"),
            "llm_deadline_aplicado_ms": ult.get("llm_deadline_aplicado_ms"),
            "llm_origen_deadline": ult.get("llm_origen_deadline"),
            "llm_uso_respaldo": bool(respaldos) if rs else None, "n_respaldos": len(respaldos) if rs else None,
            "llm_motivo_respaldo": " | ".join("consulta %d: %s" % x for x in respaldos) or None,
            "llm_n_intentos": _total(x.get("llm_n_intentos") for x in rs),
            "llm_latencia_ms": _total(x.get("llm_latencia_ms") for x in rs),
            "llm_reintentos_api": _total(x.get("llm_reintentos_api") for x in rs),
            "llm_reintentos_api_espera_s": _total(x.get("llm_reintentos_api_espera_s") for x in rs)}


def filas_miradas(caso):
    """Una fila (COLUMNAS_MIRADAS) por consulta al LLM del caso."""
    consultas = []
    ini = caso.get("consulta_inicial")
    if ini:
        consultas.append(dict(ini, tipo=cl.PRIMERA, proxima_mirada_en=ini["primera_mirada_en"],
                              deadline_vigente_ms=caso["deadline_inicial_ms"],
                              llm_deadline_aplicado_ms=None))          # esta consulta no decide el deadline
    consultas += [dict(d, tipo=cl.SIGUIENTE) for d in caso.get("disparos") or []]
    fin = caso.get("fin_miradas") or {}
    filas = []
    for c in consultas:
        f = {k: c[k] if k in c else c["llm"].get(k) for k in COLUMNAS_MIRADAS}
        e = c.get("entrada") or {}                        # la primera consulta no lleva registros
        f.update(entrada=e.get("modo"), filas_csv=e.get("filas"), entrada_caracteres=e.get("caracteres"))
        f.update(caso=caso["caso"], fin_miradas=fin.get("motivo") if c["consulta"] == fin.get("consulta") else None)
        filas.append(f)
    return filas


def escribir_filas(ruta, columnas, filas):
    tmp = Path(str(ruta) + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        for x in filas:
            w.writerow({k: ("" if x.get(k) is None else x.get(k)) for k in columnas})
    os.replace(tmp, ruta)


def escribir_miradas(ruta, casos):
    escribir_filas(ruta, COLUMNAS_MIRADAS, [f for c in casos for f in filas_miradas(c)])
