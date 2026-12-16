#!/usr/bin/env python3
"""Resumen de los registros de la negociacion inicial (pieza 1 del componente LLM).

Una sola funcion de resumen, resumir(), para los tres pipelines: P1 la llama
con el registro completo y P2/P3 con el registro parcial leido en vivo.

Principio: solo resume lo que el sistema ya registra (conteos, porcentajes y
estadisticas simples de columnas existentes). No agrega variables nuevas.

FUENTE DE DATOS
  Los pipelines leen el CSV crudo <prefijo>negotiations.csv (CsvNegotiationsLogger),
  en vivo en la raiz del repo o su copia en corridas/<etiqueta>/registros_negociacion/,
  con el filtro de la fase inicial de EstadisticasPlanInicial: t_sim_ms = -1 y,
  si se conoce la captura del plan, fin <= captura. Las horas del crudo son epoch
  en ms: no dependen de la zona horaria.
  negociacion_inicial.csv (EstadisticasPlanInicial) tambien se puede leer, pero
  solo se usa para VALIDAR (pruebas de equivalencia): escribe las horas como
  texto en la zona horaria del JVM, sin zona, y al leerlas se asume la zona del
  PC que lee.

ORDEN
  Las negociaciones se toman en el orden del archivo, que es el orden en que se
  escribieron (cada fila se escribe al cerrar la negociacion; la columna
  timestamp es monotona). No se reordenan. finNegociacion puede tener pequenas
  inversiones respecto de ese orden: en las 15 corridas base se midieron hasta
  3 ms (palas que cierran casi a la vez). Por eso:
    - fin_ultima_ms (lo usa el monitor) = fin de la ULTIMA FILA del archivo;
    - minutos_transcurridos = (maximo fin - minimo inicio) / 60000, igual que
      duracion_negociacion_inicial_ms de EstadisticasPlanInicial.

DEFINICIONES (sobre las negociaciones vistas; porcentajes con 1 decimal)
  pct_con_ganador          motivo "recibi inform. ganador acepto" (ShovelAgent.java:595)
  pct_todos_responden_sin_propuesta_valida
                           motivo EXACTO "No hubieron propuestas" (barrido normal, :236).
                           Hasta la version 2 del resumen se llamaba pct_sin_propuestas.
  pct_cierre_deadline      motivo "deadline cumplido. No hubieron propuestas" (:492)
                           (resumen_plan.json cuenta ambos en negociaciones_sin_propuestas,
                           porque usa contains, EstadisticasPlanInicial.java:357)
  pct_llega_deadline       duracion_ms >= deadline_ms - tolerancia_ms (defecto 10 ms)
  pct_disconfirm           motivo "recibi Disconfirm" (:608). INCLUYE DISCONFIRM
                           ESPURIOS del codigo original: el camion se compara
                           consigo mismo o con CFPs que aun no proceso (H19,
                           HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md, verificado: cerca
                           de la mitad en el escenario pequeno). Esta nota NO va
                           en el JSON que lee el LLM.
  pct_refuse_tras_request  motivo "recibi refuse despues de request" (:575)
  pct_sin_compatibles      motivo "Sin propuestas compatibles con la agenda (re-oferta)" (:992)
  duracion_mediana_ms / duracion_maxima_ms   columna duracion
  propuestas_promedio      columna proposesRecibidas (2 decimales)
  La duracion depende casi solo del deadline (H30): no es el indicador central.

PLAN (version 2 del resumen)
  El bloque "plan" COPIA, sin calcular nada, cuatro campos de resumen_plan.json:
  toneladas_descargadas_en_turno (la metrica principal de la tesis), ciclos_planificados_en_turno,
  solapes_total y corrida_valida. Solo existe con el registro completo (P1, resumir_corrida sin
  fraccion); en vivo (P2/P3) y en los cortes vale null. No se lee schedules.csv.

MENSAJES (opcional, apagado por defecto)
  Filas SEND de <prefijo>messages.csv por performative, con t_sim_ms = -1: es el
  mismo conteo que envios_por_tipo de resumen_plan.json. Con el registro
  completo se cuentan las filas con timestamp <= captura del plan; en un corte
  parcial, las filas con timestamp <= el de la ultima negociacion vista. Se
  comparan los textos de fecha (mismo formato, mismo reloj): no depende de la
  zona horaria.

RESPUESTAS DE LOS CAMIONES (version 4 del resumen; bloque "respuestas_camiones", ver leer_respuestas)
  Salen de <prefijo>messages.csv: negotiations.csv no guarda las respuestas que llegan despues del cierre.
  tiempo = hora en que la pala recibe la primera respuesta de cada camion (fila RECEIVE, PROPOSE o REFUSE) menos
  hora en que la pala envio la convocatoria (fila SEND, CFP). Despues del cierre = recibida despues de
  finNegociacion. Se cuentan solo negociaciones vistas y, si la negociacion sigue en curso, solo lo recibido
  hasta la marca de la ultima vista: en ese caso las respuestas que todavia no llegan no se conocen.
  Sin messages.csv el bloque vale null.

Uso:
  python3 -m llm.resumen_logs corridas/<etiqueta>            (en Windows: python)
  python3 -m llm.resumen_logs <prefijo>negotiations.csv --deadline 5000
  opciones: --fraccion 0.25 --tramos 3 --tolerancia 10 --ultimas 0 --mensajes [RUTA]
            --compacto --tamano
"""
import argparse
import collections
import glob
import json
import math
import os
import statistics
import sys
from datetime import datetime

VERSION_RESUMEN = 4   # 2 (2026-12-07): agrega el bloque "plan" (ver bloque_plan)
                      # 3 (2026-12-07): pct_sin_propuestas pasa a llamarse
                      #   pct_todos_responden_sin_propuesta_valida (mismo calculo; BITACORA E24)
                      # 4 (2026-12-16): agrega el bloque "respuestas_camiones" (BITACORA_DANI, X8b)

MOTIVO_GANADOR = "recibi inform. ganador acepto"
MOTIVO_SIN_PROPUESTAS = "No hubieron propuestas"
MOTIVO_CIERRE_DEADLINE = "deadline cumplido. No hubieron propuestas"
MOTIVO_DISCONFIRM = "recibi Disconfirm"
MOTIVO_REFUSE_TRAS_REQUEST = "recibi refuse despues de request"
MOTIVO_SIN_COMPATIBLES = "Sin propuestas compatibles con la agenda (re-oferta)"

FORMATO_CRUDO = "crudo"          # <prefijo>negotiations.csv
FORMATO_INICIAL = "inicial"      # negociacion_inicial.csv (solo para validar)

FMT_FECHA = "%Y-%m-%d %H:%M:%S.%f"
TOLERANCIA_MS = 10
TRAMOS = 3

# Los nueve parametros de negociacion, con su clave en configuracion.json.
PARAMETROS_NEGOCIACION = (
    ("deadline_ms", ("deadline_ms",)),
    ("umbral_confirmacion_ms", ("umbral_confirmacion_ms",)),
    ("prob_disconfirm", ("prob_disconfirm",)),
    ("peso_espera_pala", ("pesos_seleccion_pala", "w_espera_pala")),
    ("peso_viaje_vacio", ("pesos_seleccion_pala", "w_viaje_vacio")),
    ("peso_viaje_cargado", ("pesos_seleccion_pala", "w_viaje_cargado")),
    ("peso_espera_descarga", ("pesos_seleccion_pala", "w_espera_descarga")),
    ("peso_capacidad", ("pesos_seleccion_pala", "w_capacidad")),
    ("paso_reoferta_ms", ("paso_reoferta_ms",)),
)

Negociacion = collections.namedtuple("Negociacion", [
    "pala", "inicio_ms", "fin_ms", "duracion_ms", "conversacion", "motivo", "ganador",
    "propuestas", "rechazos", "t_sim_ms",
    "marca",   # columna timestamp del crudo (texto, hora de escritura); None en el formato inicial
    "fila",    # numero de fila de datos en el archivo (1 = primera despues del encabezado)
])


# ── Lectura ─────────────────────────────────────────────────────────────────

def detectar_formato(encabezado):
    """FORMATO_CRUDO o FORMATO_INICIAL segun la linea de encabezado (recorta espacios)."""
    cols = [c.strip() for c in encabezado.strip().split(",")]
    if "t_sim_ms" in cols and "finNegociacion" in cols:
        return FORMATO_CRUDO
    if "motivo_cierre" in cols and "id_conversacion" in cols:
        return FORMATO_INICIAL
    raise ValueError("encabezado de negociaciones no reconocido: %r" % encabezado[:200])


def _epoch_local(texto):
    """'yyyy-MM-dd HH:mm:ss.SSS' en la zona horaria de ESTE PC -> epoch ms."""
    return int(round(datetime.strptime(texto.strip(), FMT_FECHA).timestamp() * 1000))


def _epoch_ingenuo(texto):
    """'yyyy-MM-dd HH:mm:ss.SSS' leido como si fuera UTC -> ms (sirve para restar fechas)."""
    d = datetime.strptime(texto.strip(), FMT_FECHA)
    return int(round((d - datetime(1970, 1, 1)).total_seconds() * 1000))


def parsear_linea(linea, formato, fila=0):
    """Una linea de datos -> Negociacion. ValueError si no se puede leer.

    El motivo de cierre queda en el medio de la fila: se toman las columnas fijas
    desde la izquierda y desde la derecha, asi una coma en el motivo no rompe nada.
    """
    c = linea.rstrip("\r\n").split(",")
    if formato == FORMATO_CRUDO:
        # timestamp,agent,inicio,fin,conversationId,content,duracion,ganador,proposes,refuses,informs,cancels,t_sim_ms
        if len(c) < 13:
            raise ValueError("fila con %d columnas" % len(c))
        izq, der = c[:5], c[-7:]
        motivo = ",".join(c[5:len(c) - 7]).strip()
        ganador = der[1].strip()
        return Negociacion(
            pala=izq[1].strip(), inicio_ms=int(izq[2]), fin_ms=int(izq[3]), duracion_ms=int(der[0]),
            conversacion=izq[4].strip(), motivo=motivo,
            ganador=None if ganador in ("", "null") else ganador,
            propuestas=int(der[2]), rechazos=int(der[3]), t_sim_ms=int(der[6]),
            marca=izq[0].strip(), fila=fila)
    if formato == FORMATO_INICIAL:
        # pala,inicio,fin,duracion_ms,propuestas,rechazos,ganador,acepto,motivo_cierre,id_conversacion
        if len(c) < 10:
            raise ValueError("fila con %d columnas" % len(c))
        izq = c[:8]
        motivo = ",".join(c[8:len(c) - 1]).strip()
        ganador = izq[6].strip()
        return Negociacion(
            pala=izq[0].strip(), inicio_ms=_epoch_local(izq[1]), fin_ms=_epoch_local(izq[2]),
            duracion_ms=int(izq[3]), conversacion=c[-1].strip(), motivo=motivo,
            ganador=None if ganador in ("", "null") else ganador,
            propuestas=int(izq[4]), rechazos=int(izq[5]), t_sim_ms=None, marca=None, fila=fila)
    raise ValueError("formato desconocido: %r" % formato)


def es_fase_inicial(neg, captura_ms=None):
    """Filtro de EstadisticasPlanInicial.leerNegociaciones: t_sim_ms = -1 y fin <= captura."""
    if neg.t_sim_ms is not None and neg.t_sim_ms != -1:
        return False
    return captura_ms is None or neg.fin_ms <= captura_ms


class LectorIncremental:
    """Lee un CSV de negociaciones que sigue creciendo, retomando desde el ultimo byte leido.

    - Ignora (y guarda para la proxima lectura) una ultima linea sin salto de linea.
    - Tolera que el archivo todavia no exista (devuelve []).
    - Si el archivo se achica (la corrida siguiente lo borra al iniciar), vuelve a
      empezar desde el byte 0 y lo anota en avisos.
    - Con solo_fase_inicial (defecto) aplica es_fase_inicial(captura_ms).
    Sirve igual para el archivo completo: una sola llamada a leer_nuevas().
    """

    def __init__(self, ruta, captura_ms=None, solo_fase_inicial=True):
        self.ruta = ruta
        self.captura_ms = captura_ms
        self.solo_fase_inicial = solo_fase_inicial
        self.formato = None
        self.posicion = 0          # bytes ya consumidos (hasta el ultimo salto de linea)
        self.filas_leidas = 0      # filas de datos completas leidas (antes del filtro)
        self.filas_malas = 0
        self.filas_filtradas = 0   # leidas pero fuera de la fase inicial
        self.reinicios = 0
        self.avisos = []

    def _reiniciar(self):
        self.formato = None
        self.posicion = 0
        self.filas_leidas = self.filas_malas = self.filas_filtradas = 0

    def leer_nuevas(self):
        """Negociaciones nuevas desde la lectura anterior, en el orden del archivo."""
        try:
            tam = os.path.getsize(self.ruta)
        except OSError:
            return []
        if tam < self.posicion:
            self.reinicios += 1
            self.avisos.append("el archivo se achico (%d < %d bytes): se lee de nuevo desde el inicio"
                               % (tam, self.posicion))
            self._reiniciar()
        if tam == self.posicion:
            return []
        with open(self.ruta, "rb") as f:
            f.seek(self.posicion)
            datos = f.read(tam - self.posicion)
        corte = datos.rfind(b"\n")
        if corte < 0:
            return []                      # solo una linea incompleta: esperar
        completo = datos[:corte + 1]
        self.posicion += len(completo)
        lineas = completo.decode("utf-8", errors="replace").split("\n")[:-1]
        nuevas = []
        for linea in lineas:
            if self.formato is None:
                if not linea.strip():
                    continue
                self.formato = detectar_formato(linea)
                continue
            if not linea.strip():
                continue
            self.filas_leidas += 1
            try:
                n = parsear_linea(linea, self.formato, self.filas_leidas)
            except ValueError:
                self.filas_malas += 1
                continue
            if self.solo_fase_inicial and not es_fase_inicial(n, self.captura_ms):
                self.filas_filtradas += 1
                continue
            nuevas.append(n)
        return nuevas


def leer_negociaciones(ruta, captura_ms=None, solo_fase_inicial=True):
    """Lee el archivo completo (crudo o negociacion_inicial.csv) -> lista de Negociacion."""
    return LectorIncremental(ruta, captura_ms, solo_fase_inicial).leer_nuevas()



# Columnas de <prefijo>negotiations.csv (CsvNegotiationsLogger.HEADER, sin espacios)
COLUMNAS_CRUDO = ("timestamp", "agent", "inicioNegociacion", "finNegociacion", "conversationId", "content", "duracion",
                  "ganador", "proposesRecibidas", "refusesRecibidas", "informRecibidos", "cancelRecibidos", "t_sim_ms")
COLUMNA_DEADLINE = "deadline_ms"          # agregada por recortar_csv: el deadline con que empezo cada negociacion


def recortar_csv(ruta, negociaciones, deadline_ms, columnas=None, cambios=None):
    """Texto CSV con las filas de `negociaciones` (leidas antes de ese mismo archivo crudo), en su orden.

    columnas: None = el encabezado y las filas tal como estan en el archivo; o una lista de COLUMNAS_CRUDO y
    COLUMNA_DEADLINE, en el orden pedido. Si hubo cambios de deadline se agrega COLUMNA_DEADLINE al final aunque no se
    haya pedido: el crudo no dice con que deadline empezo cada negociacion. ValueError si el archivo ya no trae esas
    filas."""
    with open(ruta, "rb") as f:
        datos = f.read()
    lineas = [x.rstrip("\r") for x in datos.decode("utf-8", errors="replace").split("\n")[:-1] if x.strip()]
    if not lineas or detectar_formato(lineas[0]) != FORMATO_CRUDO:
        raise ValueError("%s no es un CSV crudo de negociaciones" % ruta)
    con_deadline = bool(cambios) and COLUMNA_DEADLINE not in (columnas or ())
    cols = list(columnas) if columnas is not None else None
    salida = [(lineas[0] if cols is None else ",".join(cols)) + ("," + COLUMNA_DEADLINE if con_deadline else "")]
    for n in negociaciones:
        if n.fila >= len(lineas) or parsear_linea(lineas[n.fila], FORMATO_CRUDO, n.fila) != n:
            raise ValueError("la fila %d de %s no es la negociacion leida antes (%s)" % (n.fila, ruta, n.conversacion))
        deadline = str(deadline_al_iniciar(n, deadline_ms, cambios))
        if cols is None:
            texto = lineas[n.fila]
        else:
            c = lineas[n.fila].split(",")
            valores = dict(zip(COLUMNAS_CRUDO, c[:5] + [",".join(c[5:len(c) - 7])] + c[-7:]))
            valores[COLUMNA_DEADLINE] = deadline
            texto = ",".join(valores[k] for k in cols)
        salida.append(texto + ("," + deadline if con_deadline else ""))
    return "\n".join(salida)


class LectorMensajes:
    """Cuenta filas SEND por performative de <prefijo>messages.csv, de forma incremental.

    Mismo criterio que envios_por_tipo de EstadisticasPlanInicial (filas con al
    menos 9 columnas, t_sim_ms = -1, columna agentAction exactamente "SEND").
    contar(hasta_marca) cuenta solo las filas con timestamp <= hasta_marca (texto
    'yyyy-MM-dd HH:mm:ss.SSS'); las posteriores quedan pendientes para la
    proxima llamada. Sin hasta_marca cuenta todo lo leido.
    """

    def __init__(self, ruta):
        self.ruta = ruta
        self.posicion = 0
        self.encabezado_leido = False
        self.conteo = collections.Counter()
        self.pendientes = []       # (marca, performative) con marca > ultimo corte
        self.reinicios = 0
        self.avisos = []

    def _leer(self):
        try:
            tam = os.path.getsize(self.ruta)
        except OSError:
            return []
        if tam < self.posicion:
            self.reinicios += 1
            self.avisos.append("messages.csv se achico: se lee de nuevo desde el inicio")
            self.posicion, self.encabezado_leido = 0, False
            self.conteo.clear()
            self.pendientes = []
        if tam == self.posicion:
            return []
        with open(self.ruta, "rb") as f:
            f.seek(self.posicion)
            datos = f.read(tam - self.posicion)
        corte = datos.rfind(b"\n")
        if corte < 0:
            return []
        self.posicion += corte + 1
        filas = []
        for linea in datos[:corte + 1].decode("utf-8", errors="replace").split("\n")[:-1]:
            if not self.encabezado_leido:
                self.encabezado_leido = True
                continue
            c = linea.rstrip("\r").split(",")
            if len(c) < 9 or c[-1].strip() != "-1" or c[2] != "SEND":
                continue
            filas.append((c[0].strip(), c[5].strip()))
        return filas

    def contar(self, hasta_marca=None):
        """Lee lo nuevo y devuelve {"envios_por_performative": {...}, "envios_total": n}."""
        candidatas = self.pendientes + self._leer()
        self.pendientes = []
        for marca, perf in candidatas:
            if hasta_marca is None or marca <= hasta_marca:
                self.conteo[perf] += 1
            else:
                self.pendientes.append((marca, perf))
        return {"envios_por_performative": dict(sorted(self.conteo.items())),
                "envios_total": sum(self.conteo.values())}


DESCRIPCION_RESPUESTAS = (
    "Respuestas (propuestas o rechazos) de los camiones a las convocatorias de las negociaciones vistas. "
    "tiempo_mediana_ms, tiempo_p90_ms y tiempo_maximo_ms: milisegundos entre el envio de la convocatoria y la "
    "recepcion de cada respuesta por la pala. pct_despues_del_cierre: porcentaje de las respuestas que la pala "
    "recibio despues del cierre de su negociacion.")
CUARTO_HORA_MS = 900000


def leer_respuestas(ruta_mensajes, negs, hasta_marca=None):
    """Bloque "respuestas_camiones" (ver RESPUESTAS DE LOS CAMIONES), o None si no se puede leer messages.csv.

    hasta_marca: si se da, ignora las filas con timestamp posterior. Las horas de messages.csv son texto local y
    las de negs, epoch: el desfase se obtiene por negociacion (convocatoria menos inicio, al cuarto de hora).
    """
    vistas = {n.conversacion: n for n in negs}
    envio, respuestas = {}, {}
    try:
        with open(ruta_mensajes, encoding="utf-8", errors="replace", newline="") as f:
            next(f, None)
            for linea in f:
                if not linea.endswith("\n"):
                    break                                   # ultima linea a medio escribir
                c = linea.rstrip("\r\n").split(",")
                if len(c) < 9 or c[-1].strip() != "-1" or c[6].strip() not in vistas:
                    continue
                marca, conv = c[0].strip(), c[6].strip()
                if hasta_marca is not None and marca > hasta_marca:
                    continue
                if c[2] == "SEND" and c[5] == "CFP":
                    envio.setdefault(conv, _epoch_ingenuo(marca))
                elif c[2] == "RECEIVE" and c[5] in ("PROPOSE", "REFUSE") and c[1].strip() == vistas[conv].pala:
                    respuestas.setdefault((conv, c[3].strip()), _epoch_ingenuo(marca))
    except OSError:
        return None
    tiempos, tarde = [], 0
    for (conv, _), t in respuestas.items():
        if conv not in envio:
            continue
        n = vistas[conv]
        desfase = int(round((envio[conv] - n.inicio_ms) / float(CUARTO_HORA_MS))) * CUARTO_HORA_MS
        tiempos.append(t - envio[conv])
        tarde += t - desfase > n.fin_ms
    tiempos.sort()
    k = len(tiempos)
    return {"descripcion": DESCRIPCION_RESPUESTAS, "respuestas": k,
            "tiempo_mediana_ms": _num(statistics.median(tiempos)) if k else None,
            "tiempo_p90_ms": tiempos[int(math.ceil(0.9 * k)) - 1] if k else None,
            "tiempo_maximo_ms": tiempos[-1] if k else None,
            "pct_despues_del_cierre": _pct(tarde, k)}


def respuestas_en_curso(ruta_mensajes, negs):
    """leer_respuestas con la negociacion en curso (P2, P3 y cortes): hasta la marca de la ultima vista."""
    if ruta_mensajes is None or not negs or not negs[-1].marca:
        return None
    return leer_respuestas(ruta_mensajes, negs, negs[-1].marca)


# ── Configuracion y corrida ─────────────────────────────────────────────────

def leer_configuracion(ruta):
    """configuracion.json (ruta al archivo o a la carpeta de la corrida) -> dict normalizado.

    {"deadline_ms", "escenario": {"archivo", "palas", "camiones"},
     "parametros": {los nueve con nombres planos, "origen": {...}},
     "tope_negociacion_min", "git_commit"}.
    Un parametro que falte en el archivo queda en None.
    """
    if os.path.isdir(ruta):
        ruta = os.path.join(ruta, "configuracion.json")
    with open(ruta, encoding="utf-8") as f:
        cfg = json.load(f)
    params = {}
    for nombre, claves in PARAMETROS_NEGOCIACION:
        v = cfg
        for k in claves:
            v = v.get(k) if isinstance(v, dict) else None
        params[nombre] = v
    origen = cfg.get("origen_parametros") or {}
    params["origen"] = {n: origen.get(n) for n, _ in PARAMETROS_NEGOCIACION}
    return {
        "deadline_ms": cfg.get("deadline_ms"),
        "escenario": {"archivo": cfg.get("escenario"), "palas": cfg.get("palas"),
                      "camiones": cfg.get("camiones")},
        "parametros": params,
        "tope_negociacion_min": cfg.get("tope_negociacion_min"),
        "git_commit": cfg.get("git_commit"),
    }


def captura_ms_desde_resumen(resumen_plan, negs_crudas):
    """Hora de captura del plan en epoch ms, SIN depender de la zona horaria.

    resumen_plan.json trae la captura como texto local (sin zona). El desfase de
    la zona se obtiene comparando inicio_primera_negociacion (texto) con el
    menor inicio_ms del crudo (t_sim_ms = -1); la primera negociacion termina
    antes de la captura en cualquier corrida con plan. None si falta un dato.
    """
    captura = resumen_plan.get("captura_plan")
    primera = resumen_plan.get("inicio_primera_negociacion")
    iniciales = [n.inicio_ms for n in negs_crudas if n.t_sim_ms in (None, -1)]
    if not captura or not primera or not iniciales:
        return None
    desfase = _epoch_ingenuo(primera) - min(iniciales)
    return _epoch_ingenuo(captura) - desfase


def _archivo_registro(dir_corrida, sufijo):
    l = sorted(glob.glob(os.path.join(dir_corrida, "registros_negociacion", "*" + sufijo)))
    return l[0] if l else None


def leer_corrida(dir_corrida, formato=FORMATO_CRUDO):
    """Negociaciones de la fase inicial de una corrida terminada (corridas/<etiqueta>/).

    formato: FORMATO_CRUDO (defecto: registros_negociacion/<prefijo>negotiations.csv
             con el filtro de fase inicial) o FORMATO_INICIAL (negociacion_inicial.csv,
             solo para validar).
    Devuelve {"negociaciones", "configuracion" (leer_configuracion), "resumen_plan", "captura_ms"}.
    """
    cfg = leer_configuracion(dir_corrida)
    with open(os.path.join(dir_corrida, "resumen_plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    captura = None
    if formato == FORMATO_CRUDO:
        ruta = _archivo_registro(dir_corrida, "negotiations.csv")
        if ruta is None:
            raise FileNotFoundError("no hay registros_negociacion/*negotiations.csv en " + dir_corrida)
        crudas = leer_negociaciones(ruta, solo_fase_inicial=False)
        captura = captura_ms_desde_resumen(plan, crudas)
        negs = [n for n in crudas if es_fase_inicial(n, captura)]
    else:
        negs = leer_negociaciones(os.path.join(dir_corrida, "negociacion_inicial.csv"))
    return {"negociaciones": negs, "configuracion": cfg, "resumen_plan": plan, "captura_ms": captura}


CAMPOS_PLAN = ("toneladas_descargadas_en_turno", "ciclos_planificados_en_turno", "solapes_total", "corrida_valida")


def bloque_plan(resumen_plan):
    """Bloque "plan" del resumen: copia estos campos de resumen_plan.json, sin calcular nada.

    Un campo que no este en el archivo (corridas antiguas) queda en None.
    """
    return {k: resumen_plan.get(k) for k in CAMPOS_PLAN}


def resumir_corrida(dir_corrida, fraccion=None, formato=FORMATO_CRUDO, mensajes=False, **opciones):
    """Resumen de una corrida terminada (corridas/<etiqueta>/), como lo usara P1.

    formato: ver leer_corrida.
    fraccion: si se da (0 < f < 1), resume solo las primeras round(f * n) negociaciones
              en el orden del archivo, como si la corrida siguiera en curso
              (motivo_fin_negociacion = "en_curso"); entonces el bloque "plan" vale null.
    mensajes: True para agregar la carga de comunicacion (messages.csv).
    opciones: tramos, tolerancia_ms, ultimas_k (ver resumir).
    """
    datos = leer_corrida(dir_corrida, formato)
    cfg, plan, negs = datos["configuracion"], datos["resumen_plan"], datos["negociaciones"]
    motivo = plan.get("motivo_fin_negociacion")
    bloque = bloque_plan(plan)
    if fraccion is not None and 0 < fraccion < 1:
        negs = negs[:int(round(fraccion * len(negs)))]
        motivo = "en_curso"
        bloque = None                  # la negociacion "sigue": el plan todavia no existe
    ruta_r = _archivo_registro(dir_corrida, "messages.csv")
    if motivo == "en_curso":
        respuestas = respuestas_en_curso(ruta_r, negs)
    else:
        respuestas = leer_respuestas(ruta_r, negs, plan.get("captura_plan")) if ruta_r else None
    conteo = None
    if mensajes:
        ruta_m = _archivo_registro(dir_corrida, "messages.csv")
        if ruta_m is None:
            raise FileNotFoundError("no hay registros_negociacion/*messages.csv en " + dir_corrida)
        if motivo == "en_curso":
            marcas = [n.marca for n in negs if n.marca]
            hasta = marcas[-1] if marcas else ""
        else:
            hasta = plan.get("captura_plan")
        conteo = LectorMensajes(ruta_m).contar(hasta)
    return resumir(negs, cfg["deadline_ms"], escenario=cfg["escenario"], parametros=cfg["parametros"],
                   motivo_fin=motivo, fuente=formato, mensajes=conteo, plan=bloque,
                   respuestas=respuestas, **opciones)


# ── Resumen ─────────────────────────────────────────────────────────────────

def _pct(parte, total):
    return None if total == 0 else round(100.0 * parte / total, 1)


def _num(x):
    """Entero si no tiene parte decimal (3728.0 -> 3728), para un JSON mas corto."""
    return int(x) if isinstance(x, float) and x.is_integer() else x


def deadline_al_iniciar(neg, deadline_ms, cambios=None):
    """DEADLINE_MS con que empezo la negociacion: deadline_ms si no hubo cambios en vivo; si los hubo, el que regia
    en neg.inicio_ms (la pala lo lee al iniciar; una abierta durante un cambio termina con el viejo)."""
    if not cambios:
        return deadline_ms
    d = cambios[0]["de"]
    for c in cambios:
        if neg.inicio_ms >= c["epoch_ms"]:
            d = c["a"]
    return d


def _indicadores(negs, deadline_ms, tolerancia_ms, cambios=None):
    n = len(negs)
    motivos = collections.Counter(x.motivo for x in negs)
    llega = sum(1 for x in negs if x.duracion_ms >= deadline_al_iniciar(x, deadline_ms, cambios) - tolerancia_ms)
    dur = [x.duracion_ms for x in negs]
    return {
        "n": n, "motivos": motivos, "llega": llega,
        "pct_con_ganador": _pct(motivos[MOTIVO_GANADOR], n),
        "pct_todos_responden_sin_propuesta_valida": _pct(motivos[MOTIVO_SIN_PROPUESTAS], n),
        "pct_llega_deadline": _pct(llega, n),
        "pct_cierre_deadline": _pct(motivos[MOTIVO_CIERRE_DEADLINE], n),
        "pct_disconfirm": _pct(motivos[MOTIVO_DISCONFIRM], n),
        "pct_refuse_tras_request": _pct(motivos[MOTIVO_REFUSE_TRAS_REQUEST], n),
        "pct_sin_compatibles": _pct(motivos[MOTIVO_SIN_COMPATIBLES], n),
        "duracion_mediana_ms": _num(statistics.median(dur)) if dur else None,
        "duracion_maxima_ms": max(dur) if dur else None,
        "propuestas_promedio": round(sum(x.propuestas for x in negs) / n, 2) if n else None,
    }


CLAVES_TOTALES = ("pct_con_ganador", "pct_todos_responden_sin_propuesta_valida", "pct_llega_deadline", "pct_cierre_deadline",
                  "pct_disconfirm", "pct_refuse_tras_request", "pct_sin_compatibles",
                  "duracion_mediana_ms", "duracion_maxima_ms", "propuestas_promedio")
CLAVES_TRAMOS = ("pct_con_ganador", "pct_todos_responden_sin_propuesta_valida", "pct_llega_deadline", "pct_cierre_deadline",
                 "pct_disconfirm", "duracion_mediana_ms")


def resumir(negs, deadline_ms, escenario=None, parametros=None, motivo_fin="en_curso",
            fuente=FORMATO_CRUDO, tramos=TRAMOS, tolerancia_ms=TOLERANCIA_MS, ultimas_k=0, mensajes=None,
            plan=None, cambios=None, respuestas=None):
    """Resumen de las negociaciones vistas (en el orden del archivo) -> dict serializable a JSON.

    negs        lista de Negociacion (ya filtradas a la fase inicial)
    deadline_ms DEADLINE_MS vigente
    escenario   {"archivo", "palas", "camiones"} (de configuracion.json o por parametro)
    parametros  los nueve parametros de negociacion (leer_configuracion()["parametros"]);
                None en vivo, donde configuracion.json todavia no existe
    motivo_fin  motivo_fin_negociacion de resumen_plan.json, o "en_curso" en vivo
    plan        bloque_plan(resumen_plan) con el registro completo (P1); None en vivo (P2/P3)
    tramos      T tramos por orden del archivo: tramo i = filas [floor(i*n/T), floor((i+1)*n/T))
    ultimas_k   las ultimas K negociaciones (normalizadas); 0 = ninguna. Usar el mismo K en P1, P2 y P3
    mensajes    resultado de LectorMensajes.contar(), o None (apagado)
    cambios     cambios de DEADLINE_MS ya aplicados en vivo (P2, Fase 2), en orden:
                [{"de", "a", "epoch_ms", "negociaciones_cerradas"}]. None o [] = un solo deadline: el resumen es
                el mismo de siempre (pruebas/test_regresion_resumen.py). Con cambios: pct_llega_deadline compara
                cada negociacion con el deadline con que empezo, parametros_negociacion.deadline_ms es el vigente
                y se agrega al final "historial_deadline" [{"de_ms", "a_ms", "negociaciones_cerradas"}]
    respuestas  resultado de leer_respuestas() o respuestas_en_curso(), o None (sin messages.csv)
    """
    if tramos < 1:
        raise ValueError("tramos debe ser >= 1")
    n = len(negs)
    tot = _indicadores(negs, deadline_ms, tolerancia_ms, cambios)
    totales = {k: tot[k] for k in CLAVES_TOTALES}
    totales["por_motivo"] = dict(sorted(tot["motivos"].items()))

    lista_tramos = []
    for i in range(tramos):
        parte = negs[(i * n) // tramos:((i + 1) * n) // tramos]
        ind = _indicadores(parte, deadline_ms, tolerancia_ms, cambios)
        t = {"tramo": i + 1, "negociaciones": len(parte)}
        t.update((k, ind[k]) for k in CLAVES_TRAMOS)
        lista_tramos.append(t)

    por_pala = {}
    grupos = collections.OrderedDict()
    for x in negs:
        grupos.setdefault(x.pala, []).append(x)
    for pala in sorted(grupos):
        ind = _indicadores(grupos[pala], deadline_ms, tolerancia_ms, cambios)
        por_pala[pala] = {"negociaciones": ind["n"], "pct_con_ganador": ind["pct_con_ganador"],
                          "pct_llega_deadline": ind["pct_llega_deadline"]}

    minutos = None
    if negs:
        minutos = round((max(x.fin_ms for x in negs) - min(x.inicio_ms for x in negs)) / 60000.0, 1)

    ultimas = []
    if ultimas_k and ultimas_k > 0:
        for x in negs[-ultimas_k:]:
            ultimas.append({"pala": x.pala, "inicio_ms": x.inicio_ms, "fin_ms": x.fin_ms,
                            "duracion_ms": x.duracion_ms, "motivo": x.motivo, "ganador": x.ganador,
                            "propuestas": x.propuestas, "rechazos": x.rechazos})

    if cambios and parametros:              # la linea del log trae el deadline con que arranco la corrida
        parametros = dict(parametros, deadline_ms=deadline_ms)

    resumen = {
        "version_resumen": VERSION_RESUMEN,
        "fuente": fuente,
        "deadline_ms": deadline_ms,
        "escenario": escenario,
        "parametros_negociacion": parametros,
        "motivo_fin_negociacion": motivo_fin,
        "plan": plan,
        "cobertura": {"negociaciones_vistas": n, "minutos_transcurridos": minutos},
        "totales": totales,
        "respuestas_camiones": respuestas,
        "tramos": lista_tramos,
        "por_pala": por_pala,
        "mensajes": mensajes,
        "ultimas_filas": ultimas,
    }
    if cambios:
        resumen["historial_deadline"] = [{"de_ms": c["de"], "a_ms": c["a"],
                                          "negociaciones_cerradas": c["negociaciones_cerradas"]} for c in cambios]
    return resumen


def fin_ultima_ms(negs):
    """Hora de fin de la ULTIMA FILA vista (no el maximo: ver ORDEN en el docstring del modulo)."""
    return negs[-1].fin_ms if negs else None


def serializar(resumen, compacto=True):
    """Texto JSON del resumen (compacto por defecto: es lo que se mide y se envia)."""
    if compacto:
        return json.dumps(resumen, ensure_ascii=False, separators=(",", ":"))
    return json.dumps(resumen, ensure_ascii=False, indent=2)


def tamano_resumen(resumen, compacto=True):
    """{"caracteres", "tokens_estimados"}: tokens ~ ceil(caracteres / 3.5).

    Es solo una estimacion; la cifra real la da Ollama (prompt_eval_count).
    """
    caracteres = len(serializar(resumen, compacto))
    return {"caracteres": caracteres, "tokens_estimados": int(math.ceil(caracteres / 3.5))}


# ── Linea de comandos ───────────────────────────────────────────────────────

def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Imprime el resumen de los registros de negociacion.")
    p.add_argument("ruta", help="carpeta de una corrida (corridas/<etiqueta>) o un CSV de negociaciones")
    p.add_argument("--deadline", type=int, help="DEADLINE_MS (obligatorio para un CSV sin configuracion.json)")
    p.add_argument("--configuracion", help="configuracion.json para un CSV suelto (opcional)")
    p.add_argument("--fraccion", type=float, help="resumir solo la primera fraccion de filas (ej. 0.25)")
    p.add_argument("--inicial", action="store_true",
                   help="en una carpeta, leer negociacion_inicial.csv en vez del crudo (solo para validar)")
    p.add_argument("--tramos", type=int, default=TRAMOS)
    p.add_argument("--tolerancia", type=int, default=TOLERANCIA_MS, help="tolerancia en ms para 'llega al deadline'")
    p.add_argument("--ultimas", type=int, default=0, help="incluir las ultimas K negociaciones")
    p.add_argument("--mensajes", nargs="?", const="auto",
                   help="agregar la carga de comunicacion; en un CSV suelto, dar la ruta de messages.csv")
    p.add_argument("--compacto", action="store_true", help="JSON en una linea")
    p.add_argument("--tamano", action="store_true", help="imprimir caracteres y tokens estimados (en stderr)")
    a = p.parse_args(argv)
    opciones = {"tramos": a.tramos, "tolerancia_ms": a.tolerancia, "ultimas_k": a.ultimas}
    if os.path.isdir(a.ruta):
        r = resumir_corrida(a.ruta, fraccion=a.fraccion,
                            formato=FORMATO_INICIAL if a.inicial else FORMATO_CRUDO,
                            mensajes=bool(a.mensajes), **opciones)
    else:
        cfg = leer_configuracion(a.configuracion) if a.configuracion else None
        deadline = a.deadline if a.deadline is not None else (cfg or {}).get("deadline_ms")
        if deadline is None:
            p.error("falta --deadline (o --configuracion)")
        negs = leer_negociaciones(a.ruta)
        motivo = "en_curso"
        if a.fraccion is not None and 0 < a.fraccion < 1:
            negs = negs[:int(round(a.fraccion * len(negs)))]
        conteo = None
        if a.mensajes:
            if a.mensajes == "auto":
                p.error("con un CSV suelto, --mensajes necesita la ruta de messages.csv")
            marcas = [n.marca for n in negs if n.marca]
            conteo = LectorMensajes(a.mensajes).contar(marcas[-1] if marcas else None)
        with open(a.ruta, encoding="utf-8") as f:
            fuente = detectar_formato(f.readline())
        r = resumir(negs, deadline, escenario=(cfg or {}).get("escenario"),
                    parametros=(cfg or {}).get("parametros"), motivo_fin=motivo,
                    fuente=fuente, mensajes=conteo, **opciones)
    print(serializar(r, a.compacto))
    if a.tamano:
        print("tamano: %(caracteres)d caracteres, ~%(tokens_estimados)d tokens (estimado)" % tamano_resumen(r),
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
