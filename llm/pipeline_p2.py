"""Pipeline P2 (ajuste en vivo), Fase 2: el LLM decide cuando mirar la corrida y puede cambiar DEADLINE_MS varias
veces. Cada cambio se aplica EN LA MISMA CORRIDA (sin detenerla) a las negociaciones que empiezan despues.

Por caso (repeticion), siempre con una corrida NUEVA:
  1. primera consulta, ANTES de lanzar JADE, igual que P3: el LLM elige cuando mirar por primera vez;
  2. corrida con el deadline vigente (deadline_inicial, defecto 5000), SIN tope de la negociacion inicial y
     con USAR_PLAN_INICIAL_FIJO = false (fijo en Java), lanzada con -Dtds.archivoDeadline=<archivo> para
     que Java (src/DeadlineEnVivo.java) vigile ese archivo;
  3. en cada mirada: resumen de todas las cerradas hasta ahi y recomendacion del LLM (deadline y
     volver_a_mirar_en), igual que P3. Despues de un cambio, el resumen trae "historial_deadline" y compara cada
     negociacion con el deadline con que empezo (resumen_logs.resumir, cambios);
  4. si el deadline aplicado es EXACTAMENTE el vigente: no se escribe nada ("sin cambio");
  5. si es distinto: se escribe el valor en el archivo (temporal + renombrar) y se espera la linea NUEVA de Java
     "[DeadlineEnVivo] cambio aplicado: deadline_ms V -> A epoch_ms=..." (hasta espera_confirmacion_s). La
     corrida NO se detiene. Si Java no confirma: categoria cambio_no_confirmado y no se mira mas. Si la corrida
     termino mientras respondia el LLM, el cambio no se aplica y queda como "cambio_tarde" (no es una falla);
  6. sin tope de cambios. Se deja de mirar con null o al llegar a max_consultas (ver llm/miradas.py);
  7. al terminar, P2 analiza messages.csv (la pala anota el deadline de cada negociacion al iniciarla,
     ShovelAgent.java:424): cuantas negociaciones con cada deadline y, por cada cambio, la primera con el valor nuevo por pala,
     las abiertas al momento del cambio (terminan con el valor viejo) y las que empezaron cerca del cambio
     ("mezcladas": la pala lee DEADLINE_MS tres veces al iniciar, :412, :424 y :461; si el cambio cae entre
     esas lecturas, la negociacion usa dos valores. Se acepta y se marca, decision del usuario, E36);
  8. el plan de P2 es el de la (unica) corrida.

Salida: corridas/_p2/<nombre>_<fecha_hora>/
  p2_config.json          configuracion completa (con defectos) e inicio
  caso_cNN/caso.json      todo el caso: corrida (con verificacion de configuracion.json: deadline_ms inicial
                          y deadline_cambios), miradas, LLM, los cambios y su analisis, categoria
  caso_cNN/negociaciones.csv   (solo con entrada_miradas = "csv") el CSV enviado en cada mirada (_2, _3, ...)
  caso_cNN/resumen.json   el resumen de la primera mirada (resumen_2.json, ... las siguientes)
  caso_cNN/deadline_en_vivo.txt   el archivo que vigila Java (solo si hubo cambio)
  caso_cNN/jade/          lote de la corrida: log de Java y corrida.json
  llm_registro.json       todas las llamadas al LLM (formato de cliente_llm.Registro)
  p2_casos.csv            una fila por caso (que significa cada columna del LLM: miradas.campos_llm)
  p2_miradas.csv          una fila por consulta al LLM
  p2_tabla.md             resumen de los casos
La corrida queda en corridas/p2_<escenario>_<nombre>_cNN_r01/.

Categorias:
  cambio                   el LLM cambio el deadline una o mas veces, Java aplico todos los cambios y la corrida
                           es valida
  cambio_respaldo          algun cambio lo puso el respaldo, no el LLM (vigente menor que 2001 -> 5000): no
                           cuenta como acierto del LLM
  sin_cambio               el LLM mantuvo el deadline vigente; la corrida siguio y es valida
  sin_cambio_respaldo      todas las miradas usaron el respaldo (deadline vigente); la corrida siguio
  sin_disparo              la corrida termino antes de la primera mirada
  fallida                  la corrida termino sin resumen_plan.json
  cambio_no_confirmado     se escribio el cambio pero Java no lo confirmo en el log
  no_valida                la corrida no es valida (NO VALIDA o con solapes)
  configuracion_no_verificada   configuracion.json no muestra lo pedido (deadline inicial, cambios, tope)
  puertos_ocupados         los puertos de JADE estaban ocupados antes de lanzar (no se lanza: se informa)
  interrumpido             Ctrl-C (se termino la JVM)

Detener despues del caso en curso: crear el archivo DETENER en la carpeta de P2.

Uso:
  python -m llm.pipeline_p2 --escenario pequeno --repeticiones 1 --nombre prueba
  python -m llm.pipeline_p2 --config p2.json            (claves: ver DEFECTOS)
  python -m llm.pipeline_p2 --escenario pequeno --simular   (muestra que haria, sin ejecutar)
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm import cliente_llm as cl  # noqa: E402
from llm import comparar_modelos as cm  # noqa: E402
from llm import miradas as mi  # noqa: E402
from llm import pipeline_p3 as p3  # noqa: E402
from llm import pipelines as pl  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402

MARGEN_TARDE_S = 0.5                      # si la JVM termina antes de esto tras escribir, Java (que lee cada 200 ms)
                                          # no alcanzo a ver el cambio: "cambio_tarde", no "no confirmado"
VERSION_P2 = 2                            # 2 = Fase 2: sin disparador fijo ni tope de cambios (bitacora Gemini, F2)
PROPIEDAD_ARCHIVO = "tds.archivoDeadline"  # src/DeadlineEnVivo.java
ARCHIVO_DEADLINE = "deadline_en_vivo.txt"
N_POR_ESCENARIO = p3.N_POR_ESCENARIO
MODELO_POR_DEFECTO = p3.MODELO_POR_DEFECTO
# Lo mismo que P3 salvo max_reinicios (P2 no reinicia), mas lo propio de P2.
DEFECTOS = {k: v for k, v in p3.DEFECTOS.items() if k != "max_reinicios"}
DEFECTOS.update({
    "salida": None,                       # None = corridas/_p2
    "espera_confirmacion_s": 10,          # espera maxima a la linea "cambio aplicado" de Java
    "margen_mezcla_ms": 1000,             # negociaciones que empiezan a menos de esto del cambio: "cerca"
})
CATEGORIAS = ("cambio", "cambio_respaldo", "sin_cambio", "sin_cambio_respaldo", "sin_disparo", "fallida",
              "cambio_no_confirmado", "no_valida", "configuracion_no_verificada", "puertos_ocupados", "interrumpido")
DESCRIPCION = {
    "cambio": "el LLM cambio el deadline, Java aplico todos los cambios en vivo y la corrida es valida",
    "cambio_respaldo": "algun cambio de deadline lo puso el respaldo, no el LLM; corrida valida",
    "sin_cambio": "el LLM mantuvo el deadline vigente; la corrida siguio y es valida",
    "sin_cambio_respaldo": "todas las miradas usaron el respaldo (deadline vigente); la corrida siguio",
    "sin_disparo": "la corrida termino antes de la primera mirada",
    "fallida": "la corrida termino sin resumen_plan.json",
    "cambio_no_confirmado": "se escribio el cambio pero Java no lo confirmo en el log",
    "no_valida": "la corrida no es valida (NO VALIDA, con solapes o plan vacio)",
    "configuracion_no_verificada": "configuracion.json no muestra lo pedido",
    "puertos_ocupados": "puertos de JADE ocupados antes de lanzar",
    "interrumpido": "Ctrl-C",
}
MARCA_VIGILANDO = "[DeadlineEnVivo] vigilando "
RE_APLICADO = re.compile(r"\[DeadlineEnVivo\] cambio aplicado: deadline_ms (\d+) -> (\d+) epoch_ms=(\d+)")
RE_OTRA = re.compile(r"\[DeadlineEnVivo\] (sin cambio|valor invalido)[^\n]*")


# ───────────────────────── configuracion ─────────────────────────

def validar_config_p2(datos):
    """Configuracion completa (con defectos) o ValueError con TODOS los errores."""
    if not isinstance(datos, dict):
        raise ValueError("la configuracion de P2 debe ser un objeto JSON")
    errores = []
    desconocidas = sorted(set(datos) - set(DEFECTOS))
    if desconocidas:
        errores.append("claves desconocidas: %s" % desconocidas)
    comunes = {k: v for k, v in datos.items() if k in p3.DEFECTOS and k != "max_reinicios"}
    c = None
    try:
        c = p3.validar_config_p3(comunes, reinicia=False)
    except ValueError as e:
        errores.extend(l[4:] for l in str(e).splitlines()[1:])
    propios = dict(DEFECTOS)
    propios.update({k: v for k, v in datos.items() if k in DEFECTOS})
    v = propios["espera_confirmacion_s"]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
        errores.append("'espera_confirmacion_s' debe ser un numero > 0")
    v = propios["margen_mezcla_ms"]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
        errores.append("'margen_mezcla_ms' debe ser un numero >= 0")
    if errores:
        raise ValueError("la configuracion de P2 tiene errores:\n  - " + "\n  - ".join(errores))
    c.pop("max_reinicios", None)
    c.update({k: propios[k] for k in ("espera_confirmacion_s", "margen_mezcla_ms")})
    return c


def nombre_corrida(cfg, n):
    """Nombre de la corrida del caso n (correr_lote agrega _r01)."""
    return "p2_%s_%s_c%02d" % (cfg["escenario_corto"], cfg["nombre"], n)


def etiqueta(cfg, n):
    return nombre_corrida(cfg, n) + "_r01"


# ───────────────────────── cambio en vivo ─────────────────────────

def escribir_deadline(ruta, valor, intentos=20):
    """Escribe el valor de una vez (temporal + renombrar), para que Java nunca lea el archivo a medias.
    En Windows el renombrar puede fallar si Java justo lo esta leyendo: se reintenta."""
    ruta = Path(ruta)
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text("%d\n" % valor, encoding="utf-8")
    for i in range(intentos):
        try:
            os.replace(str(tmp), str(ruta))
            return int(time.time() * 1000)
        except PermissionError:
            if i == intentos - 1:
                raise
            time.sleep(0.05)


def contar_aplicados(log):
    """Lineas "cambio aplicado" que ya trae el log (para esperar_confirmacion)."""
    return len(RE_APLICADO.findall(pl._leer_texto(log)))


def esperar_confirmacion(log, vigente, nuevo, espera_s, intervalo_s=0.1, previos=0, viva=None):
    """Espera en el log de Java la linea del cambio vigente -> nuevo, sin contar las primeras `previos` lineas de
    cambio: si el LLM vuelve a un valor ya usado (5000 -> 8000 -> 5000 -> 8000), la linea del primer cambio no
    confirma el tercero. viva(): si la JVM termina, no se espera mas. Devuelve
    {"confirmado", "epoch_ms_java", "linea", "otras_lineas", "segundos_espera"}."""
    t0 = time.time()
    while True:
        termino = viva is not None and not viva()          # antes de leer: asi se ven sus ultimas lineas
        texto = pl._leer_texto(log)
        for m in list(RE_APLICADO.finditer(texto))[previos:]:
            if int(m.group(1)) == vigente and int(m.group(2)) == nuevo:
                return {"confirmado": True, "epoch_ms_java": int(m.group(3)), "linea": m.group(0),
                        "otras_lineas": [x.group(0) for x in RE_OTRA.finditer(texto)],
                        "segundos_espera": round(time.time() - t0, 2)}
        if termino or time.time() - t0 >= espera_s:
            return {"confirmado": False, "epoch_ms_java": None, "linea": None,
                    "otras_lineas": [x.group(0) for x in RE_OTRA.finditer(texto)],
                    "segundos_espera": round(time.time() - t0, 2)}
        time.sleep(intervalo_s)


def leer_lineas_java(log):
    """Lineas [DeadlineEnVivo] del log: {"vigilando", "aplicados": [{de, a, epoch_ms}], "otras"}."""
    texto = pl._leer_texto(log)
    return {"vigilando": MARCA_VIGILANDO in texto,
            "aplicados": [{"de": int(m.group(1)), "a": int(m.group(2)), "epoch_ms": int(m.group(3))}
                          for m in RE_APLICADO.finditer(texto)],
            "otras": [x.group(0) for x in RE_OTRA.finditer(texto)]}


def verificar_p2(carpeta, deadline_inicial, cambios_esperados):
    """verificar_configuracion (deadline_ms = el INICIAL, tope null, plan fijo false) mas deadline_cambios: la
    lista completa de {de, a}, en orden, igual a cambios_esperados [(de, a), ...] ([] si no hubo)."""
    v = pl.verificar_configuracion(carpeta, deadline_inicial, None)
    v["fuente"] = "configuracion.json"
    cfg = pl.leer_json(Path(carpeta) / "configuracion.json")
    if cfg is None:
        v["deadline_cambios"] = None
        return v
    cambios = cfg.get("deadline_cambios")
    v["deadline_cambios"] = cambios
    if not isinstance(cambios, list):
        v["problemas"].append("configuracion.json no trae deadline_cambios (lista)")
    elif [(c.get("de"), c.get("a")) for c in cambios] != list(cambios_esperados):
        v["problemas"].append("deadline_cambios = %s, se esperaba %s" % (
            json.dumps(cambios), ", ".join("%d -> %d" % x for x in cambios_esperados) or "[]"))
    v["ok"] = not v["problemas"]
    return v


# ───────────────────────── analisis del cambio (messages.csv) ─────────────────────────

RE_DECLARADO = re.compile(r"deadline:\s*(.*?)\s*\((\d+) ms\)")
RE_CNP = re.compile(r"CNP-(\d{12,})")


def _epoch_local(texto, formato):
    return int(datetime.strptime(texto, formato).timestamp() * 1000)


def leer_inicios(ruta_messages):
    """Negociaciones iniciadas segun messages.csv (filas "Iniciando negociacion", ShovelAgent.java:416-425):
    lista de {"pala", "conversacion", "inicio_ms", "declarado_ms", "limite_s_ms"} en el orden del archivo.
    inicio_ms: el de conversationId (System.currentTimeMillis() justo despues de leer DEADLINE_MS en :412) o,
    si no lo trae, la hora de la fila. limite_s_ms: la fecha limite del CFP (Date.toString, sin
    milisegundos) en ms locales, o None si no se puede leer."""
    out = []
    with open(ruta_messages, encoding="utf-8", errors="replace", newline="") as f:
        lector = csv.reader(f)
        next(lector, None)
        for fila in lector:
            if len(fila) < 8 or fila[2].strip() != "Iniciando negociacion":
                continue
            m = RE_DECLARADO.search(fila[7])
            if not m:
                continue
            cnp = RE_CNP.search(fila[6])
            try:
                inicio = int(cnp.group(1)) if cnp else _epoch_local(fila[0].strip(), "%Y-%m-%d %H:%M:%S.%f")
            except ValueError:
                continue
            limite = None
            partes = m.group(1).split()
            if len(partes) == 6:              # "Tue Dec 08 18:09:58 CLST 2026": la zona se ignora (hora local)
                try:
                    limite = _epoch_local(" ".join(partes[1:4] + partes[5:]), "%b %d %H:%M:%S %Y")
                except ValueError:
                    limite = None
            out.append({"pala": fila[1].strip(), "conversacion": fila[6].strip(), "inicio_ms": inicio,
                        "declarado_ms": int(m.group(2)), "limite_s_ms": limite})
    return out


def _valor_de_limite(x, de, a):
    """De / a segun la fecha limite del CFP (lectura de :412): el que cae mas cerca del centro del segundo.
    None si no se puede leer o si de y a estan a menos de 1,5 s (el segundo no alcanza para distinguirlos)."""
    if x["limite_s_ms"] is None or abs(a - de) < 1500:
        return None
    estimado = x["limite_s_ms"] + 500 - x["inicio_ms"]
    return de if abs(estimado - de) <= abs(estimado - a) else a


def analizar_cambios(ruta_messages, ruta_negociaciones, cambios, margen_ms):
    """Analisis de todos los cambios de la corrida (los de Java, en orden): las cuentas de la corrida completa y, en
    "cambios", el analizar_cambio de cada uno, limitado al tramo entre el cambio anterior y el siguiente."""
    res = analizar_cambio(ruta_messages, ruta_negociaciones, None, margen_ms)
    comunes = set(res)
    res["cambios"] = []
    for i, c in enumerate(cambios):
        an = analizar_cambio(ruta_messages, ruta_negociaciones, c, margen_ms,
                             desde_ms=cambios[i - 1]["epoch_ms"] if i else None,
                             hasta_ms=cambios[i + 1]["epoch_ms"] if i + 1 < len(cambios) else None)
        res["cambios"].append({k: v for k, v in an.items() if k not in comunes})
    return res


def analizar_cambio(ruta_messages, ruta_negociaciones, cambio, margen_ms, desde_ms=None, hasta_ms=None):
    """Que negociaciones usaron cada deadline. cambio = {"de", "a", "epoch_ms"} (el de Java) o None.
    desde_ms / hasta_ms: horas del cambio anterior y del siguiente; las negociaciones que empezaron fuera de ese
    tramo, o a menos de margen_ms de esos otros cambios, no se comparan con este (las abiertas se cuentan todas).

    Devuelve {"negociaciones_iniciadas", "por_deadline_declarado", y con cambio: "cerradas_al_cambio",
    "abiertas_al_cambio" (con su deadline declarado y, si cerraron por deadline, su duracion),
    "primera_con_nuevo_por_pala", "antes_con_otro_valor", "despues_con_otro_valor", "cerca_del_cambio"
    (las que empezaron a menos de margen_ms) y "mezcladas" (las cerca cuya fecha limite del CFP, :412, no
    calza con el deadline anotado, :424, o que cerraron por deadline con una duracion del otro valor, :461)}."""
    inicios = leer_inicios(ruta_messages)
    por_dl = {}
    for x in inicios:
        por_dl[str(x["declarado_ms"])] = por_dl.get(str(x["declarado_ms"]), 0) + 1
    res = {"archivo_mensajes": os.path.basename(str(ruta_messages)), "negociaciones_iniciadas": len(inicios),
           "por_deadline_declarado": por_dl}
    if cambio is None:
        return res
    de, a, e = cambio["de"], cambio["a"], cambio["epoch_ms"]
    negs = {}
    try:
        for n in rl.leer_negociaciones(str(ruta_negociaciones)):
            negs[n.conversacion] = n
    except (OSError, ValueError) as ex:
        res["aviso_negociaciones"] = "no se pudo leer %s: %r" % (ruta_negociaciones, ex)
    cerradas = sum(1 for n in negs.values() if n.fin_ms <= e)
    abiertas = []
    for x in inicios:
        n = negs.get(x["conversacion"])
        if x["inicio_ms"] < e and (n is None or n.fin_ms > e):
            d = {"conversacion": x["conversacion"], "pala": x["pala"], "inicio_ms": x["inicio_ms"],
                 "declarado_ms": x["declarado_ms"], "fin_ms": n.fin_ms if n else None,
                 "cerro_por_deadline": bool(n and n.motivo == rl.MOTIVO_CIERRE_DEADLINE),
                 "duracion_ms": n.duracion_ms if n else None}
            abiertas.append(d)
    primera = {}
    antes_otro, despues_otro, cerca, mezcladas = [], [], [], []
    for x in inicios:
        dt = x["inicio_ms"] - e
        if abs(dt) > margen_ms and ((desde_ms is not None and x["inicio_ms"] <= desde_ms + margen_ms)
                                    or (hasta_ms is not None and x["inicio_ms"] >= hasta_ms - margen_ms)):
            continue
        if dt > 0 and x["declarado_ms"] == a and x["pala"] not in primera:
            primera[x["pala"]] = {"conversacion": x["conversacion"], "inicio_ms": x["inicio_ms"],
                                  "segundos_despues_del_cambio": round(dt / 1000.0, 3)}
        if abs(dt) <= margen_ms:
            n = negs.get(x["conversacion"])
            lim = _valor_de_limite(x, de, a)
            espera = None
            if n is not None and n.motivo == rl.MOTIVO_CIERRE_DEADLINE:
                espera = de if abs(n.duracion_ms - de) <= abs(n.duracion_ms - a) else a
            d = {"conversacion": x["conversacion"], "pala": x["pala"], "ms_desde_el_cambio": dt,
                 "declarado_ms": x["declarado_ms"], "segun_fecha_limite_ms": lim, "segun_duracion_ms": espera}
            d["mezclada"] = any(v is not None and v != x["declarado_ms"] for v in (lim, espera))
            cerca.append(d)
            if d["mezclada"]:
                mezcladas.append(x["conversacion"])
        elif dt < 0 and x["declarado_ms"] != de:
            antes_otro.append(x["conversacion"])
        elif dt > 0 and x["declarado_ms"] != a:
            despues_otro.append(x["conversacion"])
    res.update({"cambio": dict(cambio), "margen_ms": margen_ms, "cerradas_al_cambio": cerradas,
                "abiertas_al_cambio": abiertas,
                "abiertas_con_valor_viejo": sum(1 for x in abiertas if x["declarado_ms"] == de),
                "primera_con_nuevo_por_pala": primera, "antes_con_otro_valor": antes_otro,
                "despues_con_otro_valor": despues_otro, "cerca_del_cambio": cerca, "mezcladas": mezcladas})
    return res


# ───────────────────────── un caso ─────────────────────────

def ejecutar_caso(cfg, n, dir_caso, lanzador, cliente, avisar=print):
    """Ejecuta el caso n. Devuelve el dict de caso.json. Ctrl-C: termina la JVM, guarda el caso como
    "interrumpido" y vuelve a lanzar KeyboardInterrupt."""
    dir_caso = Path(dir_caso)
    dir_caso.mkdir(parents=True, exist_ok=True)
    nombre = nombre_corrida(cfg, n)
    archivo_dl = (dir_caso / ARCHIVO_DEADLINE).resolve()
    if archivo_dl.exists():                    # Java aplicaria un valor viejo al arrancar
        archivo_dl.unlink()
    vigente = cfg["deadline_inicial"]
    caso = {"pipeline": "P2", "version_p2": VERSION_P2, "caso": n, "escenario": cfg["escenario_archivo"],
            "deadline_inicial_ms": vigente,
            "archivo_deadline": str(archivo_dl),
            "escenario_resumen": p3.escenario_del_owl(cfg), "inicio": pl.cl.ahora(),
            "inicio_epoch_ms": int(time.time() * 1000), "corridas": [], "disparos": [], "terminado": False}
    caso.update(mi.datos_comunes_caso(cfg))
    t0 = time.time()
    tiempos = caso.setdefault("tiempos", {})
    p3._guardar(dir_caso, caso)

    def cerrar_medicion():
        if cliente.cerrar_medicion():
            p3._guardar(dir_caso, caso)

    def cerrar(categoria, motivo=None):
        cerrar_medicion()
        mi.cerrar_miradas(caso, categoria)
        caso["categoria"] = categoria
        caso["motivo"] = motivo
        caso["fin"] = pl.cl.ahora()
        tiempos["caso_s"] = round(time.time() - t0, 1)
        caso["terminado"] = True
        _resumir_caso(caso)
        p3._guardar(dir_caso, caso)
        avisar("Caso %d: %s%s" % (n, categoria.upper(), " (%s)" % motivo if motivo else ""))
        return caso

    pre = None
    if cfg["precalentar"]:
        avisar("Caso %d: precalentando el modelo %s ..." % (n, cfg["modelo"]))
        pre = cliente.precalentar()
        if pre.get("precalentado") is False:
            avisar("AVISO: no se pudo precalentar (%s); la carga quedara dentro de la latencia." % pre["motivo"])
    caso["precalentamiento"] = pre
    tiempos["precalentamiento_ms"] = pre.get("tiempo_ms") if pre else None
    ti = time.perf_counter()
    cliente.info_modelo()                      # version y digest antes de lanzar (como P3, bitacora E34)
    tiempos["datos_modelo_ms"] = round((time.perf_counter() - ti) * 1000, 1)
    p3._guardar(dir_caso, caso)

    try:
        primera = mi.primera_consulta(cfg, caso, cliente, avisar)   # antes de lanzar: no gasta negociaciones
    except KeyboardInterrupt:
        cerrar("interrumpido", "Ctrl-C durante la primera consulta")
        raise
    p3._guardar(dir_caso, caso)
    cambios = []                               # los confirmados por Java, para el resumen de las miradas siguientes

    def al_disparar(negs, d, ctx):
        vigente = cambios[-1]["a"] if cambios else cfg["deadline_inicial"]
        resumen, disparo, variables = mi.armar_disparo(cfg, caso, dir_caso, negs, d, ctx, vigente, pre, cambios)
        avisar("Caso %d: mirada %d, %d negociaciones cerradas (%.0f s): pidiendo la recomendacion al LLM ..." % (
            n, disparo["numero"], d["n_vistas"], d["segundos_desde_lanzamiento"]))
        cliente.pid_java = ctx.get("pid")
        r = mi.consultar(cfg, caso, cliente, resumen, disparo, variables, nombre + "_r01")
        aplicado = r["llm_deadline_aplicado_ms"]
        disparo["cambia"] = aplicado != vigente
        if aplicado == vigente:
            disparo["cambio"] = {"accion": "sin_cambio", "valor_ms": aplicado}
            disparo["accion"] = "sin_cambio"
            siguiente = mi.decidir_siguiente(cfg, caso, disparo)
            p3._guardar(dir_caso, caso)
            cerrar_medicion()
            avisar("Caso %d: LLM -> %s ms%s (latencia %.1f s): sin cambio; %s" % (
                n, aplicado, " (RESPALDO: %s)" % r["llm_motivo_respaldo"] if r["llm_uso_respaldo"] else "",
                r["llm_latencia_ms"] / 1000.0, mi.texto_siguiente(caso, disparo)))
            return siguiente
        viva = ctx.get("viva") or (lambda: True)

        def tarde():
            """La corrida termino mientras respondia el LLM: no hay nada que cambiar y no es una falla de Java."""
            disparo["cambia"] = False
            disparo["cambio"] = {"accion": "tarde", "valor_ms": aplicado}
            disparo["accion"] = "cambio_tarde"
            mi.decidir_siguiente(cfg, caso, disparo, "corrida_termino")
            p3._guardar(dir_caso, caso)
            cerrar_medicion()
            avisar("Caso %d: LLM -> %s ms, pero la corrida termino antes de aplicarlo" % (n, aplicado))

        if not viva():
            return tarde()
        previos = contar_aplicados(ctx["log"])
        escrito = escribir_deadline(archivo_dl, aplicado)
        conf = esperar_confirmacion(ctx["log"], vigente, aplicado, cfg["espera_confirmacion_s"], previos=previos,
                                    viva=viva)
        if not conf["confirmado"] and not viva() and conf["segundos_espera"] < MARGEN_TARDE_S:
            return tarde()
        disparo["cambio"] = dict(conf, accion="escrito", de_ms=vigente, a_ms=aplicado, escrito_epoch_ms=escrito,
                                 ms_escrito_a_java=conf["epoch_ms_java"] - escrito if conf["confirmado"] else None,
                                 ms_deteccion_a_escrito=escrito - d["hora_deteccion_ms"])
        if conf["confirmado"]:
            cambios.append({"de": vigente, "a": aplicado, "epoch_ms": conf["epoch_ms_java"],
                            "negociaciones_cerradas": d["n_vistas"]})
        disparo["accion"] = "cambio" if conf["confirmado"] else "cambio_no_confirmado"
        siguiente = mi.decidir_siguiente(cfg, caso, disparo, None if conf["confirmado"] else "cambio_no_confirmado")
        p3._guardar(dir_caso, caso)
        cerrar_medicion()                      # despues de aplicar: VRAM y registro no atrasan el cambio
        avisar("Caso %d: LLM -> %s ms (latencia %.1f s): %s; %s" % (
            n, aplicado, r["llm_latencia_ms"] / 1000.0,
            "Java aplico el cambio en vivo (%.2f s despues de escribirlo)" % (conf["segundos_espera"])
            if conf["confirmado"] else "Java NO confirmo el cambio en %g s" % cfg["espera_confirmacion_s"],
            mi.texto_siguiente(caso, disparo)))
        return siguiente

    avisar("Caso %d: corrida %s con deadline %d ms (sin tope), primera mirada en %d, cambios en vivo por %s ..." % (
        n, nombre + "_r01", vigente, primera, archivo_dl.name))
    r = lanzador.correr(nombre, cfg["escenario_archivo"], {"deadline_ms": vigente}, dir_caso / "jade",
                        tope_negociacion_min=None, n_disparo=primera, al_disparar=al_disparar,
                        propiedades_extra=["-D%s=%s" % (PROPIEDAD_ARCHIVO, archivo_dl)])
    r["deadline_pedido_ms"] = vigente
    r["vigilada"] = True
    log = Path(r["dir_lote"]) / r["log"] if r.get("log") else None
    r["lineas_deadline_en_vivo"] = leer_lineas_java(log) if log else None
    sin_confirmar = [x["cambio"] for x in caso["disparos"] if x["accion"] == "cambio_no_confirmado"]
    esperados = [(c["de"], c["a"]) for c in cambios]
    if r["estado"] in pl.ESTADOS_CON_PLAN:
        r["verificacion"] = verificar_p2(r["carpeta"], vigente, esperados)
        if not (r["lineas_deadline_en_vivo"] or {}).get("vigilando"):
            r["verificacion"]["problemas"].append("el log no trae la linea '%s...' (Java no vigilo el archivo)"
                                                  % MARCA_VIGILANDO.strip())
            r["verificacion"]["ok"] = False
    elif r["estado"] != "puertos_ocupados":
        r["verificacion"] = pl.verificar_log_configuracion(r.get("config_log"), vigente, None)
    else:
        r["verificacion"] = None
    r["plan"] = pl.datos_plan(r["carpeta"]) if r["estado"] in pl.ESTADOS_CON_PLAN else None
    caso["corridas"].append(r)
    tiempos["corrida_s"] = r.get("duracion_s")
    p3._guardar(dir_caso, caso)
    if r["estado"] == "interrumpida":
        cerrar("interrumpido", "Ctrl-C durante la corrida %s" % r["etiqueta"])
        raise KeyboardInterrupt
    if r["estado"] == "puertos_ocupados":
        return cerrar("puertos_ocupados", r["motivo"])

    # analisis de los deadlines usados (registros crudos que Java copia a la carpeta de la corrida)
    pre_reg = r.get("prefijo") or pl.prefijo_registros(cfg["escenario_archivo"])
    reg = Path(r["carpeta"]) / "registros_negociacion"
    msgs, negs_csv = reg / (pre_reg + "messages.csv"), reg / (pre_reg + "negotiations.csv")
    aplicados = (r["lineas_deadline_en_vivo"] or {}).get("aplicados") or []
    if msgs.is_file():
        try:
            caso["analisis_cambio"] = analizar_cambios(msgs, negs_csv, aplicados, cfg["margen_mezcla_ms"])
        except (OSError, ValueError) as e:
            caso["analisis_cambio"] = {"error": "no se pudo analizar %s: %r" % (msgs.name, e)}
    else:
        caso["analisis_cambio"] = None

    if not caso["disparos"]:
        if r["estado"] in pl.ESTADOS_CON_PLAN:
            return cerrar("sin_disparo", "la corrida cerro %s negociaciones y la primera mirada era en %d" % (
                (r.get("plan") or {}).get("negociaciones_total"), primera))
        return cerrar("fallida", "%s: %s" % (r["estado"], r.get("motivo")))
    if sin_confirmar:
        return cerrar("cambio_no_confirmado", "se escribio %d ms en %s y el log de Java no trae la linea del "
                      "cambio en %g s (corrida %s)" % (sin_confirmar[0]["a_ms"], ARCHIVO_DEADLINE, cfg["espera_confirmacion_s"],
                                                      r["estado"]))
    if r["estado"] not in pl.ESTADOS_CON_PLAN or r["plan"] is None:
        return cerrar("fallida", "%s: %s" % (r["estado"], r.get("motivo")))
    if r["verificacion"] and not r["verificacion"]["ok"]:
        return cerrar("configuracion_no_verificada", "; ".join(r["verificacion"]["problemas"]))
    if not r["plan"]["valida_p1"]:
        return cerrar("no_valida", pl.motivo_invalidez(r["plan"], DESCRIPCION["no_valida"]))
    if cambios:
        de_respaldo = [x["llm"]["llm_motivo_respaldo"] for x in caso["disparos"]
                       if (x.get("cambio") or {}).get("confirmado") and x["llm"]["llm_uso_respaldo"]]
        if de_respaldo:                             # vigente menor que 2001: lo cambio el respaldo, no el LLM
            return cerrar("cambio_respaldo", de_respaldo[0])
        return cerrar("cambio")
    if all(x["llm"]["llm_uso_respaldo"] for x in caso["disparos"]):
        return cerrar("sin_cambio_respaldo", caso["disparos"][-1]["llm"]["llm_motivo_respaldo"])
    if caso["disparos"][-1]["accion"] == "cambio_tarde":
        return cerrar("sin_cambio", "el LLM recomendo %d ms, pero la corrida termino antes de aplicarlo"
                      % caso["disparos"][-1]["cambio"]["valor_ms"])
    return cerrar("sin_cambio")


def cambios_llm_tras_respaldo(caso):
    """Cambios que hizo el LLM (confirmados por Java) despues de que el respaldo cambiara el deadline. La categoria
    sigue siendo cambio_respaldo; esto guarda desde que valor, a cual y en que negociacion cambio el LLM."""
    hechos, hubo_respaldo = [], False
    for d in caso.get("disparos") or []:
        c = d.get("cambio") or {}
        if not c.get("confirmado"):
            continue
        if d["llm"]["llm_uso_respaldo"]:
            hubo_respaldo = True
        elif hubo_respaldo:
            hechos.append({"de_ms": c["de_ms"], "a_ms": c["a_ms"], "n_vistas": d["n_vistas"], "consulta": d["consulta"],
                           "segundos_desde_lanzamiento": d["segundos_desde_lanzamiento"]})
    return hechos


def _resumir_caso(caso):
    """Campos planos del caso: plan, deadline final y los cambios."""
    corridas = caso.get("corridas") or []
    final = corridas[-1] if corridas else {}
    plan = final.get("plan") or {}
    escritos = [d["cambio"] for d in caso.get("disparos") or [] if (d.get("cambio") or {}).get("accion") == "escrito"]
    hechos = [c for c in escritos if c["confirmado"]]
    an = (caso.get("analisis_cambio") or {}).get("cambios") or []
    caso["hubo_cambio"] = bool(hechos)
    caso["deadline_final_ms"] = hechos[-1]["a_ms"] if hechos else caso.get("deadline_inicial_ms")
    caso["plan_final"] = {"etiqueta": final.get("etiqueta"), "estado": final.get("estado"),
                          "toneladas_descargadas_en_turno": plan.get("toneladas_descargadas_en_turno"),
                          "solapes_total": plan.get("solapes_total"), "solapes_por_pala": plan.get("solapes_por_pala"),
                          "corrida_valida": plan.get("corrida_valida"), "valida": plan.get("valida_p1"),
                          "negociaciones_total": plan.get("negociaciones_total")}
    caso["cambio_resumen"] = {
        "escritos": len(escritos), "confirmados": len(hechos),
        "confirmado": len(hechos) == len(escritos) if escritos else None,      # todos los escritos
        "deadlines": [caso.get("deadline_inicial_ms")] + [c["a_ms"] for c in hechos],
        "llm_tras_respaldo": cambios_llm_tras_respaldo(caso),
        "segundos_espera_max": max((c["segundos_espera"] for c in escritos), default=None),
        "abiertas_al_cambio": sum(len(x["abiertas_al_cambio"]) for x in an) if an else None,
        "abiertas_con_valor_viejo": sum(x["abiertas_con_valor_viejo"] for x in an) if an else None,
        "cerca_del_cambio": sum(len(x["cerca_del_cambio"]) for x in an) if an else None,
        "mezcladas": len({c for x in an for c in x["mezcladas"]}) if an else None,
        "por_deadline_declarado": (caso.get("analisis_cambio") or {}).get("por_deadline_declarado")}


# ───────────────────────── salidas ─────────────────────────

COLUMNAS_CSV = [
    "caso", "categoria", "motivo", "hubo_cambio", "n_cambios", "deadlines", "cambios_llm_tras_respaldo",
    "deadline_inicial_ms", "disparo_n_vistas",
    "disparo_negociaciones_leidas", "disparo_s"] + mi.COLUMNAS_LLM + [
    "precalentamiento_ms", "precalentado", "cambio_confirmado", "cambio_espera_max_s",
    "abiertas_al_cambio", "abiertas_con_valor_viejo", "cerca_del_cambio", "mezcladas", "deadline_final_ms",
    "etiqueta", "estado", "negociaciones_total", "toneladas", "solapes", "valida", "configuracion_ok", "caso_s",
    "carpeta",
]


def fila_caso(caso):
    """cambios_llm_tras_respaldo: "5000>8000@35" = el LLM cambio de 5000 a 8000 con 35 negociaciones cerradas (varios,
    separados por "; "). disparo_*: la primera mirada; columnas del LLM: miradas.campos_llm; abiertas / cerca / mezcladas: suma de
    todos los cambios (el detalle de cada uno, en caso.json)."""
    d = (caso.get("disparos") or [{}])[0]
    pre = caso.get("precalentamiento") or {}
    pf, cr = caso.get("plan_final") or {}, caso.get("cambio_resumen") or {}
    corridas = caso.get("corridas") or []
    vers = [c.get("verificacion") for c in corridas if c.get("verificacion")]
    return {
        "caso": caso.get("caso"), "categoria": caso.get("categoria"), "motivo": caso.get("motivo"),
        "hubo_cambio": caso.get("hubo_cambio"), "deadline_inicial_ms": caso.get("deadline_inicial_ms"),
        "n_cambios": cr.get("confirmados"), "deadlines": ">".join(str(x) for x in cr.get("deadlines") or []),
        "cambios_llm_tras_respaldo": "; ".join("%d>%d@%d" % (c["de_ms"], c["a_ms"], c["n_vistas"])
                                               for c in cr.get("llm_tras_respaldo") or []) or None,
        "disparo_n_vistas": d.get("n_vistas"),
        "disparo_negociaciones_leidas": d.get("negociaciones_leidas"), "disparo_s": d.get("segundos_desde_lanzamiento"),
        **mi.campos_llm(caso),
        "precalentamiento_ms": pre.get("tiempo_ms"), "precalentado": pre.get("precalentado"),
        "cambio_confirmado": cr.get("confirmado"), "cambio_espera_max_s": cr.get("segundos_espera_max"),
        "abiertas_al_cambio": cr.get("abiertas_al_cambio"),
        "abiertas_con_valor_viejo": cr.get("abiertas_con_valor_viejo"), "cerca_del_cambio": cr.get("cerca_del_cambio"),
        "mezcladas": cr.get("mezcladas"), "deadline_final_ms": caso.get("deadline_final_ms"),
        "etiqueta": pf.get("etiqueta"), "estado": pf.get("estado"), "negociaciones_total": pf.get("negociaciones_total"),
        "toneladas": pf.get("toneladas_descargadas_en_turno"), "solapes": pf.get("solapes_total"),
        "valida": pf.get("valida"), "configuracion_ok": all(v["ok"] for v in vers) if vers else None,
        "caso_s": (caso.get("tiempos") or {}).get("caso_s"),
        "carpeta": corridas[-1].get("carpeta") if corridas else None,
    }


def escribir_csv(ruta, casos):
    mi.escribir_filas(ruta, COLUMNAS_CSV, [fila_caso(c) for c in casos])


_f = p3._f


def tabla_md(cfg, casos):
    filas = [fila_caso(c) for c in casos]
    l = ["# P2 · %s · escenario %s" % (cfg["nombre"], cfg["escenario_corto"]), "",
         "- Deadline inicial: %d ms; tope de la negociacion: ninguno (null); el LLM decide cuando "
         "mirar (maximo %d consultas por caso, contada la primera); cambios en vivo sin tope, sin detener la corrida." % (
             cfg["deadline_inicial"], cfg["max_consultas"]),
         "- Modelo `%s` (temperatura %s, semilla %s), plantilla %s (%s); techo %d ms; %d intentos antes del respaldo."
         % (cfg["modelo"], cfg["temperatura"], cfg["semilla"], cfg["plantilla_version"],
            os.path.basename(cfg["plantilla_ruta"]), cfg["techo_ms"], cfg["intentos"]),
         "- Valida = `corrida_valida`, 0 solapes por pala y toneladas > 0. \"Abiertas\": negociaciones en curso al aplicar el "
         "cambio (terminan con el valor viejo). \"Mezcladas\": empezaron a menos de %d ms del cambio y usaron dos "
         "valores." % cfg["margen_mezcla_ms"],
         "- Deadlines: el inicial y los que Java aplico. Latencia LLM: suma de todas las consultas.", "",
         "| caso | categoria | miradas (neg.) | fin de las miradas | deadlines | respaldos | cambios confirmados | "
         "abiertas (con el viejo) | mezcladas | deadline final | neg. | t | solapes | valida | latencia LLM (s) | "
         "caso (min) |",
         "|---:|---|---|---|---|---:|:---:|---:|---:|---:|---:|---:|---:|:---:|---:|---:|"]
    for f in filas:
        l.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            f["caso"], _f(f["categoria"]), _f(f["miradas_en"]), _f(f["fin_miradas"]), _f(f["deadlines"]),
            _f(f["n_respaldos"]),
            {True: "si", False: "NO"}.get(f["cambio_confirmado"], "—"),
            "%s (%s)" % (_f(f["abiertas_al_cambio"]), _f(f["abiertas_con_valor_viejo"]))
            if f["abiertas_al_cambio"] is not None else "—",
            _f(f["mezcladas"]), _f(f["deadline_final_ms"]), _f(f["negociaciones_total"]), _f(f["toneladas"]),
            _f(f["solapes"]), _f(f["valida"]), _f(f["llm_latencia_ms"] and f["llm_latencia_ms"] / 1000.0, "%.1f"),
            _f(f["caso_s"] and f["caso_s"] / 60.0, "%.1f")))
    tras = [f for f in filas if f["cambios_llm_tras_respaldo"]]
    if tras:
        l += ["", "Cambios del LLM despues del respaldo (de>a@negociaciones cerradas; no cambian la categoria):"]
        l += ["- caso %s (%s): %s" % (f["caso"], f["categoria"], f["cambios_llm_tras_respaldo"]) for f in tras]
    motivos = [f for f in filas if f["motivo"]]
    if motivos:
        l += ["", "Motivos:"] + ["- caso %s (%s): %s" % (f["caso"], f["categoria"], f["motivo"]) for f in motivos]
    return "\n".join(l) + "\n"


def escribir_salidas(dir_p2, cfg, casos):
    escribir_csv(Path(dir_p2) / "p2_casos.csv", casos)
    mi.escribir_miradas(Path(dir_p2) / "p2_miradas.csv", casos)
    tmp = Path(dir_p2) / "p2_tabla.md.tmp"
    tmp.write_text(tabla_md(cfg, casos), encoding="utf-8")
    os.replace(tmp, Path(dir_p2) / "p2_tabla.md")


# ───────────────────────── entrada ─────────────────────────

def preparar(config=None):
    """(cfg, carpeta de P2). Valida y comprueba que las etiquetas no existan."""
    cfg = validar_config_p2(config)
    existentes = [etiqueta(cfg, n) for n in range(1, cfg["repeticiones"] + 1)
                  if pl.carpeta_corrida(etiqueta(cfg, n)).exists()]
    if existentes:
        raise ValueError("ya existen corridas con el nombre '%s' (%s): usa otro nombre"
                         % (cfg["nombre"], ", ".join(existentes[:3]) + (" ..." if len(existentes) > 3 else "")))
    salida = Path(cfg["salida"]) if cfg["salida"] else Path(pl.cl.REPO) / "corridas" / "_p2"
    return cfg, salida / ("%s_%s" % (cfg["nombre"], pl.marca_fecha()))


def ejecutar_p2(config=None, *, lanzador=None, fabrica_cliente=None, avisar=print):
    """Ejecuta P2 completo. config: dict (ver DEFECTOS).

    lanzador: objeto con correr(nombre, escenario, parametros, dir_lote, tope_negociacion_min, n_disparo,
              al_disparar, propiedades_extra) (defecto pipelines.LanzadorJadeVivo). fabrica_cliente:
              funcion(cfg) -> cliente LLM (defecto ClienteOllama; con el defecto se comprueba antes que Ollama
              tenga el modelo).
    Devuelve {"carpeta", "casos", "por_categoria", "tabla", "csv", "detenido"}. Ctrl-C: guarda lo hecho
    y vuelve a lanzar KeyboardInterrupt.
    """
    cfg, dir_p2 = preparar(config)
    if fabrica_cliente is None and cfg["proveedor"] == "gemini":
        fabrica_cliente = cl.cliente_gemini_de_config
    elif fabrica_cliente is None:
        version, faltan = cm.verificar_ollama(cfg["url"], [cfg["modelo"]])
        if faltan:
            raise ValueError("Ollama (%s) no tiene el modelo %s: instalalo con 'ollama pull %s'"
                             % (version, cfg["modelo"], cfg["modelo"]))
        fabrica_cliente = p3.cliente_ollama
    if lanzador is None:
        lanzador = pl.LanzadorJadeVivo(tiempo_maximo_min=cfg["tiempo_maximo_por_corrida_min"], compilar=cfg["compilar"],
                                       intervalo_s=cfg["intervalo_lectura_s"], espera_puertos_s=cfg["espera_puertos_s"])
    dir_p2.mkdir(parents=True, exist_ok=True)
    pl.escribir_json(dir_p2 / "p2_config.json", {"version_p2": VERSION_P2, "inicio": pl.cl.ahora(),
                                                 "config": p3._config_publica(cfg)})
    cfg["_ruta_registro"] = str(dir_p2 / "llm_registro.json")
    cliente = fabrica_cliente(cfg)
    if cfg["proveedor"] == "gemini":
        cliente.info_modelo()            # el modelo existe y responde (ErrorAPILLM -> se detiene)
    avisar("P2 %s: %d caso(s), escenario %s, deadline inicial %d ms, maximo %d consultas, cambios en vivo sin tope, modelo %s, "
           "plantilla %s. Carpeta: %s" % (cfg["nombre"], cfg["repeticiones"], cfg["escenario_corto"],
                                          cfg["deadline_inicial"], cfg["max_consultas"],
                                          cfg["modelo"], cfg["plantilla_version"], dir_p2))
    p3.avisar_entrada(cfg, avisar)
    casos, detenido = [], False
    try:
        for n in range(1, cfg["repeticiones"] + 1):
            if (dir_p2 / "DETENER").exists():
                avisar("Se pidio detener P2: no se ejecutan mas casos.")
                detenido = True
                break
            casos.append(ejecutar_caso(cfg, n, dir_p2 / ("caso_c%02d" % n), lanzador, cliente, avisar))
            escribir_salidas(dir_p2, cfg, casos)
    except KeyboardInterrupt:
        caso = pl.leer_json(dir_p2 / ("caso_c%02d" % (len(casos) + 1)) / "caso.json")
        if caso is not None:
            casos.append(caso)
        escribir_salidas(dir_p2, cfg, casos)
        raise
    escribir_salidas(dir_p2, cfg, casos)
    por_cat = {}
    for c in casos:
        por_cat[c.get("categoria")] = por_cat.get(c.get("categoria"), 0) + 1
    avisar("P2 terminado: %s. Tabla: %s" % (", ".join("%s %d" % kv for kv in sorted(por_cat.items(), key=str)),
                                             dir_p2 / "p2_tabla.md"))
    return {"carpeta": str(dir_p2), "casos": casos, "por_categoria": por_cat, "detenido": detenido,
            "tabla": str(dir_p2 / "p2_tabla.md"), "csv": str(dir_p2 / "p2_casos.csv")}


def simular(config=None, avisar=print):
    """Muestra que haria P2, sin compilar, correr ni llamar al LLM. Devuelve la lista de corridas por caso."""
    cfg, dir_p2 = preparar(config)
    esc = p3.escenario_del_owl(cfg)
    avisar("SIMULACION de P2: no se compila, no se corre JADE ni se llama al LLM.")
    avisar("Carpeta: %s" % dir_p2)
    avisar("Escenario: %s (%s; %s palas, %s camiones, leidos de: %s); deadline inicial %d ms; tope de la "
           "negociacion: ninguno (null); tiempo maximo por corrida: %s" % (
               cfg["escenario_corto"], cfg["escenario_archivo"], esc["palas"], esc["camiones"], esc["fuente"],
               cfg["deadline_inicial"], "sin limite" if cfg["tiempo_maximo_por_corrida_min"] is None
               else "%g min" % cfg["tiempo_maximo_por_corrida_min"]))
    avisar("Miradas: el LLM decide cuando (minimo %d negociaciones cerradas; si falla la primera consulta, en %d); "
           "maximo %d consultas por caso, contada la primera. Cambios en vivo sin tope, por el archivo %s (-D%s); espera "
           "de la confirmacion de Java: %g s" % (cl.MINIMO_MIRADA, cfg["primera_mirada_respaldo"], cfg["max_consultas"],
                                                 ARCHIVO_DEADLINE, PROPIEDAD_ARCHIVO, cfg["espera_confirmacion_s"]))
    p3.avisar_entrada(cfg, avisar)
    avisar("LLM: %s en %s (temperatura %s, semilla %s, keep_alive %s, num_ctx %s); plantilla %s (%s); techo %d ms; "
           "%d intentos; precalentar %s" % (cfg["modelo"], cfg["url"], cfg["temperatura"], cfg["semilla"],
                                            cfg["keep_alive"], cfg["num_ctx"], cfg["plantilla_version"],
                                            cfg["plantilla_ruta"], cfg["techo_ms"], cfg["intentos"],
                                            "si" if cfg["precalentar"] else "no"))
    plan = []
    for n in range(1, cfg["repeticiones"] + 1):
        et = etiqueta(cfg, n)
        plan.append({"caso": n, "corridas": [et]})
        avisar("  caso %d: LLM (cuando mirar)  ->  corridas/%s (deadline %d, miradas del LLM)  ->  cada vez que cambia: "
               "se escribe el valor y Java lo aplica a las negociaciones que empiezan despues (la corrida sigue)" % (
                   n, et, cfg["deadline_inicial"]))
    avisar("Duracion: una corrida por caso (~25 min en pequeno con 5000 ms; con 8000 ms desde el arranque fueron "
           "48 min, bitacora E27; con un cambio a mitad, algo entre ambos).")
    return plan


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Pipeline P2: el LLM decide cuando mirar la corrida y puede "
                                            "cambiar el deadline varias veces, en vivo, sin detenerla.")
    p.add_argument("--config", help="JSON con la configuracion (claves de DEFECTOS); las opciones la sobrescriben")
    p.add_argument("--escenario", help="pequeno, mediano, grande o un .owl")
    p.add_argument("--deadline", type=int, dest="deadline_inicial", help="deadline inicial en ms (defecto 5000)")
    p.add_argument("--max-consultas", type=int, dest="max_consultas",
                   help="tope de llamadas al LLM por caso, contada la primera (defecto 10)")
    p.add_argument("--entrada-miradas", dest="entrada_miradas", choices=("resumen", "csv"),
                   help="que recibe el LLM en cada mirada (defecto resumen)")
    p.add_argument("--ventana-csv", dest="ventana_csv", type=p3.ventana_de_texto,
                   help="con csv: todo, o K = solo las ultimas K negociaciones cerradas (defecto todo)")
    p.add_argument("--repeticiones", type=int)
    p.add_argument("--nombre")
    p.add_argument("--modelo", help="modelo de Ollama (defecto %s)" % MODELO_POR_DEFECTO)
    p.add_argument("--plantilla", help="ruta de la plantilla del prompt (defecto: la de la Fase 2)")
    p.add_argument("--salida", help="carpeta de salida (defecto corridas/_p2)")
    p.add_argument("--simular", action="store_true", help="muestra que haria, sin ejecutar nada")
    a = p.parse_args(argv)
    claves = ("escenario", "deadline_inicial", "max_consultas", "entrada_miradas", "ventana_csv", "repeticiones", "nombre", "modelo", "plantilla", "salida")
    try:
        datos = {}
        if a.config:
            with open(a.config, encoding="utf-8") as f:
                datos = json.load(f)
        for k in claves:
            if getattr(a, k) is not None:
                datos[k] = getattr(a, k)
        if a.simular:
            simular(datos)
            return 0
        ejecutar_p2(datos)
        return 0
    except (ValueError, RuntimeError, pl.ErrorLote, OSError) as e:
        print("ERROR: %s" % e, file=sys.stderr, flush=True)
        return 2
    except KeyboardInterrupt:
        print("\nP2 interrumpido: se termino la JVM y el caso quedo como 'interrumpido'.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
