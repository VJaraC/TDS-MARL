"""Pipeline P3 (reinicio), Fase 2: el LLM decide cuando mirar la corrida; la primera vez que cambia DEADLINE_MS, se
detiene la corrida y se relanza desde cero con ese deadline fijo.

Por caso (repeticion), siempre con corridas NUEVAS (no reutiliza las corridas base):
  1. primera consulta, ANTES de lanzar JADE: el LLM elige despues de cuantas negociaciones cerradas mirar
     (entero >= 10; plantilla prompt_primera_mirada.txt). Respaldo: primera_mirada_respaldo (40 / 150 / 400,
     el N fijo de la fase 1);
  2. corrida con el deadline vigente (deadline_inicial, defecto 5000), SIN tope de la negociacion
     inicial (tope_negociacion_min null) y con USAR_PLAN_INICIAL_FIJO = false (fijo en Java);
  3. lectura en vivo de <prefijo>negotiations.csv (pipelines.LanzadorJadeVivo), contando en el orden del
     archivo, sin reloj. En cada mirada: resumen de todas las cerradas hasta ahi (motivo_fin_negociacion
     "en_curso", sin bloque "plan"), con los parametros de la linea [ConfiguracionCorrida] del log, y
     recomendacion del LLM (plantilla prompt_deadline_fase2.txt) mientras JADE sigue corriendo. La respuesta
     trae el deadline y volver_a_mirar_en: en cuantas negociaciones mas mirar de nuevo, o null;
  4. si el deadline aplicado es EXACTAMENTE el vigente: la corrida sigue y se vuelve a mirar cuando pidio el
     LLM. Se deja de mirar con null o al llegar a max_consultas (defecto 10 llamadas por caso, contada la
     primera; ver llm/miradas.py). Queda en caso["fin_miradas"];
  5. si es distinto: se termina la JVM, se espera a que los puertos de JADE (1099 y 7778) queden
     libres, se guardan los CSV crudos de la corrida detenida y se relanza una corrida nueva desde
     cero con el nuevo deadline. UNA sola vez: la corrida reiniciada no se mira (el volver_a_mirar_en de esa
     respuesta se registra y no se usa);
  6. si una mirada agota los intentos (respaldo): sigue el deadline vigente y se repite el ultimo intervalo;
  7. el plan de P3 es el de la ultima corrida: toneladas_descargadas_en_turno y solapes por pala.

Salida: corridas/_p3/<nombre>_<fecha_hora>/
  p3_config.json          configuracion completa (con defectos) e inicio
  caso_cNN/caso.json      todo el caso: corridas (con verificacion de la configuracion: configuracion.json
                          si la corrida termino, la linea [ConfiguracionCorrida] del log si se detuvo),
                          disparos, resumen, precalentamiento, resultado del LLM, lo descartado y categoria
  caso_cNN/negociaciones.csv   (solo con entrada_miradas = "csv") el CSV enviado en cada mirada (_2, _3, ...)
  caso_cNN/resumen.json   el resumen de la primera mirada (resumen_2.json, ... las siguientes)
  caso_cNN/jade_ini/, jade_rei/   lote de cada corrida: log de Java, corrida.json y, si se detuvo,
                          crudos_detenida/ (CSV crudos al momento de detenerla)
  llm_registro.json       todas las llamadas al LLM (formato de cliente_llm.Registro)
  p3_casos.csv            una fila por caso (que significa cada columna del LLM: miradas.campos_llm)
  p3_miradas.csv          una fila por consulta al LLM
  p3_tabla.md             resumen de los casos
Las corridas quedan en corridas/p3_<escenario>_<nombre>_cNN_ini_r01/ y, si hubo reinicio, ..._rei_r01/.
La corrida detenida no deja carpeta en corridas/ (Java la crea al cerrar el plan).

Categorias:
  reinicio                 el LLM cambio el deadline, se reinicio y la ultima corrida es valida
  sin_reinicio             el LLM mantuvo el deadline vigente; la corrida siguio y es valida
  reinicio_respaldo        el reinicio lo pidio el respaldo, no el LLM (vigente menor que 2001 -> 5000): no
                           cuenta como acierto del LLM
  sin_reinicio_respaldo    todas las miradas usaron el respaldo (deadline vigente); la corrida siguio
  sin_disparo              la corrida termino antes de la primera mirada
  inicial_fallida          la primera corrida termino sin resumen_plan.json (sin reinicio de por medio)
  reinicio_fallida         la corrida reiniciada termino sin resumen_plan.json
  no_valida                la ultima corrida no es valida (NO VALIDA o con solapes)
  configuracion_no_verificada   configuracion.json o el log no muestran lo pedido
  puertos_ocupados         los puertos de JADE estaban ocupados antes de lanzar, o no se liberaron al
                           detener (no se relanza: se informa)
  interrumpido             Ctrl-C (se termino la JVM)

Sin --retomar (decision del usuario, bitacora E31). Detener despues del caso en curso: crear el archivo
DETENER en la carpeta de P3.

Uso:
  python -m llm.pipeline_p3 --escenario pequeno --repeticiones 1 --nombre prueba
  python -m llm.pipeline_p3 --config p3.json            (claves: ver DEFECTOS)
  python -m llm.pipeline_p3 --escenario pequeno --simular   (muestra que haria, sin ejecutar)
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm import cliente_llm as cl  # noqa: E402
from llm import comparar_modelos as cm  # noqa: E402
from llm import miradas as mi  # noqa: E402
from llm import pipelines as pl  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402

VERSION_P3 = 2                            # 2 = Fase 2: sin disparador fijo (bitacora Gemini, F2)
MODELO_POR_DEFECTO = "qwen3:4b-instruct-2507-q4_K_M"
# N fijo de la fase 1 (bitacora E29). En la Fase 2 solo es el respaldo de la primera consulta.
N_POR_ESCENARIO = {"pequeno": 40, "mediano": 150, "grande": 400}
# Solo si no se puede leer el .owl: palas y camiones de configuracion.json de las corridas base.
TABLA_ESCENARIO = {"pequeno": {"palas": 5, "camiones": 15}, "mediano": {"palas": 10, "camiones": 50},
                   "grande": {"palas": 15, "camiones": 105}}
DEFECTOS = {
    "escenario": None,                    # obligatorio: pequeno, mediano, grande o un .owl
    "deadline_inicial": 5000,             # ms (deadline vigente de la primera corrida)
    "primera_mirada_respaldo": None,      # si falla la primera consulta; None = N_POR_ESCENARIO; o un entero >= 10
    "max_consultas": 10,                  # tope de llamadas al LLM por caso, contada la primera consulta
    "max_reinicios": 1,                   # fijo en 1: P3 cambia el deadline una sola vez
    "repeticiones": 1,
    "nombre": "prueba",
    "salida": None,                       # None = corridas/_p3
    "plantilla": None,                    # None = prompt_deadline_fase2.txt (o ..._csv.txt con "csv"); o una ruta
    "plantilla_primera": None,            # None = llm/plantillas/prompt_primera_mirada.txt; o una ruta
    "entrada_miradas": "resumen",         # "resumen" o "csv" (el CSV crudo parcial; ver llm/miradas.py)
    "ventana_csv": "todo",                # con "csv": "todo" o K = solo las ultimas K negociaciones cerradas
    "columnas_csv": None,                 # con "csv": None = las del archivo; o una lista de columnas
    "modelo": MODELO_POR_DEFECTO,
    "url": "http://127.0.0.1:11434",
    "semilla": 42,
    "temperatura": 0,
    "keep_alive": "5m",
    "num_ctx": cl.NUM_CTX,
    "techo_ms": cl.TECHO_MS,
    "intentos": cl.INTENTOS,
    "timeout_s": 120,
    "precalentar": True,
    "medir_costo": True,
    "intervalo_lectura_s": 1.0,           # frecuencia de lectura del CSV en vivo (no afecta al disparo)
    "espera_puertos_s": 60,               # espera maxima a que 1099 y 7778 queden libres al detener
    "tiempo_maximo_por_corrida_min": 360,  # seguro contra corridas colgadas (no es el tope de la negociacion)
    "compilar": True,
    **cl.DEFECTOS_PROVEEDOR,             # "proveedor": "ollama" | "gemini" (linea llm-gemini)
}
# Regla del sistema que se le dice al LLM en las miradas de P3 ($regla_cambio); en P2 la variable queda vacia.
REGLA_REINICIO = (" Si cambias el deadline, la corrida se reinicia con ese valor fijo y no habra mas miradas.")
CATEGORIAS = ("reinicio", "reinicio_respaldo", "sin_reinicio", "sin_reinicio_respaldo", "sin_disparo",
              "inicial_fallida", "reinicio_fallida", "no_valida", "configuracion_no_verificada", "puertos_ocupados", "interrumpido")
DESCRIPCION = {
    "reinicio": "el LLM cambio el deadline, se reinicio y la ultima corrida es valida",
    "reinicio_respaldo": "el LLM fallo los intentos y el reinicio lo pidio el respaldo, no el LLM; corrida valida",
    "sin_reinicio": "el LLM mantuvo el deadline vigente; la corrida siguio y es valida",
    "sin_reinicio_respaldo": "todas las miradas usaron el respaldo (deadline vigente); la corrida siguio",
    "sin_disparo": "la corrida termino antes de la primera mirada",
    "inicial_fallida": "la primera corrida termino sin resumen_plan.json",
    "reinicio_fallida": "la corrida reiniciada termino sin resumen_plan.json",
    "no_valida": "la ultima corrida no es valida (NO VALIDA, con solapes o plan vacio)",
    "configuracion_no_verificada": "configuracion.json o el log no muestran lo pedido",
    "puertos_ocupados": "puertos de JADE ocupados (antes de lanzar o despues de detener)",
    "interrumpido": "Ctrl-C",
}


# ───────────────────────── configuracion ─────────────────────────

def nombre_escenario(archivo):
    for corto, owl in pl.cl.ESCENARIOS.items():
        if owl == archivo:
            return corto
    return Path(archivo).stem


def ruta_plantilla(valor, defecto=cl.PLANTILLA_FASE2):
    """None = la plantilla por defecto; si no, la ruta (relativa al repo si no es absoluta)."""
    if valor is None:
        return defecto
    p = Path(valor)
    return str(p if p.is_absolute() else Path(pl.REPO) / p)


def validar_entrada(c, errores):
    """entrada_miradas, ventana_csv y columnas_csv."""
    if c["entrada_miradas"] not in ("resumen", "csv"):
        errores.append("'entrada_miradas' debe ser \"resumen\" o \"csv\"")
    v = c["ventana_csv"]
    if v != "todo" and (not pl.es_entero(v) or v < 1):
        errores.append("'ventana_csv' debe ser \"todo\" o un entero >= 1 (se recibio %r)" % (v,))
    cols = c["columnas_csv"]
    validas = rl.COLUMNAS_CRUDO + (rl.COLUMNA_DEADLINE,)
    if cols is not None and (not isinstance(cols, list) or not cols or any(x not in validas for x in cols)
                             or len(set(cols)) != len(cols)):
        errores.append("'columnas_csv' debe ser null o una lista sin repetidas de: %s" % ", ".join(validas))
    if c["entrada_miradas"] == "resumen" and (v != "todo" or cols is not None):
        errores.append("'ventana_csv' y 'columnas_csv' solo valen con entrada_miradas = \"csv\"")


def validar_config_p3(datos, reinicia=True):
    """Configuracion completa (con defectos) o ValueError con TODOS los errores. reinicia=False: la usa P2."""
    if not isinstance(datos, dict):
        raise ValueError("la configuracion de P3 debe ser un objeto JSON")
    errores = []
    desconocidas = sorted(set(datos) - set(DEFECTOS))
    if desconocidas:
        errores.append("claves desconocidas: %s" % desconocidas)
    c = dict(DEFECTOS)
    c.update({k: v for k, v in datos.items() if k in DEFECTOS})
    try:
        c["escenario_archivo"] = pl.cl.resolver_escenario(c["escenario"])
        c["escenario_corto"] = nombre_escenario(c["escenario_archivo"])
    except pl.ErrorLote as e:
        errores.append(str(e))
        c["escenario_corto"] = None
    pl.validar_entero(c, "deadline_inicial", errores, 1)
    if c["primera_mirada_respaldo"] is None:
        if c["escenario_corto"] is not None and c["escenario_corto"] not in N_POR_ESCENARIO:
            errores.append("'primera_mirada_respaldo' es obligatorio con un escenario propio (%s)"
                           % c["escenario_corto"])
    else:
        pl.validar_entero(c, "primera_mirada_respaldo", errores, cl.MINIMO_MIRADA)
    pl.validar_entero(c, "max_consultas", errores, 2)          # la primera consulta y al menos una mirada
    pl.validar_entero(c, "max_reinicios", errores, 1, 1)
    pl.validar_entero(c, "repeticiones", errores, 1, 99)
    pl.validar_nombre(c, "nombre", errores)
    if c["salida"] is not None and (not isinstance(c["salida"], str) or not c["salida"].strip()):
        errores.append("'salida' debe ser una carpeta o null")
    validar_entrada(c, errores)
    es_csv = c["entrada_miradas"] == "csv"
    plantilla_defecto = cl.PLANTILLA_FASE2_CSV if es_csv else cl.PLANTILLA_FASE2
    obligatorias = {"plantilla": ("consultas_json", "registros_csv" if es_csv else "resumen_json")
                    + (("regla_cambio",) if reinicia else ()), "plantilla_primera": ("consultas_json",)}
    opcionales = {"plantilla": ("regla_cambio",) + (("datos_json",) if es_csv else ()), "plantilla_primera": ()}
    for k, defecto in (("plantilla", plantilla_defecto), ("plantilla_primera", cl.PLANTILLA_PRIMERA)):
        if c[k] is not None and (not isinstance(c[k], str) or not c[k].strip()):
            errores.append("'%s' debe ser una ruta o null (la de la Fase 2)" % k)
            continue
        ruta = ruta_plantilla(c[k], defecto)
        if not os.path.isfile(ruta):
            errores.append("no existe la plantilla %s" % ruta)
        else:
            errores.extend("'%s': %s" % (k, x) for x in cl.problemas_plantilla(ruta, obligatorias[k], opcionales[k]))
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
    for k, minimo in (("timeout_s", 0), ("intervalo_lectura_s", 0), ("espera_puertos_s", 0)):
        v = c[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= minimo:
            errores.append("'%s' debe ser un numero > %s" % (k, minimo))
    for k in ("precalentar", "medir_costo", "compilar"):
        pl.validar_booleano(c, k, errores)
    t = c["tiempo_maximo_por_corrida_min"]
    if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or t <= 0):
        errores.append("'tiempo_maximo_por_corrida_min' debe ser un numero de minutos > 0 o null")
    cl.validar_proveedor(c, errores)
    if errores:
        raise ValueError("la configuracion de P3 tiene errores:\n  - " + "\n  - ".join(errores))
    if c["primera_mirada_respaldo"] is None:
        c["primera_mirada_respaldo"] = N_POR_ESCENARIO[c["escenario_corto"]]
    c["plantilla_ruta"] = ruta_plantilla(c["plantilla"], plantilla_defecto)
    c["regla_cambio"] = REGLA_REINICIO if reinicia else ""
    c["plantilla_version"] = cl.leer_version_plantilla(c["plantilla_ruta"])
    c["plantilla_primera_ruta"] = ruta_plantilla(c["plantilla_primera"], cl.PLANTILLA_PRIMERA)
    return cl.ajustar_config_proveedor(c)


def nombres_corridas(cfg, n):
    """Nombres de las corridas posibles del caso n (correr_lote agrega _r01): _ini y _rei."""
    base = "p3_%s_%s_c%02d" % (cfg["escenario_corto"], cfg["nombre"], n)
    return [base + "_ini", base + "_rei"]


def etiquetas(cfg, n):
    return [x + "_r01" for x in nombres_corridas(cfg, n)]


def escenario_del_owl(cfg):
    """{"archivo", "palas", "camiones", "fuente"}: contados en el .owl; si no se puede, la tabla fija."""
    owl = Path(pl.cl.REPO) / cfg["escenario_archivo"]
    try:
        conteo = pl.contar_escenario(owl)
        if conteo["palas"] and conteo["camiones"]:
            return {"archivo": cfg["escenario_archivo"], "palas": conteo["palas"], "camiones": conteo["camiones"],
                    "fuente": "owl"}
        error = "el .owl no trae palas o camiones"
    except Exception as e:                       # .owl ilegible
        error = repr(e)
    t = TABLA_ESCENARIO.get(cfg["escenario_corto"], {"palas": None, "camiones": None})
    return {"archivo": cfg["escenario_archivo"], "palas": t["palas"], "camiones": t["camiones"],
            "fuente": "tabla", "motivo": "no se pudo leer %s: %s" % (owl.name, error)}


def cliente_ollama(cfg):
    """Cliente real (qwen3 por defecto), con la plantilla configurada. Sin tope: P3 corre con tope null."""
    return cl.ClienteOllama(cfg["modelo"], url=cfg["url"], semilla=cfg["semilla"], temperatura=cfg["temperatura"],
                            keep_alive=cfg["keep_alive"], num_ctx=cfg["num_ctx"], techo_ms=cfg["techo_ms"],
                            tope_negociacion_min=None, intentos=cfg["intentos"], timeout_s=cfg["timeout_s"],
                            ruta_registro=cfg.get("_ruta_registro"), medir_costo=cfg["medir_costo"],
                            plantilla=cfg["plantilla_ruta"], plantilla_primera=cfg["plantilla_primera_ruta"])


def avisar_entrada(cfg, avisar=print):
    """Que recibe el LLM en cada mirada."""
    if cfg["entrada_miradas"] == "resumen":
        avisar("Entrada de las miradas: el resumen")
        return
    avisar("Entrada de las miradas: CSV de negociaciones, %s; columnas: %s" % (
        "desde la primera" if cfg["ventana_csv"] == "todo" else "solo las ultimas %d cerradas" % cfg["ventana_csv"],
        "las del archivo" if cfg["columnas_csv"] is None else ", ".join(cfg["columnas_csv"])))
    if cfg["proveedor"] == "ollama":
        avisar("AVISO: el CSV puede no caber en la ventana del modelo (num_ctx = %s) y Ollama recorta el prompt sin "
               "avisar." % cfg["num_ctx"])


# ───────────────────────── un caso ─────────────────────────

def _guardar(dir_caso, caso):
    pl.escribir_json(Path(dir_caso) / "caso.json", caso)


def _verificar(r, deadline):
    """Verificacion de la configuracion: configuracion.json si la corrida cerro el plan; si no, el log."""
    if r["estado"] in pl.ESTADOS_CON_PLAN:
        v = pl.verificar_configuracion(r["carpeta"], deadline, None)
        v["fuente"] = "configuracion.json"
        return v
    if r["estado"] == "puertos_ocupados":
        return None
    return pl.verificar_log_configuracion(r.get("config_log"), deadline, None)


def ejecutar_caso(cfg, n, dir_caso, lanzador, cliente, avisar=print):
    """Ejecuta el caso n. Devuelve el dict de caso.json. Ctrl-C: termina la JVM, guarda el caso como
    "interrumpido" y vuelve a lanzar KeyboardInterrupt."""
    dir_caso = Path(dir_caso)
    dir_caso.mkdir(parents=True, exist_ok=True)
    nombres = nombres_corridas(cfg, n)
    caso = {"pipeline": "P3", "version_p3": VERSION_P3, "caso": n, "escenario": cfg["escenario_archivo"],
            "deadline_inicial_ms": cfg["deadline_inicial"], "max_reinicios": cfg["max_reinicios"],
            "escenario_resumen": escenario_del_owl(cfg), "inicio": pl.cl.ahora(), "inicio_epoch_ms": int(time.time() * 1000),
            "corridas": [], "disparos": [], "terminado": False}
    caso.update(mi.datos_comunes_caso(cfg))
    t0 = time.time()
    tiempos = caso.setdefault("tiempos", {})
    _guardar(dir_caso, caso)

    def cerrar_medicion(contexto=None):
        """Cierra la medicion de costo diferida (VRAM del modelo y registro): si hubo reinicio, apenas se
        relanza JADE (al_lanzar), fuera del tiempo descartado; si no, al final del caso."""
        if cliente.cerrar_medicion():
            _guardar(dir_caso, caso)

    def cerrar(categoria, motivo=None):
        cerrar_medicion()
        mi.cerrar_miradas(caso, categoria)
        caso["categoria"] = categoria
        caso["motivo"] = motivo
        caso["fin"] = pl.cl.ahora()
        tiempos["caso_s"] = round(time.time() - t0, 1)
        caso["terminado"] = True
        _resumir_caso(caso)
        _guardar(dir_caso, caso)
        avisar("Caso %d: %s%s" % (n, categoria.upper(), " (%s)" % motivo if motivo else ""))
        return caso

    # precalentamiento: antes de lanzar JADE, para que la carga del modelo no caiga en el tiempo descartado
    pre = None
    if cfg["precalentar"]:
        avisar("Caso %d: precalentando el modelo %s ..." % (n, cfg["modelo"]))
        pre = cliente.precalentar()
        if pre.get("precalentado") is False:
            avisar("AVISO: no se pudo precalentar (%s); la carga quedara dentro de la latencia." % pre["motivo"])
    caso["precalentamiento"] = pre
    tiempos["precalentamiento_ms"] = pre.get("tiempo_ms") if pre else None
    # datos del modelo (version de Ollama, digest): se leen ahora y quedan guardados en el cliente, para que
    # esas consultas no caigan entre el disparo y la detencion (bitacora E33-E34)
    ti = time.perf_counter()
    cliente.info_modelo()
    tiempos["datos_modelo_ms"] = round((time.perf_counter() - ti) * 1000, 1)
    _guardar(dir_caso, caso)

    try:
        primera = mi.primera_consulta(cfg, caso, cliente, avisar)   # antes de lanzar: no gasta negociaciones
    except KeyboardInterrupt:
        cerrar("interrumpido", "Ctrl-C durante la primera consulta")
        raise
    _guardar(dir_caso, caso)

    vigente = cfg["deadline_inicial"]
    for i, nombre in enumerate(nombres):
        vigilar = i < cfg["max_reinicios"]
        sufijo = "ini" if i == 0 else nombre.rsplit("_", 1)[1]
        estado_disparo = {}

        def al_disparar(negs, d, ctx, vigente=vigente, i=i, estado_disparo=estado_disparo):
            resumen, disparo, variables = mi.armar_disparo(cfg, caso, dir_caso, negs, d, ctx, vigente, pre)
            disparo["corrida"] = i + 1
            avisar("Caso %d: mirada %d, %d negociaciones cerradas (%.0f s): pidiendo la recomendacion al LLM ..." % (
                n, disparo["numero"], d["n_vistas"], d["segundos_desde_lanzamiento"]))
            cliente.pid_java = ctx.get("pid")
            r = mi.consultar(cfg, caso, cliente, resumen, disparo, variables, nombre + "_r01")
            aplicado = r["llm_deadline_aplicado_ms"]
            disparo["reinicia"] = aplicado != vigente
            disparo["accion"] = "reinicio" if aplicado != vigente else "sin_cambio"
            siguiente = mi.decidir_siguiente(cfg, caso, disparo, "reinicio" if aplicado != vigente else None)
            estado_disparo["aplicado"] = aplicado
            _guardar(dir_caso, caso)
            if aplicado == vigente:                  # JADE sigue igual: no hay apuro, se cierra ya
                cerrar_medicion()
            avisar("Caso %d: LLM -> %s ms%s (latencia %.1f s): %s" % (
                n, aplicado, " (RESPALDO: %s)" % r["llm_motivo_respaldo"] if r["llm_uso_respaldo"] else "",
                r["llm_latencia_ms"] / 1000.0, "se reinicia" if aplicado != vigente
                else "sin reinicio; " + mi.texto_siguiente(caso, disparo)))
            return pl.DETENER if aplicado != vigente else siguiente

        avisar("Caso %d: corrida %s con deadline %d ms (sin tope)%s ..." % (
            n, nombre + "_r01", vigente, ", primera mirada en %d" % primera if vigilar else ", sin miradas"))
        r = lanzador.correr(nombre, cfg["escenario_archivo"], {"deadline_ms": vigente}, dir_caso / ("jade_" + sufijo),
                            tope_negociacion_min=None, n_disparo=primera if vigilar else None,
                            al_disparar=al_disparar if vigilar else None, al_lanzar=cerrar_medicion)
        r["deadline_pedido_ms"] = vigente
        r["vigilada"] = vigilar
        r["verificacion"] = _verificar(r, vigente)
        r["plan"] = pl.datos_plan(r["carpeta"]) if r["estado"] in pl.ESTADOS_CON_PLAN else None
        caso["corridas"].append(r)
        tiempos["corrida_%s_s" % sufijo] = r.get("duracion_s")
        _guardar(dir_caso, caso)
        if r["estado"] == "interrumpida":
            cerrar("interrumpido", "Ctrl-C durante la corrida %s" % r["etiqueta"])
            raise KeyboardInterrupt
        if r["estado"] == "puertos_ocupados":
            return cerrar("puertos_ocupados", r["motivo"])
        if r["estado"] == "detenida":
            libres = (r.get("puertos_despues") or {}).get("libres")
            if libres is False:
                return cerrar("puertos_ocupados", "despues de detener %s siguen ocupados: %s" % (
                    r["etiqueta"], r["puertos_despues"]["ocupados"]))
            if libres is None:
                avisar("AVISO: no se pudo comprobar los puertos de JADE (sin psutil ni netstat).")
            vigente = estado_disparo["aplicado"]
            continue
        break

    final = caso["corridas"][-1]
    hubo_reinicio = len(caso["corridas"]) > 1
    if not caso["disparos"]:
        if final["estado"] in pl.ESTADOS_CON_PLAN:
            return cerrar("sin_disparo", "la corrida cerro %s negociaciones y la primera mirada era en %d" % (
                (final.get("plan") or {}).get("negociaciones_total"), primera))
        return cerrar("inicial_fallida", "%s: %s" % (final["estado"], final.get("motivo")))
    if final["estado"] not in pl.ESTADOS_CON_PLAN or final["plan"] is None:
        return cerrar("reinicio_fallida" if hubo_reinicio else "inicial_fallida",
                      "%s: %s" % (final["estado"], final.get("motivo")))
    problemas = ["%s: %s" % (c["etiqueta"], "; ".join(c["verificacion"]["problemas"]))
                 for c in caso["corridas"] if c.get("verificacion") and not c["verificacion"]["ok"]]
    if problemas:
        return cerrar("configuracion_no_verificada", " | ".join(problemas))
    if not final["plan"]["valida_p1"]:
        return cerrar("no_valida", pl.motivo_invalidez(final["plan"], DESCRIPCION["no_valida"]))
    de_respaldo = [x["llm"]["llm_motivo_respaldo"] for x in caso["disparos"]
                   if x.get("reinicia") and x["llm"]["llm_uso_respaldo"]]      # lo cambio el respaldo, no el LLM
    if hubo_reinicio:
        return cerrar("reinicio_respaldo", de_respaldo[0]) if de_respaldo else cerrar("reinicio")
    ultimo = caso["disparos"][-1]
    if ultimo.get("reinicia"):                      # pidio detener, pero la corrida termino sola antes
        ultimo["accion"] = "cambio_tarde"
        caso["fin_miradas"]["motivo"] = "corrida_termino"
        if de_respaldo:
            return cerrar("sin_reinicio_respaldo", "%s; la corrida termino antes de detenerla" % de_respaldo[0])
        return cerrar("sin_reinicio", "el LLM cambio el deadline pero la corrida termino antes de detenerla")
    if all(x["llm"]["llm_uso_respaldo"] for x in caso["disparos"]):
        return cerrar("sin_reinicio_respaldo", ultimo["llm"]["llm_motivo_respaldo"])
    return cerrar("sin_reinicio")


def _resumir_caso(caso):
    """Campos planos del caso: plan final, deadline final y lo descartado."""
    corridas = caso.get("corridas") or []
    final = corridas[-1] if corridas else {}
    detenidas = [c for c in corridas if c.get("estado") == "detenida"]
    plan = final.get("plan") or {}
    caso["hubo_reinicio"] = len(corridas) > 1
    caso["reinicios"] = len(detenidas)
    caso["deadline_final_ms"] = final.get("deadline_pedido_ms")
    caso["plan_final"] = {"etiqueta": final.get("etiqueta"), "estado": final.get("estado"),
                          "toneladas_descargadas_en_turno": plan.get("toneladas_descargadas_en_turno"),
                          "solapes_total": plan.get("solapes_total"), "solapes_por_pala": plan.get("solapes_por_pala"),
                          "corrida_valida": plan.get("corrida_valida"), "valida": plan.get("valida_p1")}
    caso["descartado"] = {
        "corridas": [c.get("etiqueta") for c in detenidas],
        "segundos": round(sum(((c.get("detencion_epoch_ms") or c.get("fin_epoch_ms") or 0)
                               - (c.get("inicio_epoch_ms") or 0)) / 1000.0 for c in detenidas), 1) if detenidas else 0,
        # del lanzamiento de la detenida al de la siguiente: incluye terminar la JVM, esperar los puertos
        # y copiar los crudos
        "segundos_hasta_relanzar": round(sum((corridas[j + 1]["inicio_epoch_ms"] - c["inicio_epoch_ms"]) / 1000.0
                                             for j, c in enumerate(corridas[:-1])
                                             if c.get("estado") == "detenida" and c.get("inicio_epoch_ms")
                                             and corridas[j + 1].get("inicio_epoch_ms")), 1) if detenidas else 0,
        "negociaciones": sum(c.get("negociaciones_al_detener") or 0 for c in detenidas) if detenidas else 0,
        "puertos_despues": [c.get("puertos_despues") for c in detenidas]}


# ───────────────────────── salidas ─────────────────────────

COLUMNAS_CSV = [
    "caso", "categoria", "motivo", "hubo_reinicio", "deadline_inicial_ms", "disparo_n_vistas",
    "disparo_negociaciones_leidas", "disparo_s"] + mi.COLUMNAS_LLM + [
    "precalentamiento_ms", "precalentado", "descartado_s", "descartado_negociaciones", "puertos_libres",
    "deadline_final_ms", "etiqueta_final", "estado_final", "toneladas_final", "solapes_final", "valida_final",
    "configuracion_ok", "caso_s", "carpeta_final",
]


def fila_caso(caso):
    """disparo_*: la primera mirada; columnas del LLM: miradas.campos_llm."""
    d = (caso.get("disparos") or [{}])[0]
    pre = caso.get("precalentamiento") or {}
    pf, des = caso.get("plan_final") or {}, caso.get("descartado") or {}
    corridas = caso.get("corridas") or []
    vers = [c.get("verificacion") for c in corridas if c.get("verificacion")]
    puertos = [p.get("libres") for p in des.get("puertos_despues") or [] if p]
    return {
        "caso": caso.get("caso"), "categoria": caso.get("categoria"), "motivo": caso.get("motivo"),
        "hubo_reinicio": caso.get("hubo_reinicio"), "deadline_inicial_ms": caso.get("deadline_inicial_ms"),
        "disparo_n_vistas": d.get("n_vistas"),
        "disparo_negociaciones_leidas": d.get("negociaciones_leidas"), "disparo_s": d.get("segundos_desde_lanzamiento"),
        **mi.campos_llm(caso),
        "precalentamiento_ms": pre.get("tiempo_ms"), "precalentado": pre.get("precalentado"),
        "descartado_s": des.get("segundos"), "descartado_negociaciones": des.get("negociaciones"),
        "puertos_libres": (all(puertos) if puertos and None not in puertos else None) if puertos else None,
        "deadline_final_ms": caso.get("deadline_final_ms"), "etiqueta_final": pf.get("etiqueta"),
        "estado_final": pf.get("estado"), "toneladas_final": pf.get("toneladas_descargadas_en_turno"),
        "solapes_final": pf.get("solapes_total"), "valida_final": pf.get("valida"),
        "configuracion_ok": all(v["ok"] for v in vers) if vers else None,
        "caso_s": (caso.get("tiempos") or {}).get("caso_s"),
        "carpeta_final": corridas[-1].get("carpeta") if corridas else None,
    }


def escribir_csv(ruta, casos):
    mi.escribir_filas(ruta, COLUMNAS_CSV, [fila_caso(c) for c in casos])


def _f(v, fmt="%s"):
    return "—" if v is None or v == "" else fmt % v


def tabla_md(cfg, casos):
    filas = [fila_caso(c) for c in casos]
    l = ["# P3 · %s · escenario %s" % (cfg["nombre"], cfg["escenario_corto"]), "",
         "- Deadline inicial: %d ms; tope de la negociacion: ninguno (null); el LLM decide cuando "
         "mirar (maximo %d consultas por caso, contada la primera); un solo cambio, con reinicio." % (
             cfg["deadline_inicial"], cfg["max_consultas"]),
         "- Modelo `%s` (temperatura %s, semilla %s), plantilla %s (%s); techo %d ms; %d intentos antes del respaldo."
         % (cfg["modelo"], cfg["temperatura"], cfg["semilla"], cfg["plantilla_version"],
            os.path.basename(cfg["plantilla_ruta"]), cfg["techo_ms"], cfg["intentos"]),
         "- El plan de P3 es el de la ultima corrida. Valida = `corrida_valida`, 0 solapes por pala y toneladas > 0.",
         "- Deadline LLM: el de la ultima mirada. Latencia LLM: suma de todas las consultas.", "",
         "| caso | categoria | miradas (neg.) | fin de las miradas | deadline LLM (ms) | respaldo | reinicio | descartado | "
         "puertos libres | deadline final | t final | solapes | valida | latencia LLM (s) | caso (min) |",
         "|---:|---|---|---|---:|:---:|:---:|---|:---:|---:|---:|---:|:---:|---:|---:|"]
    for f in filas:
        l.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            f["caso"], _f(f["categoria"]), _f(f["miradas_en"]), _f(f["fin_miradas"]), _f(f["llm_deadline_aplicado_ms"]),
            "si" if f["llm_uso_respaldo"] else ("no" if f["llm_modelo"] else "—"),
            "si" if f["hubo_reinicio"] else "no",
            "%s s, %s neg." % (_f(f["descartado_s"]), _f(f["descartado_negociaciones"])) if f["hubo_reinicio"] else "—",
            _f(f["puertos_libres"]), _f(f["deadline_final_ms"]), _f(f["toneladas_final"]), _f(f["solapes_final"]),
            _f(f["valida_final"]), _f(f["llm_latencia_ms"] and f["llm_latencia_ms"] / 1000.0, "%.1f"),
            _f(f["caso_s"] and f["caso_s"] / 60.0, "%.1f")))
    motivos = [f for f in filas if f["motivo"]]
    if motivos:
        l += ["", "Motivos:"] + ["- caso %s (%s): %s" % (f["caso"], f["categoria"], f["motivo"]) for f in motivos]
    return "\n".join(l) + "\n"


def escribir_salidas(dir_p3, cfg, casos):
    escribir_csv(Path(dir_p3) / "p3_casos.csv", casos)
    mi.escribir_miradas(Path(dir_p3) / "p3_miradas.csv", casos)
    tmp = Path(dir_p3) / "p3_tabla.md.tmp"
    tmp.write_text(tabla_md(cfg, casos), encoding="utf-8")
    os.replace(tmp, Path(dir_p3) / "p3_tabla.md")


# ───────────────────────── entrada ─────────────────────────

def _config_publica(cfg):
    return {k: v for k, v in cfg.items() if not k.startswith("_")}


def preparar(config=None):
    """(cfg, carpeta de P3). Valida y comprueba que las etiquetas no existan."""
    cfg = validar_config_p3(config)
    existentes = [et for n in range(1, cfg["repeticiones"] + 1) for et in etiquetas(cfg, n)
                  if pl.carpeta_corrida(et).exists()]
    if existentes:
        raise ValueError("ya existen corridas con el nombre '%s' (%s): usa otro nombre"
                         % (cfg["nombre"], ", ".join(existentes[:3]) + (" ..." if len(existentes) > 3 else "")))
    salida = Path(cfg["salida"]) if cfg["salida"] else Path(pl.cl.REPO) / "corridas" / "_p3"
    return cfg, salida / ("%s_%s" % (cfg["nombre"], pl.marca_fecha()))


def ejecutar_p3(config=None, *, lanzador=None, fabrica_cliente=None, avisar=print):
    """Ejecuta P3 completo. config: dict (ver DEFECTOS).

    lanzador: objeto con correr(nombre, escenario, parametros, dir_lote, tope_negociacion_min, n_disparo,
              al_disparar) (defecto pipelines.LanzadorJadeVivo). fabrica_cliente: funcion(cfg) -> cliente LLM
              (defecto ClienteOllama; con el defecto se comprueba antes que Ollama tenga el modelo).
    Devuelve {"carpeta", "casos", "por_categoria", "tabla", "csv", "detenido"}. Ctrl-C: guarda lo hecho
    y vuelve a lanzar KeyboardInterrupt.
    """
    cfg, dir_p3 = preparar(config)
    if fabrica_cliente is None and cfg["proveedor"] == "gemini":
        fabrica_cliente = cl.cliente_gemini_de_config
    elif fabrica_cliente is None:
        version, faltan = cm.verificar_ollama(cfg["url"], [cfg["modelo"]])
        if faltan:
            raise ValueError("Ollama (%s) no tiene el modelo %s: instalalo con 'ollama pull %s'"
                             % (version, cfg["modelo"], cfg["modelo"]))
        fabrica_cliente = cliente_ollama
    if lanzador is None:
        lanzador = pl.LanzadorJadeVivo(tiempo_maximo_min=cfg["tiempo_maximo_por_corrida_min"], compilar=cfg["compilar"],
                                       intervalo_s=cfg["intervalo_lectura_s"], espera_puertos_s=cfg["espera_puertos_s"])
    dir_p3.mkdir(parents=True, exist_ok=True)
    pl.escribir_json(dir_p3 / "p3_config.json", {"version_p3": VERSION_P3, "inicio": pl.cl.ahora(),
                                                 "config": _config_publica(cfg)})
    cfg["_ruta_registro"] = str(dir_p3 / "llm_registro.json")
    cliente = fabrica_cliente(cfg)
    if cfg["proveedor"] == "gemini":
        cliente.info_modelo()            # el modelo existe y responde (ErrorAPILLM -> se detiene)
    avisar("P3 %s: %d caso(s), escenario %s, deadline inicial %d ms, maximo %d consultas, un reinicio, modelo %s, "
           "plantilla %s. Carpeta: %s" % (cfg["nombre"], cfg["repeticiones"], cfg["escenario_corto"],
                                          cfg["deadline_inicial"], cfg["max_consultas"],
                                          cfg["modelo"], cfg["plantilla_version"], dir_p3))
    avisar_entrada(cfg, avisar)
    casos, detenido = [], False
    try:
        for n in range(1, cfg["repeticiones"] + 1):
            if (dir_p3 / "DETENER").exists():
                avisar("Se pidio detener P3: no se ejecutan mas casos.")
                detenido = True
                break
            casos.append(ejecutar_caso(cfg, n, dir_p3 / ("caso_c%02d" % n), lanzador, cliente, avisar))
            escribir_salidas(dir_p3, cfg, casos)
    except KeyboardInterrupt:
        caso = pl.leer_json(dir_p3 / ("caso_c%02d" % (len(casos) + 1)) / "caso.json")
        if caso is not None:
            casos.append(caso)
        escribir_salidas(dir_p3, cfg, casos)
        raise
    escribir_salidas(dir_p3, cfg, casos)
    por_cat = {}
    for c in casos:
        por_cat[c.get("categoria")] = por_cat.get(c.get("categoria"), 0) + 1
    avisar("P3 terminado: %s. Tabla: %s" % (", ".join("%s %d" % kv for kv in sorted(por_cat.items(), key=str)),
                                             dir_p3 / "p3_tabla.md"))
    return {"carpeta": str(dir_p3), "casos": casos, "por_categoria": por_cat, "detenido": detenido,
            "tabla": str(dir_p3 / "p3_tabla.md"), "csv": str(dir_p3 / "p3_casos.csv")}


def simular(config=None, avisar=print):
    """Muestra que haria P3, sin compilar, correr ni llamar al LLM. Devuelve la lista de corridas por caso."""
    cfg, dir_p3 = preparar(config)
    esc = escenario_del_owl(cfg)
    avisar("SIMULACION de P3: no se compila, no se corre JADE ni se llama al LLM.")
    avisar("Carpeta: %s" % dir_p3)
    avisar("Escenario: %s (%s; %s palas, %s camiones, leidos de: %s); deadline inicial %d ms; tope de la "
           "negociacion: ninguno (null); tiempo maximo por corrida: %s" % (
               cfg["escenario_corto"], cfg["escenario_archivo"], esc["palas"], esc["camiones"], esc["fuente"],
               cfg["deadline_inicial"], "sin limite" if cfg["tiempo_maximo_por_corrida_min"] is None
               else "%g min" % cfg["tiempo_maximo_por_corrida_min"]))
    avisar("Miradas: el LLM decide cuando (minimo %d negociaciones cerradas; si falla la primera consulta, en %d); "
           "maximo %d consultas por caso, contada la primera; un solo reinicio; puertos %s"
           % (cl.MINIMO_MIRADA, cfg["primera_mirada_respaldo"], cfg["max_consultas"], ", ".join(str(p) for p in pl.PUERTOS_JADE)))
    avisar_entrada(cfg, avisar)
    avisar("LLM: %s en %s (temperatura %s, semilla %s, keep_alive %s, num_ctx %s); plantilla %s (%s); techo %d ms; "
           "%d intentos; precalentar %s" % (cfg["modelo"], cfg["url"], cfg["temperatura"], cfg["semilla"],
                                            cfg["keep_alive"], cfg["num_ctx"], cfg["plantilla_version"],
                                            cfg["plantilla_ruta"], cfg["techo_ms"], cfg["intentos"],
                                            "si" if cfg["precalentar"] else "no"))
    plan = []
    for n in range(1, cfg["repeticiones"] + 1):
        ets = etiquetas(cfg, n)
        plan.append({"caso": n, "corridas": ets})
        avisar("  caso %d: LLM (cuando mirar)  ->  corridas/%s (deadline %d, miradas del LLM)  ->  si cambia: se "
               "detiene y corridas/%s (deadline del LLM, sin miradas)" % (n, ets[0], cfg["deadline_inicial"], ets[1]))
    avisar("Duracion: sin reinicio, 1 corrida (~25 min en pequeno con 5000 ms); con reinicio, unos minutos "
           "descartados + 1 corrida con el deadline del LLM (49 min con 8000 ms en pequeno, bitacora E27).")
    return plan


def ventana_de_texto(texto):
    return texto if texto == "todo" else int(texto)


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Pipeline P3: el LLM decide cuando mirar la corrida; la primera "
                                            "vez que cambia el deadline, reinicio con ese deadline fijo.")
    p.add_argument("--config", help="JSON con la configuracion (claves de DEFECTOS); las opciones la sobrescriben")
    p.add_argument("--escenario", help="pequeno, mediano, grande o un .owl")
    p.add_argument("--deadline", type=int, dest="deadline_inicial", help="deadline inicial en ms (defecto 5000)")
    p.add_argument("--max-consultas", type=int, dest="max_consultas",
                   help="tope de llamadas al LLM por caso, contada la primera (defecto 10)")
    p.add_argument("--entrada-miradas", dest="entrada_miradas", choices=("resumen", "csv"),
                   help="que recibe el LLM en cada mirada (defecto resumen)")
    p.add_argument("--ventana-csv", dest="ventana_csv", type=ventana_de_texto,
                   help="con csv: todo, o K = solo las ultimas K negociaciones cerradas (defecto todo)")
    p.add_argument("--repeticiones", type=int)
    p.add_argument("--nombre")
    p.add_argument("--modelo", help="modelo de Ollama (defecto %s)" % MODELO_POR_DEFECTO)
    p.add_argument("--plantilla", help="ruta de la plantilla del prompt (defecto: la de la Fase 2)")
    p.add_argument("--salida", help="carpeta de salida (defecto corridas/_p3)")
    p.add_argument("--simular", action="store_true", help="muestra que haria, sin ejecutar nada")
    a = p.parse_args(argv)
    claves = ("escenario", "deadline_inicial", "max_consultas", "entrada_miradas", "ventana_csv", "repeticiones", "nombre", "modelo",
              "plantilla", "salida")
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
        ejecutar_p3(datos)
        return 0
    except (ValueError, RuntimeError, pl.ErrorLote, OSError) as e:
        print("ERROR: %s" % e, file=sys.stderr, flush=True)
        return 2
    except KeyboardInterrupt:
        print("\nP3 interrumpido: se termino la JVM y el caso quedo como 'interrumpido'.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
