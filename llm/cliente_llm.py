#!/usr/bin/env python3
"""Cliente LLM que recomienda DEADLINE_MS, con validacion, registro y costo computacional (piezas 3 y 4).

Interfaz comun:  cliente.recomendar(resumen, deadline_actual, contexto=None) -> resultado (dict)
  ClienteOllama  llamada HTTP a POST /api/chat de Ollama (urllib, sin dependencias).
  ClienteGemini  Gemini en Vertex AI (SDK google-genai, vertexai=True, ADC; linea llm-gemini,
                 llm/BITACORA_GEMINI.md). Mismo prompt, misma validacion y mismos intentos. Si la
                 API falla (red, HTTP, tiempo, cuota) lanza ErrorAPILLM y la ejecucion se DETIENE:
                 no se usa el respaldo. Es la unica pieza que no es biblioteca estandar (import
                 diferido: sin el SDK, Ollama y el LLM falso siguen funcionando).
  LLMFalso       devuelve un valor fijo o calculado con una funcion(resumen, deadline_actual);
                 puede simular latencia y errores. Usa la MISMA validacion, el mismo
                 registro y la misma medicion que el cliente real: sirve para las
                 pruebas y para la linea base "regla simple" en corridas reales.

API de Ollama (verificada en docs.ollama.com el 2026-12-01; ver llm/BITACORA.md, E2):
  POST /api/chat   {"model", "messages", "stream": false, "format": <esquema JSON>,
                    "options": {"temperature", "seed", "num_ctx"}, "keep_alive"}
                   -> message.content, total_duration, load_duration, prompt_eval_duration,
                      eval_duration (NANOSEGUNDOS), prompt_eval_count, eval_count,
                      prompt_eval_cached_count (si lo informa)
  GET /api/version -> version
  GET /api/tags    -> models[].digest (/api/show no devuelve el digest)
  GET /api/ps      -> models[].size_vram

VALIDACION (en cada intento)
  - JSON bien formado con "deadline_ms" entero (true/false y 6500.0 no son enteros);
  - deadline_ms en [1, techo]. Desde X8a (2026-12-16) el minimo es 1; antes era 2001, porque con 2000 ms
    o menos cambia como elige el camion, que responde cuando faltan 2000 ms (TruckAgent.java:231, H24).
    El techo (defecto 15000 ms) es un seguro configurable.
  - avisos en llm_avisos, sin rechazar: valor sobre 8000 ms (la reserva provisoria de
    descarga dura 8 s fijos, ReservasDescarga.java:29); y techo >= 17000 ms con el tope
    de la negociacion inicial activo (las corridas pueden quedar NO VALIDAS, H6).
  - hasta 3 intentos en total; cada reintento agrega al prompt el motivo del rechazo
    (plantillas/reintento_deadline.txt), porque con temperatura 0 el mismo prompt
    daria la misma respuesta. Se registra el prompt de cada intento.
  - si los 3 fallan: respaldo = se mantiene el deadline actual y se registra el motivo. Si el actual es menor
    que 2001 (UMBRAL_RESPALDO_MS), se aplica 5000 (RESPALDO_MS). En los dos casos llm_origen_deadline =
    "respaldo, no LLM" y llm_recomendacion = null: no cuenta como acierto del LLM.
  llm_recomendacion = valor propuesto por el modelo si fue valido (si no, null);
  llm_deadline_aplicado_ms = el valor que se aplica (el recomendado o el del respaldo).

CUANDO VOLVER A MIRAR (Fase 2, P2 y P3; bitacora Gemini, F2). Solo con recomendar(..., mirada=...); sin ese
argumento (P1 y la fase 1) el esquema, la validacion y el resultado son los de siempre.
  mirada = PRIMERA    antes de lanzar la corrida: la respuesta trae solo "volver_a_mirar_en", un entero >= 10
                      (null no vale). No se recomienda un deadline: llm_recomendacion = null.
  mirada = SIGUIENTE  deadline_ms (como siempre) y "volver_a_mirar_en": entero >= 10, o null = no mirar mas. La
                      clave es obligatoria. Si cualquiera de los dos valores no sirve, se rechaza la respuesta
                      completa (mismos intentos y mismo texto de reintento).
  Respaldo: se mantiene el deadline y se mira de nuevo en respaldo_mirada negociaciones (lo da el pipeline).
  llm_volver_a_mirar_en = lo que dijo el modelo; llm_volver_a_mirar_aplicado = lo que se usa (o el respaldo).

LATENCIA: desde que se arma el prompt hasta que la respuesta queda validada
  (llm_latencia_ms). La consulta de version/digest, la linea base de la GPU (1 s) y
  la consulta de /api/ps quedan FUERA de esa medida. Las marcas de tiempo (epoch ms)
  quedan en "marcas_tiempo" para combinarlas despues con el tiempo de cada pipeline.

REINTENTOS ANTE ERRORES PASAJEROS DE LA API (solo ErrorAPILLM, es decir Gemini; Ollama no cambia)
  Distintos de los 3 intentos por respuesta invalida: ante un error pasajero (HTTP 429, 408 o 5xx,
  tiempo agotado o error de conexion) se repite LA MISMA llamada hasta 3 veces, esperando 5, 30 y
  120 s (ESPERAS_REINTENTO_API_S). Si el cuarto envio tambien falla, se lanza ErrorAPILLM y la
  ejecucion se detiene. Un error no pasajero (401/403, modelo inexistente 404, 400, SDK ausente u
  otro) se lanza de inmediato. Cada reintento queda en intento["reintentos_api"] y en el resultado
  (llm_reintentos_api, llm_reintentos_api_espera_s, llm_reintentos_api_detalle); llm_latencia_ms
  INCLUYE los envios fallidos y las esperas.

Uso desde la linea de comandos (en Windows: python en vez de python3):
  python3 -m llm.cliente_llm probar --corrida corridas/<etiqueta> --modelo <modelo> [--fraccion 0.25]
  python3 -m llm.cliente_llm probar --corrida corridas/<etiqueta> --falso 6000
  python3 -m llm.cliente_llm agregar --salida costo.csv registro1.json registro2.json ...
"""
import argparse
import csv
import json
import math
import os
import re
import socket
import statistics
import string
import sys
import tempfile
import time
import urllib.error
import urllib.request

from llm import medicion_costo as mc
from llm import resumen_logs as rl

MINIMO_MS = 1                    # X8a (antes 2001)
TECHO_MS = 15000
UMBRAL_RESPALDO_MS = 2001        # respaldo con el deadline vigente bajo este valor: se aplica RESPALDO_MS
RESPALDO_MS = 5000               # el defecto del codigo Java
ORIGEN_LLM = "LLM"               # llm_origen_deadline
ORIGEN_RESPALDO = "respaldo, no LLM"
AVISO_RESERVA_MS = 8000
TECHO_AVISO_TOPE_MS = 17000
TOPE_DEFECTO_MIN = 90.0          # el defecto del codigo Java (ParametrosSimulador.java:212)
INTENTOS = 3
NUM_CTX = 4096                   # options.num_ctx por defecto (ver ClienteOllama)
VERSION_REGISTRO = 1
MINIMO_MIRADA = 10               # volver_a_mirar_en minimo (negociaciones cerradas)
PRIMERA, SIGUIENTE = "primera", "siguiente"          # recomendar(mirada=...)

DIR_PLANTILLAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plantillas")
PLANTILLA = os.path.join(DIR_PLANTILLAS, "prompt_deadline.txt")                     # v4: la de la fase 1 (historica)
PLANTILLA_FINAL = os.path.join(DIR_PLANTILLAS, "prompt_final_sin_pista.txt")
PLANTILLA_P1 = PLANTILLA_FINAL     # la de P1 y exploratorias/evaluar_offline.py (vigente desde 2026-12-16)
PLANTILLA_FASE2 = os.path.join(DIR_PLANTILLAS, "prompt_deadline_fase2.txt")         # P2 y P3: la de P1 + cuando volver a mirar
PLANTILLA_FASE2_CSV = os.path.join(DIR_PLANTILLAS, "prompt_deadline_fase2_csv.txt")  # igual, con el CSV parcial
PLANTILLA_PRIMERA = os.path.join(DIR_PLANTILLAS, "prompt_primera_mirada.txt")       # antes de lanzar, sin resumen
PLANTILLA_REINTENTO = os.path.join(DIR_PLANTILLAS, "reintento_deadline.txt")

ESQUEMA_RESPUESTA = {
    "type": "object",
    "properties": {"deadline_ms": {"type": "integer"}, "justificacion": {"type": "string"}},
    "required": ["deadline_ms", "justificacion"],
}
ESQUEMA_SIGUIENTE = {
    "type": "object",
    "properties": {"deadline_ms": {"type": "integer"}, "volver_a_mirar_en": {"type": ["integer", "null"]},
                   "justificacion": {"type": "string"}},
    "required": ["deadline_ms", "volver_a_mirar_en", "justificacion"],
}
ESQUEMA_PRIMERA = {
    "type": "object",
    "properties": {"volver_a_mirar_en": {"type": "integer"}, "justificacion": {"type": "string"}},
    "required": ["volver_a_mirar_en", "justificacion"],
}
ESQUEMAS = {None: ESQUEMA_RESPUESTA, PRIMERA: ESQUEMA_PRIMERA, SIGUIENTE: ESQUEMA_SIGUIENTE}

# Parametro que recomienda el LLM (rama llm-umbral, 2026-12-19). Por defecto DEADLINE_MS: todo queda igual que antes.
# Con UMBRAL_CONFIRMACION_MS (-Dtds.umbralConfirmacionMs, TruckAgent.java:477) solo hay P1 (sin miradas): el
# umbral se lee una vez al arrancar (ParametrosConfiguracion.java:13) y no se puede cambiar en vivo sin tocar Java.
CLAVE_DEADLINE = "deadline_ms"
CLAVE_UMBRAL = "umbral_confirmacion_ms"
CLAVES_PARAMETRO = (CLAVE_DEADLINE, CLAVE_UMBRAL)


def esquema_de(clave, mirada=None):
    """Esquema JSON de la respuesta. Con DEADLINE_MS, el de siempre (ESQUEMAS)."""
    if clave == CLAVE_DEADLINE:
        return ESQUEMAS[mirada]
    if mirada is not None:
        raise ValueError("con %s no hay miradas (solo P1)" % clave)
    return {"type": "object", "properties": {clave: {"type": "integer"}, "justificacion": {"type": "string"}},
            "required": [clave, "justificacion"]}

# Codigos de error de un intento.
JSON_INVALIDO = "json_invalido"
FORMATO_INVALIDO = "formato_invalido"
NO_ENTERO = "no_entero"
BAJO_MINIMO = "bajo_minimo"
SOBRE_TECHO = "sobre_techo"
MIRADA_INVALIDA = "mirada_invalida"            # volver_a_mirar_en falta, no es entero o es null cuando no se puede
MIRADA_BAJO_MINIMO = "mirada_bajo_minimo"
TIEMPO_AGOTADO = "tiempo_agotado"
ERROR_CONEXION = "error_conexion"
RESPUESTA_SERVIDOR_INVALIDA = "respuesta_servidor_invalida"
ERROR_SDK = "error_sdk"

# Reintentos ante errores pasajeros de la API remota (Gemini): espera antes de cada reintento (s).
ESPERAS_REINTENTO_API_S = (5, 30, 120)
HTTP_PASAJEROS = {408, 429}            # ademas, todo 5xx


def es_pasajero(codigo):
    """True si el codigo de un ErrorAPILLM es un error pasajero que vale la pena reintentar:
    http_429, http_408, http_5xx, tiempo agotado o error de conexion. El resto (http_400/401/403/404,
    sdk_no_instalado, error_sdk, ...) detiene de inmediato."""
    if codigo in (TIEMPO_AGOTADO, ERROR_CONEXION):
        return True
    m = re.fullmatch(r"http_(\d{3})", str(codigo))
    return bool(m) and (int(m.group(1)) in HTTP_PASAJEROS or 500 <= int(m.group(1)) <= 599)


class ErrorLLM(Exception):
    """Fallo de un intento antes de tener una respuesta del modelo (red, HTTP, tiempo)."""

    def __init__(self, codigo, detalle=""):
        super().__init__("%s: %s" % (codigo, detalle) if detalle else codigo)
        self.codigo, self.detalle = codigo, detalle


class ErrorAPILLM(RuntimeError):
    """Falla de la API de un LLM remoto (Gemini). NO es un intento fallido: recomendar() no reintenta ni usa el
    respaldo, deja de medir y vuelve a lanzar la excepcion; los pipelines la tratan como error y se detienen
    (main devuelve 2). intentos = los intentos ya hechos en esa llamada (para el registro)."""

    def __init__(self, codigo, detalle=""):
        super().__init__("API del LLM: %s: %s" % (codigo, detalle) if detalle else "API del LLM: %s" % codigo)
        self.codigo, self.detalle = codigo, detalle
        self.intentos = []
        self.reintentos = []           # reintentos ante errores pasajeros hechos antes de rendirse
        self.pasajero = es_pasajero(codigo)


def leer_version_plantilla(ruta):
    """Version de la plantilla segun sus comentarios: "# VERSION: nombre" -> "nombre", o el primer vN
    ("# BORRADOR v2 (...)" -> "v2").

    None si la plantilla no declara version. Se guarda en el registro (llm_plantilla_version)
    para saber con que prompt se hizo cada llamada.
    """
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            if not linea.startswith("#"):
                break
            m = re.match(r"#\s*VERSION:\s*(\S+)", linea)
            if m:
                return m.group(1)
            m = re.search(r"\bv(\d+)\b", linea)
            if m:
                return "v" + m.group(1)
    return None


def leer_plantilla(ruta):
    """Texto de la plantilla sin las lineas de comentario ('#' al inicio)."""
    with open(ruta, encoding="utf-8") as f:
        lineas = [l for l in f.read().splitlines() if not l.startswith("#")]
    return "\n".join(lineas).strip("\n") + "\n"


def validar(texto, techo_ms=TECHO_MS, minimo_ms=MINIMO_MS, clave=CLAVE_DEADLINE):
    """Respuesta cruda del modelo -> (valor de `clave` o None, justificacion, codigo_error o None, motivo).
    clave: deadline_ms (defecto) o umbral_confirmacion_ms (rama llm-umbral)."""
    try:
        datos = json.loads(texto)
    except (ValueError, TypeError) as e:
        return None, None, JSON_INVALIDO, "la respuesta no es JSON valido (%s)" % e
    if not isinstance(datos, dict) or clave not in datos:
        return None, None, FORMATO_INVALIDO, 'la respuesta no es un objeto JSON con la clave "%s"' % clave
    v = datos[clave]
    just = datos.get("justificacion")
    just = just if isinstance(just, str) else (None if just is None else json.dumps(just, ensure_ascii=False))
    if isinstance(v, bool) or not isinstance(v, int):
        return None, just, NO_ENTERO, "%s debe ser un numero entero de milisegundos (se recibio %r)" % (clave, v)
    if v < minimo_ms:
        return v, just, BAJO_MINIMO, "%s = %d esta bajo el minimo permitido (%d ms)" % (clave, v, minimo_ms)
    if v > techo_ms:
        return v, just, SOBRE_TECHO, "%s = %d esta sobre el maximo permitido (%d ms)" % (clave, v, techo_ms)
    return v, just, None, None


def deadline_de_respaldo(deadline_actual, techo_ms=TECHO_MS):
    """Deadline que se aplica si el LLM falla todos los intentos: el vigente o, si es menor que
    UMBRAL_RESPALDO_MS, RESPALDO_MS (sin pasar el techo configurado)."""
    return min(RESPALDO_MS, techo_ms) if deadline_actual < UMBRAL_RESPALDO_MS else deadline_actual


VARIABLES_PLANTILLA = ("deadline_actual", "minimo", "techo", "tolerancia_ms", "minimo_mirada", "resumen_json")


def problemas_plantilla(ruta, obligatorias=(), opcionales=()):
    """Errores de una plantilla de la Fase 2: variables desconocidas u obligatorias que faltan, o que no pida
    volver_a_mirar_en. Se revisa antes de lanzar, para no fallar a mitad de una corrida."""
    texto = leer_plantilla(ruta)
    t = string.Template(texto)
    if not t.is_valid():
        return ["%s tiene un '$' suelto (para un signo literal se escribe $$)" % ruta]
    ids = set(t.get_identifiers())
    errores = ["a %s le falta la variable $%s" % (ruta, v) for v in obligatorias if v not in ids]
    for v in sorted(ids - set(VARIABLES_PLANTILLA) - set(obligatorias) - set(opcionales)):
        errores.append("%s usa la variable $%s, que no existe en este modo" % (ruta, v))
    if "volver_a_mirar_en" not in texto:
        errores.append("%s no pide volver_a_mirar_en (todas las respuestas serian invalidas)" % ruta)
    return errores


def validar_mirada(texto, mirada, techo_ms=TECHO_MS):
    """Respuesta cruda con volver_a_mirar_en -> (deadline_ms, volver, justificacion, codigo_error o None, motivo).

    mirada = SIGUIENTE: primero lo de validar() y despues volver_a_mirar_en (entero >= MINIMO_MIRADA o null).
    mirada = PRIMERA: solo volver_a_mirar_en, sin null; deadline_ms sale None."""
    valor = just = None
    if mirada == SIGUIENTE:
        valor, just, error, motivo = validar(texto, techo_ms)
        if error is not None:
            return valor, None, just, error, motivo
        datos = json.loads(texto)
    else:
        try:
            datos = json.loads(texto)
        except (ValueError, TypeError) as e:
            return None, None, None, JSON_INVALIDO, "la respuesta no es JSON valido (%s)" % e
        if isinstance(datos, dict):
            just = datos.get("justificacion")
            just = just if isinstance(just, str) else (None if just is None else json.dumps(just, ensure_ascii=False))
    if not isinstance(datos, dict) or "volver_a_mirar_en" not in datos:
        return valor, None, just, MIRADA_INVALIDA, 'la respuesta no es un objeto JSON con la clave "volver_a_mirar_en"'
    v = datos["volver_a_mirar_en"]
    if v is None and mirada == SIGUIENTE:
        return valor, None, just, None, None
    if isinstance(v, bool) or not isinstance(v, int):
        return valor, None, just, MIRADA_INVALIDA, (
            "volver_a_mirar_en debe ser un numero entero de negociaciones%s (se recibio %s)"
            % (" o null" if mirada == SIGUIENTE else "", json.dumps(v, ensure_ascii=False)))
    if v < MINIMO_MIRADA:
        return valor, v, just, MIRADA_BAJO_MINIMO, (
            "volver_a_mirar_en = %d esta bajo el minimo permitido (%d negociaciones)" % (v, MINIMO_MIRADA))
    return valor, v, just, None, None


def _ms(ns):
    return None if ns is None else round(ns / 1e6, 3)


def metricas_ollama(respuesta):
    """Tiempos (ns -> ms) y tokens que informa Ollama en la respuesta de /api/chat."""
    if not isinstance(respuesta, dict):
        return None
    eval_ns, eval_n = respuesta.get("eval_duration"), respuesta.get("eval_count")
    tps = None
    if eval_ns and eval_n is not None:
        tps = round(eval_n / (eval_ns / 1e9), 2)
    return {"total_ms": _ms(respuesta.get("total_duration")), "carga_ms": _ms(respuesta.get("load_duration")),
            "eval_prompt_ms": _ms(respuesta.get("prompt_eval_duration")),
            "generacion_ms": _ms(eval_ns), "tokens_prompt": respuesta.get("prompt_eval_count"),
            "tokens_generados": eval_n, "tokens_cache": respuesta.get("prompt_eval_cached_count"),
            "tokens_por_s": tps, "done_reason": respuesta.get("done_reason")}


def _ahora_ms():
    return int(time.time() * 1000)


class Registro:
    """Archivo JSON con todas las llamadas: {"version": 1, "llamadas": [...]}.

    Se reescribe completo despues de cada llamada (archivo temporal + os.replace), asi
    nunca queda a medias si la corrida se corta.
    """

    def __init__(self, ruta):
        self.ruta = ruta

    def leer(self):
        if not os.path.exists(self.ruta):
            return {"version": VERSION_REGISTRO, "llamadas": []}
        with open(self.ruta, encoding="utf-8") as f:
            return json.load(f)

    def agregar(self, llamada):
        datos = self.leer()
        datos["llamadas"].append(llamada)
        carpeta = os.path.dirname(os.path.abspath(self.ruta))
        os.makedirs(carpeta, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".llm_registro_", suffix=".tmp", dir=carpeta)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.ruta)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise


class ClienteLLM:
    """Base: arma el prompt, intenta, valida, aplica el respaldo, mide el costo y registra.

    Parametros comunes (todos configurables):
      techo_ms              maximo aceptado (defecto 15000; el minimo, 1, es fijo)
      tope_negociacion_min  tope de la negociacion inicial de la corrida (None = sin tope);
                            solo se usa para el aviso de H6. Defecto 90, el del codigo Java:
                            los pipelines deben pasar el valor de configuracion.json
      intentos              defecto 3 (en total)
      timeout_s             espera maxima por intento (defecto 120)
      ruta_registro         archivo JSON del registro (None = no se escribe)
      pid_java              PID del proceso Java de la corrida (CPU/RAM, opcional)
      medir_costo           muestrear GPU y procesos durante la llamada (defecto True)
      intervalo_muestreo_s  defecto 0.2
      linea_base_s          GPU en reposo antes de la llamada (defecto 1.0; 0 = no)
      comando_gpu, modulo_psutil   para pruebas (simular ausencia o un nvidia-smi falso)
      plantilla, plantilla_reintento   rutas de las plantillas
      tolerancia_ms         tolerancia de "llega al deadline" con que se hizo el resumen
                            (defecto 10, el de resumen_logs); va en el prompt ($tolerancia_ms).
                            Debe ser la misma que se uso en resumir().
      plantilla_primera     plantilla de la primera consulta (recomendar(mirada=PRIMERA)); con
                            mirada=SIGUIENTE se usa `plantilla`
    """
    tipo = None

    def __init__(self, techo_ms=TECHO_MS, tope_negociacion_min=TOPE_DEFECTO_MIN, intentos=INTENTOS,
                 timeout_s=120.0, ruta_registro=None, pid_java=None, medir_costo=True,
                 intervalo_muestreo_s=0.2, linea_base_s=1.0, comando_gpu=mc.AUTO, modulo_psutil=mc.AUTO,
                 plantilla=PLANTILLA, plantilla_reintento=PLANTILLA_REINTENTO, tolerancia_ms=rl.TOLERANCIA_MS,
                 plantilla_primera=PLANTILLA_PRIMERA, clave=CLAVE_DEADLINE, minimo_ms=MINIMO_MS):
        if clave not in CLAVES_PARAMETRO:
            raise ValueError("clave debe ser una de %s" % (CLAVES_PARAMETRO,))
        if isinstance(minimo_ms, bool) or not isinstance(minimo_ms, int) or minimo_ms < 0:
            raise ValueError("minimo_ms debe ser un entero >= 0")
        if clave == CLAVE_DEADLINE and minimo_ms != MINIMO_MS:
            raise ValueError("con deadline_ms el minimo es fijo (%d)" % MINIMO_MS)
        if not isinstance(techo_ms, int) or techo_ms < minimo_ms:
            raise ValueError("techo_ms debe ser un entero >= %d" % minimo_ms)
        self.clave, self.minimo_ms = clave, minimo_ms
        if not isinstance(intentos, int) or intentos < 1:
            raise ValueError("intentos debe ser un entero >= 1")
        if isinstance(tolerancia_ms, bool) or not isinstance(tolerancia_ms, int) or tolerancia_ms < 0:
            raise ValueError("tolerancia_ms debe ser un entero >= 0")
        self.tolerancia_ms = tolerancia_ms
        self.techo_ms, self.tope_negociacion_min, self.intentos = techo_ms, tope_negociacion_min, intentos
        self.timeout_s = timeout_s
        self.registro = Registro(ruta_registro) if ruta_registro else None
        self.pid_java, self.medir_costo = pid_java, medir_costo
        self.intervalo_muestreo_s, self.linea_base_s = intervalo_muestreo_s, linea_base_s
        self.comando_gpu, self.modulo_psutil = comando_gpu, modulo_psutil
        self.texto_plantilla = leer_plantilla(plantilla)
        self.version_plantilla = leer_version_plantilla(plantilla)
        self.texto_primera = leer_plantilla(plantilla_primera)
        self.version_primera = leer_version_plantilla(plantilla_primera)
        self.variables = {}            # las propias de la llamada en curso (recomendar(variables=...))
        self.mirada = None             # la de la llamada en curso (elige plantilla, esquema y validacion)
        self.texto_reintento = leer_plantilla(plantilla_reintento)
        self._info = None
        self._pendientes = []          # llamadas con diferir_cierre=True aun sin cerrar_medicion()
        self.esperas_api_s = tuple(ESPERAS_REINTENTO_API_S)
        self._dormir = time.sleep      # reemplazable en las pruebas

    def _con_reintentos_api(self, fn, etapa="llamada"):
        """Ejecuta fn(); ante un ErrorAPILLM pasajero espera esperas_api_s[k] y reintenta (hasta
        len(esperas_api_s) veces). Devuelve (valor, reintentos). Si se agotan los reintentos o el error no
        es pasajero, vuelve a lanzar el ErrorAPILLM con e.reintentos = los reintentos hechos."""
        reintentos = []
        while True:
            t = time.perf_counter()
            inicio = _ahora_ms()
            try:
                return fn(), reintentos
            except ErrorAPILLM as e:
                ms = round((time.perf_counter() - t) * 1000, 3)
                k = len(reintentos)
                if not e.pasajero or k >= len(self.esperas_api_s):
                    if e.pasajero and reintentos:
                        e.detalle = "%s (sin respuesta tras %d reintentos)" % (e.detalle, k)
                        e.args = ("API del LLM: %s: %s" % (e.codigo, e.detalle),)
                    e.reintentos = reintentos
                    raise
                espera = self.esperas_api_s[k]
                reintentos.append({"reintento": k + 1, "etapa": etapa, "codigo": e.codigo,
                                   "detalle": (e.detalle or "")[:300], "inicio_epoch_ms": inicio,
                                   "envio_ms": ms, "espera_s": espera})
                print("AVISO: API del LLM (%s): error pasajero %s; reintento %d de %d en %g s"
                      % (etapa, e.codigo, k + 1, len(self.esperas_api_s), espera), file=sys.stderr, flush=True)
                self._dormir(espera)

    # -- a definir en cada cliente --
    def _llamar(self, prompt, timeout_s, resumen, deadline_actual):
        """-> (texto de la respuesta, respuesta completa del servidor o None). ErrorLLM si falla."""
        raise NotImplementedError

    def _info_modelo(self):
        """-> {"llm_modelo", "llm_modelo_digest", "llm_modelo_detalles", "llm_ollama_version",
               "llm_temperatura", "llm_semilla", "llm_keep_alive", "avisos": [...]}"""
        raise NotImplementedError

    def _vram_modelo(self):
        """size_vram del modelo cargado (bytes), o None."""
        return None

    def _metricas(self, completa):
        """Metricas de un intento a partir de la respuesta completa (va en intento["ollama"], nombre historico)."""
        return metricas_ollama(completa)

    def _extra_resultado(self, intentos):
        """Campos adicionales del resultado, propios de cada cliente (se agregan antes de registrar)."""
        return {}

    # -- comun --
    def info_modelo(self):
        if self._info is None:
            self._info = self._info_modelo()
        return self._info

    def precalentar(self, timeout_s=300.0):
        """Deja el modelo cargado en memoria ANTES de la llamada, para que su carga no se mezcle con la
        latencia de recomendar(). Devuelve {"precalentado", "tiempo_ms", "carga_ms", "error", "motivo",
        "inicio_epoch_ms"}. Los clientes que no cargan nada (LLM falso) devuelven precalentado = None."""
        return {"precalentado": None, "tiempo_ms": 0.0, "carga_ms": None, "error": None,
                "motivo": "este cliente no necesita precalentar", "inicio_epoch_ms": _ahora_ms()}

    def armar_prompt(self, resumen, deadline_actual):
        texto = self.texto_primera if self.mirada == PRIMERA else self.texto_plantilla
        return string.Template(texto).substitute(
            deadline_actual=deadline_actual, minimo=self.minimo_ms, techo=self.techo_ms,
            tolerancia_ms=self.tolerancia_ms, minimo_mirada=MINIMO_MIRADA, resumen_json=rl.serializar(resumen),
            **self.variables)

    def avisos_de_configuracion(self):
        if self.techo_ms >= TECHO_AVISO_TOPE_MS and self.tope_negociacion_min is not None:
            return ["techo_ms = %d con el tope de la negociacion inicial activo (%g min): con deadlines de unos "
                    "17 s o mas la negociacion puede superar el tope y la corrida quedar NO VALIDA (H6)"
                    % (self.techo_ms, self.tope_negociacion_min)]
        return []

    def recomendar(self, resumen, deadline_actual, contexto=None, diferir_cierre=False, mirada=None,
                   respaldo_mirada=None, variables=None):
        """Recomienda DEADLINE_MS a partir del resumen (llm/resumen_logs.py). Devuelve el resultado (dict).

        diferir_cierre (P3): los muestreadores se detienen igual al terminar la latencia (la ventana medida
        no cambia), pero el resumen del costo, la VRAM del modelo (una consulta a Ollama) y el registro se
        dejan para cerrar_medicion(). Mientras tanto llm_costo = None y llm_costo_pendiente = True.

        mirada, respaldo_mirada (Fase 2): ver CUANDO VOLVER A MIRAR en el docstring del modulo. Con mirada=PRIMERA,
        resumen es un dict con los datos de la corrida (todavia no hay registros).

        variables: {nombre: texto} de las demas variables de la plantilla (consultas_json, regla_cambio,
        registros_csv, datos_json; las arma llm/miradas.py)."""
        if mirada not in ESQUEMAS:
            raise ValueError("mirada debe ser None, %r o %r" % (PRIMERA, SIGUIENTE))
        if mirada is not None and self.clave != CLAVE_DEADLINE:
            raise ValueError("con %s no hay miradas (solo P1)" % self.clave)
        if mirada is not None and (isinstance(respaldo_mirada, bool) or not isinstance(respaldo_mirada, int)
                                   or respaldo_mirada < MINIMO_MIRADA):
            raise ValueError("respaldo_mirada debe ser un entero >= %d" % MINIMO_MIRADA)
        self.mirada, self.variables = mirada, dict(variables or {})
        marcas = {"llamada_inicio_epoch_ms": _ahora_ms()}
        info = self.info_modelo()
        medicion = mc.Medicion(self.medir_costo, self.intervalo_muestreo_s, self.linea_base_s, self.pid_java,
                               self.comando_gpu, modulo_psutil=self.modulo_psutil)
        medicion.medir_linea_base()
        medicion.iniciar()
        marcas["latencia_inicio_epoch_ms"] = _ahora_ms()
        t0 = time.perf_counter()
        prompt_base = self.armar_prompt(resumen, deadline_actual)
        prompt = prompt_base
        intentos, rechazos = [], {}
        recomendado, justificacion, volver, aceptada = None, None, None, False
        for n in range(1, self.intentos + 1):
            inicio = _ahora_ms()
            ti = time.perf_counter()
            intento = {"n": n, "inicio_epoch_ms": inicio, "prompt": prompt, "respuesta_cruda": None,
                       "valor": None, "error": None, "motivo": None, "ollama": None}
            try:
                (texto, completa), intento["reintentos_api"] = self._con_reintentos_api(
                    lambda: self._llamar(prompt, self.timeout_s, resumen, deadline_actual))
                intento["respuesta_cruda"] = texto
                intento["ollama"] = self._metricas(completa)
                if mirada is None:
                    valor, just, error, motivo = validar(texto, self.techo_ms, self.minimo_ms, self.clave)
                else:
                    valor, intento["volver_a_mirar_en"], just, error, motivo = validar_mirada(
                        texto, mirada, self.techo_ms)
                intento.update(valor=valor, error=error, motivo=motivo)
            except ErrorLLM as e:
                intento.update(error=e.codigo, motivo=e.detalle or e.codigo)
            except ErrorAPILLM as e:                       # API remota caida (tras los reintentos): se detiene
                intento.update(error=e.codigo, motivo=e.detalle or e.codigo, reintentos_api=e.reintentos,
                               latencia_ms=round((time.perf_counter() - ti) * 1000, 3))
                intentos.append(intento)
                medicion.detener()
                e.intentos = intentos
                if self.registro is not None:            # la llamada fallida tambien queda registrada
                    self.registro.agregar({
                        "llm_tipo": self.tipo, "llm_modelo": info.get("llm_modelo"),
                        "llm_fecha_utc": getattr(self, "_fecha_llamada", None) or _fecha_utc(),
                        "llm_error_api": {"codigo": e.codigo, "detalle": e.detalle, "pasajero": e.pasajero},
                        "llm_detenido": True,
                        "llm_latencia_ms": round((time.perf_counter() - t0) * 1000, 3),
                        "llm_reintentos_api": sum(len(i.get("reintentos_api") or []) for i in intentos),
                        "llm_reintentos_api_detalle": [dict(r, intento=i["n"]) for i in intentos
                                                       for r in i.get("reintentos_api") or []],
                        "llm_intentos": intentos, "llm_costo_usd_estimado": _suma(
                            (i.get("ollama") or {}).get("costo_usd_estimado") for i in intentos),
                        "contexto": contexto or {}})
                raise
            intento["latencia_ms"] = round((time.perf_counter() - ti) * 1000, 3)
            intentos.append(intento)
            if intento["error"] is None:
                recomendado, justificacion, aceptada = intento["valor"], just, True
                volver = intento.get("volver_a_mirar_en")
                break
            rechazos[intento["error"]] = rechazos.get(intento["error"], 0) + 1
            if intento["respuesta_cruda"] is not None:          # el modelo respondio: se le dice por que no sirve
                prompt = prompt + string.Template(self.texto_reintento).substitute(
                    intento=n, motivo=intento["motivo"], respuesta=intento["respuesta_cruda"][:500])
        latencia_ms = round((time.perf_counter() - t0) * 1000, 3)
        marcas["latencia_fin_epoch_ms"] = _ahora_ms()
        medicion.detener()
        costo = None if diferir_cierre else self._costo(medicion)

        avisos = list(info.get("avisos", [])) + self.avisos_de_configuracion()
        if self.clave == CLAVE_DEADLINE and recomendado is not None and recomendado > AVISO_RESERVA_MS:
            avisos.append("deadline_ms = %d supera 8000 ms: la reserva provisoria de descarga dura 8 s fijos "
                          "(ReservasDescarga.java:29)" % recomendado)
        if aceptada and justificacion is None:
            avisos.append("la respuesta no trae justificacion")
        respaldo = not aceptada
        aceptado = intentos[-1] if not respaldo else None
        resultado = {
            "llm_tipo": self.tipo,
            "llm_modelo": info.get("llm_modelo"),
            "llm_modelo_digest": info.get("llm_modelo_digest"),
            "llm_modelo_detalles": info.get("llm_modelo_detalles"),
            "llm_ollama_version": info.get("llm_ollama_version"),
            "llm_temperatura": info.get("llm_temperatura"),
            "llm_semilla": info.get("llm_semilla"),
            "llm_keep_alive": info.get("llm_keep_alive"),
            "llm_num_ctx": info.get("llm_num_ctx"),
            "llm_deadline_actual_ms": deadline_actual,
            "llm_recomendacion": recomendado,
            # la primera consulta no decide el deadline: se conserva el vigente, aunque falle
            "llm_deadline_aplicado_ms": deadline_actual if mirada == PRIMERA
            else self.valor_de_respaldo(deadline_actual) if respaldo else recomendado,
            "llm_origen_deadline": None if mirada == PRIMERA else ORIGEN_RESPALDO if respaldo else ORIGEN_LLM,
            "llm_justificacion": justificacion,
            "llm_uso_respaldo": respaldo,
            "llm_motivo_respaldo": None if not respaldo else "los %d intentos fallaron: %s" % (
                len(intentos), "; ".join("%d) %s" % (i["n"], i["motivo"]) for i in intentos)),
            "llm_avisos": avisos,
            "llm_limites": {"minimo_ms": self.minimo_ms, "techo_ms": self.techo_ms, "tolerancia_ms": self.tolerancia_ms,
                            "tope_negociacion_min": self.tope_negociacion_min},
            "llm_latencia_ms": latencia_ms,
            "llm_n_intentos": len(intentos),
            "llm_n_reintentos": len(intentos) - 1,
            "llm_tiempo_total_intentos_ms": round(sum(i["latencia_ms"] for i in intentos), 3),
            "llm_rechazos_sobre_techo": rechazos.get(SOBRE_TECHO, 0),
            "llm_rechazos_bajo_minimo": rechazos.get(BAJO_MINIMO, 0),
            "llm_rechazos_por_motivo": rechazos,
            "llm_reintentos_api": sum(len(i.get("reintentos_api") or []) for i in intentos),
            "llm_reintentos_api_espera_s": sum(r["espera_s"] for i in intentos for r in i.get("reintentos_api") or []),
            "llm_reintentos_api_detalle": [dict(r, intento=i["n"]) for i in intentos
                                           for r in i.get("reintentos_api") or []],
            "llm_ollama": aceptado["ollama"] if aceptado else None,
            "llm_tokens_prompt_total": _suma(i["ollama"] and i["ollama"]["tokens_prompt"] for i in intentos),
            "llm_tokens_generados_total": _suma(i["ollama"] and i["ollama"]["tokens_generados"] for i in intentos),
            "llm_plantilla_version": self.version_primera if mirada == PRIMERA else self.version_plantilla,
            "llm_prompt": prompt_base,
            "llm_intentos": intentos,
            "llm_costo": costo,
            "marcas_tiempo": marcas,
            "contexto": contexto or {},
        }
        if self.clave != CLAVE_DEADLINE:
            # los campos llm_deadline_* guardan el valor del parametro recomendado (el nombre se conserva para
            # reutilizar el registro y las tablas); llm_parametro dice cual es
            resultado["llm_parametro"] = self.clave
        if mirada is not None:
            resultado.update(llm_mirada=mirada, llm_volver_a_mirar_en=volver,
                             llm_volver_a_mirar_aplicado=respaldo_mirada if respaldo else volver)
            resultado["llm_limites"]["minimo_mirada"] = MINIMO_MIRADA
        resultado.update(self._extra_resultado(intentos))
        marcas["llamada_fin_epoch_ms"] = _ahora_ms()
        if diferir_cierre:
            resultado["llm_costo_pendiente"] = True
            self._pendientes.append((resultado, medicion))
            return resultado
        if self.registro is not None:
            self.registro.agregar(resultado)
        return resultado

    def valor_de_respaldo(self, actual):
        """Valor que se aplica si todos los intentos fallan. DEADLINE_MS: deadline_de_respaldo. Otro parametro:
        se mantiene el vigente (con el umbral, el defecto del codigo, 60000)."""
        if self.clave == CLAVE_DEADLINE:
            return deadline_de_respaldo(actual, self.techo_ms)
        return actual

    def esquema(self):
        return esquema_de(self.clave, self.mirada)

    def _costo(self, medicion):
        costo = medicion.resultado()
        costo["vram_modelo_bytes"] = self._vram_modelo() if self.medir_costo else None
        return costo

    def cerrar_medicion(self):
        """Cierra las llamadas hechas con diferir_cierre=True: completa llm_costo (y la VRAM del modelo),
        marca medicion_cierre_epoch_ms y las agrega al registro. Devuelve los resultados cerrados."""
        cerrados = []
        while self._pendientes:
            resultado, medicion = self._pendientes.pop(0)
            resultado["llm_costo"] = self._costo(medicion)
            resultado["llm_costo_pendiente"] = False
            resultado["marcas_tiempo"]["medicion_cierre_epoch_ms"] = _ahora_ms()
            if self.registro is not None:
                self.registro.agregar(resultado)
            cerrados.append(resultado)
        return cerrados


def _suma(valores):
    v = [x for x in valores if isinstance(x, (int, float))]
    return sum(v) if v else None


class ClienteOllama(ClienteLLM):
    """Cliente de Ollama por HTTP (POST /api/chat, sin streaming, salida con esquema JSON).

    num_ctx: ventana de contexto en tokens (options.num_ctx), fija para que no dependa del
    valor por defecto del servidor (la documentacion de Ollama da 4096 en el FAQ y, en la
    pagina de contexto, un valor que depende de la VRAM). El prompt con el resumen ocupa
    ~1.000-1.200 tokens estimados y puede llegar a ~3.000 con dos reintentos. None = no
    se envia (usa el del servidor).
    """
    tipo = "ollama"

    def __init__(self, modelo, url="http://127.0.0.1:11434", semilla=42, temperatura=0, keep_alive="5m",
                 think=None, num_ctx=NUM_CTX, **comunes):
        if not modelo:
            raise ValueError("el modelo es obligatorio (ej. el nombre que muestra 'ollama list')")
        if num_ctx is not None and (isinstance(num_ctx, bool) or not isinstance(num_ctx, int) or num_ctx < 512):
            raise ValueError("num_ctx debe ser un entero >= 512 o None")
        super().__init__(**comunes)
        self.modelo, self.url = modelo, url.rstrip("/")
        self.semilla, self.temperatura, self.keep_alive, self.think = semilla, temperatura, keep_alive, think
        self.num_ctx = num_ctx

    def cuerpo(self, prompt):
        """Cuerpo JSON de POST /api/chat."""
        opciones = {"temperature": self.temperatura, "seed": self.semilla}
        if self.num_ctx is not None:
            opciones["num_ctx"] = self.num_ctx
        c = {"model": self.modelo, "messages": [{"role": "user", "content": prompt}], "stream": False,
             "format": self.esquema(), "options": opciones, "keep_alive": self.keep_alive}
        if self.think is not None:
            c["think"] = self.think
        return c

    def _http(self, metodo, ruta, cuerpo=None, timeout_s=10.0):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
        pedido = urllib.request.Request(self.url + ruta, data=datos, method=metodo,
                                        headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(pedido, timeout=timeout_s) as r:
                texto = r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            try:
                detalle = json.loads(e.read().decode("utf-8")).get("error", "")
            except Exception:
                detalle = ""
            raise ErrorLLM("http_%d" % e.code, detalle or str(e.reason))
        except (socket.timeout, TimeoutError) as e:
            raise ErrorLLM(TIEMPO_AGOTADO, "sin respuesta en %g s" % timeout_s)
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                raise ErrorLLM(TIEMPO_AGOTADO, "sin respuesta en %g s" % timeout_s)
            raise ErrorLLM(ERROR_CONEXION, str(e.reason))
        except (ConnectionError, OSError) as e:
            raise ErrorLLM(ERROR_CONEXION, str(e))
        try:
            return json.loads(texto)
        except ValueError:
            raise ErrorLLM(RESPUESTA_SERVIDOR_INVALIDA, "el servidor no devolvio JSON")

    def precalentar(self, timeout_s=300.0):
        """POST /api/generate sin prompt: Ollama solo carga el modelo (con el mismo keep_alive que las
        llamadas). Se mide aparte; un error no detiene nada, queda en el resultado y la carga ocurrira
        dentro de la primera llamada (latencia mayor)."""
        inicio = _ahora_ms()
        t0 = time.perf_counter()
        error, motivo, carga_ms = None, None, None
        try:
            r = self._http("POST", "/api/generate", {"model": self.modelo, "keep_alive": self.keep_alive}, timeout_s)
            ld = r.get("load_duration") if isinstance(r, dict) else None
            if isinstance(ld, (int, float)) and not isinstance(ld, bool):
                carga_ms = round(ld / 1e6, 3)
        except ErrorLLM as e:
            error, motivo = e.codigo, e.detalle or e.codigo
        return {"precalentado": error is None, "tiempo_ms": round((time.perf_counter() - t0) * 1000, 3),
                "carga_ms": carga_ms, "error": error, "motivo": motivo, "inicio_epoch_ms": inicio}

    def _llamar(self, prompt, timeout_s, resumen, deadline_actual):
        r = self._http("POST", "/api/chat", self.cuerpo(prompt), timeout_s)
        msg = r.get("message") if isinstance(r, dict) else None
        if not isinstance(msg, dict) or not isinstance(msg.get("content"), str):
            raise ErrorLLM(RESPUESTA_SERVIDOR_INVALIDA, "la respuesta no trae message.content")
        return msg["content"], r

    def _modelo_en(self, lista):
        nombres = {self.modelo, self.modelo + ":latest"}
        for m in lista or []:
            if m.get("name") in nombres or m.get("model") in nombres:
                return m
        return None

    def _info_modelo(self):
        avisos, version, digest, detalles = [], None, None, None
        try:
            version = self._http("GET", "/api/version").get("version")
        except ErrorLLM as e:
            avisos.append("no se pudo leer la version de Ollama (%s)" % e)
        try:
            m = self._modelo_en(self._http("GET", "/api/tags").get("models"))
            if m is None:
                avisos.append("el modelo %s no aparece en /api/tags: digest desconocido" % self.modelo)
            else:
                digest, detalles = m.get("digest"), m.get("details")
        except ErrorLLM as e:
            avisos.append("no se pudo leer /api/tags (%s)" % e)
        return {"llm_modelo": self.modelo, "llm_modelo_digest": digest, "llm_modelo_detalles": detalles,
                "llm_ollama_version": version, "llm_temperatura": self.temperatura, "llm_semilla": self.semilla,
                "llm_keep_alive": self.keep_alive, "llm_num_ctx": self.num_ctx, "avisos": avisos}

    def _vram_modelo(self):
        try:
            m = self._modelo_en(self._http("GET", "/api/ps").get("models"))
        except ErrorLLM:
            return None
        return None if m is None else m.get("size_vram")


# ── Gemini en Vertex AI (linea llm-gemini; llm/BITACORA_GEMINI.md, G0) ─────────

GEMINI_UBICACION = "global"
GEMINI_THINKING_LEVEL = "minimal"
NIVELES_THINKING = ("minimal", "low", "medium", "high")
# Precio oficial, USD por 1 millon de tokens, nivel Standard, endpoint global. Leido el 2026-12-14 en
# https://cloud.google.com/model-garden/pricing (seccion "Gemini 3"): el thinking se cobra como salida
# ("Text output (response and reasoning)"). Es una ESTIMACION; la factura real esta en Cloud Billing.
PRECIOS_GEMINI_USD_POR_MTOK = {
    "gemini-3.5-flash-lite": {"entrada": 0.30, "entrada_cache": 0.03, "salida": 2.50,
                              "fuente": "https://cloud.google.com/model-garden/pricing (leido 2026-12-14)"},
}
AVISO_TEMPERATURA_GEMINI = ("temperatura no configurable: el modelo ignora temperature/top_p/top_k y usa "
                            "temperature=1.0, top_p=0.95, top_k=64 (documentacion oficial de Gemini 3.5 Flash-Lite)")


def _fecha_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def validar_modelo_gemini(modelo):
    """Texto del error o None. Version fija: sin alias 'latest' y sin nombres de Ollama (con ':')."""
    if not isinstance(modelo, str) or not modelo.strip():
        return "el modelo de Gemini es obligatorio (ej. gemini-3.5-flash-lite)"
    if "latest" in modelo.lower():
        return "modelo %r: no se aceptan alias 'latest' (version fija)" % modelo
    if ":" in modelo or "/" in modelo:
        return "modelo %r: debe ser el ID de Vertex AI (ej. gemini-3.5-flash-lite), no un nombre de Ollama" % modelo
    return None


def costo_gemini_usd(modelo, tokens_prompt, tokens_salida, tokens_thinking, tokens_cache=None):
    """Costo estimado de un intento (USD) segun PRECIOS_GEMINI_USD_POR_MTOK, o None si no hay tarifa."""
    t = PRECIOS_GEMINI_USD_POR_MTOK.get(modelo)
    if t is None or tokens_prompt is None:
        return None
    cache = tokens_cache or 0
    salida = (tokens_salida or 0) + (tokens_thinking or 0)
    return round(((tokens_prompt - cache) * t["entrada"] + cache * t["entrada_cache"] + salida * t["salida"]) / 1e6,
                 8)


class ClienteGemini(ClienteLLM):
    """Gemini en Vertex AI con el SDK google-genai (vertexai=True). Autenticacion: ADC (en la VM, la cuenta de
    servicio de Compute con scope cloud-platform); no se usan claves de API.

    - Version fija del modelo (sin alias 'latest'); se registra el model_version que devuelve cada respuesta.
    - Salida JSON con el mismo esquema que Ollama (response_json_schema), thinking_level configurable
      (defecto "minimal"). La temperatura NO se envia: el modelo la fija en 1.0 (aviso en llm_avisos).
    - semilla: se envia como seed (la documentacion dice que el modelo la admite); None = no se envia.
    - Reintentos del SDK desactivados (attempts=1) y timeout por envio = timeout_s. Un error pasajero (429,
      408, 5xx, tiempo agotado, conexion) se reintenta hasta 3 veces con esperas de 5, 30 y 120 s
      (_con_reintentos_api); si persiste, o si no es pasajero (401/403/404/400...), ErrorAPILLM detiene la
      ejecucion, sin respaldo. Las respuestas invalidas (JSON o rango)
      siguen el mismo camino que Ollama: hasta `intentos` intentos y, si todos fallan, el respaldo.
    - Cada intento registra tokens de entrada, salida, thinking y cache, model_version, response_id, la
      latencia y el costo estimado (USD); el resultado suma los tokens y el costo de todos los intentos.
    """
    tipo = "gemini"

    def __init__(self, modelo, proyecto=None, ubicacion=GEMINI_UBICACION, thinking_level=GEMINI_THINKING_LEVEL,
                 semilla=42, **comunes):
        error = validar_modelo_gemini(modelo)
        if error:
            raise ValueError(error)
        if thinking_level not in NIVELES_THINKING:
            raise ValueError("thinking_level debe ser uno de %s" % (NIVELES_THINKING,))
        proyecto = proyecto or os.environ.get("GOOGLE_CLOUD_PROJECT")
        if not proyecto:
            raise ValueError("falta el proyecto de GCP (proyecto_gcp o la variable GOOGLE_CLOUD_PROJECT)")
        if semilla is not None and (isinstance(semilla, bool) or not isinstance(semilla, int)):
            raise ValueError("semilla debe ser un entero o None")
        comunes.setdefault("linea_base_s", 0)          # sin GPU local que medir
        super().__init__(**comunes)
        self.modelo, self.proyecto, self.ubicacion = modelo, proyecto, ubicacion
        self.thinking_level, self.semilla = thinking_level, semilla
        self._cliente = self._tipos = self._errores = None
        self._sdk_version = None
        self._fecha_llamada = None

    def _sdk(self):
        if self._cliente is None:
            try:
                from google import genai
                from google.genai import errors, types
            except ImportError as e:
                raise ErrorAPILLM("sdk_no_instalado", "falta el paquete google-genai (%s)" % e)
            self._tipos, self._errores = types, errors
            self._sdk_version = getattr(genai, "__version__", None)
            opciones = types.HttpOptions(timeout=int(self.timeout_s * 1000),
                                         retry_options=types.HttpRetryOptions(attempts=1))
            self._cliente = genai.Client(vertexai=True, project=self.proyecto, location=self.ubicacion,
                                         http_options=opciones)
        return self._cliente

    def configuracion(self):
        t = self._tipos
        c = dict(response_mime_type="application/json", response_json_schema=self.esquema(),
                 thinking_config=t.ThinkingConfig(thinking_level=self.thinking_level.upper()))
        if self.semilla is not None:
            c["seed"] = self.semilla
        return t.GenerateContentConfig(**c)

    def _error_api(self, e):
        if isinstance(e, ErrorAPILLM):
            return e
        if self._errores is not None and isinstance(e, self._errores.APIError):
            return ErrorAPILLM("http_%s" % getattr(e, "code", "?"), str(e)[:1000])
        nombre = type(e).__name__.lower()
        if "timeout" in nombre or isinstance(e, (socket.timeout, TimeoutError)):
            return ErrorAPILLM(TIEMPO_AGOTADO, "sin respuesta en %g s (%s)" % (self.timeout_s, type(e).__name__))
        modulo = type(e).__module__ or ""
        if (isinstance(e, (ConnectionError, OSError)) or modulo.split(".")[0] in ("httpx", "httpcore")
                or nombre == "transporterror"):          # red: httpx/httpcore, google.auth TransportError
            return ErrorAPILLM(ERROR_CONEXION, "%s: %s" % (type(e).__name__, str(e)[:1000]))
        return ErrorAPILLM(ERROR_SDK, "%s: %s" % (type(e).__name__, str(e)[:1000]))

    def _llamar(self, prompt, timeout_s, resumen, deadline_actual):
        cliente = self._sdk()
        t0 = time.perf_counter()
        try:
            r = cliente.models.generate_content(model=self.modelo, contents=prompt, config=self.configuracion())
        except Exception as e:                           # red, HTTP (4xx/5xx, cuota), tiempo agotado
            raise self._error_api(e)
        latencia_api_ms = round((time.perf_counter() - t0) * 1000, 3)
        u = r.usage_metadata
        cand = r.candidates[0] if r.candidates else None
        fin = getattr(getattr(cand, "finish_reason", None), "value", getattr(cand, "finish_reason", None))
        completa = {
            "model_version": r.model_version, "response_id": r.response_id,
            "create_time": r.create_time.isoformat() if r.create_time else None,
            "finish_reason": fin, "latencia_api_ms": latencia_api_ms,
            "tokens_prompt": getattr(u, "prompt_token_count", None),
            "tokens_salida": getattr(u, "candidates_token_count", None),
            "tokens_thinking": getattr(u, "thoughts_token_count", None),
            "tokens_cache": getattr(u, "cached_content_token_count", None),
            "tokens_total": getattr(u, "total_token_count", None),
            "traffic_type": getattr(getattr(u, "traffic_type", None), "value", None),
            "bloqueo": str(r.prompt_feedback) if r.prompt_feedback else None,
        }
        try:
            texto = r.text
        except Exception:                                # partes no textuales: se trata como respuesta vacia
            texto = None
        # sin texto (bloqueo, MAX_TOKENS): el modelo respondio sin contenido; es un intento invalido, no una
        # falla de la API, y sigue el camino de los reintentos
        return texto if isinstance(texto, str) else "", completa

    def _metricas(self, c):
        if not isinstance(c, dict):
            return None
        return {"total_ms": c["latencia_api_ms"], "carga_ms": None, "eval_prompt_ms": None, "generacion_ms": None,
                "tokens_prompt": c["tokens_prompt"], "tokens_generados": c["tokens_salida"],
                "tokens_thinking": c["tokens_thinking"], "tokens_cache": c["tokens_cache"],
                "tokens_total": c["tokens_total"], "tokens_por_s": None, "done_reason": c["finish_reason"],
                "model_version": c["model_version"], "response_id": c["response_id"],
                "create_time": c["create_time"], "traffic_type": c["traffic_type"], "bloqueo": c["bloqueo"],
                "costo_usd_estimado": costo_gemini_usd(self.modelo, c["tokens_prompt"], c["tokens_salida"],
                                                       c["tokens_thinking"], c["tokens_cache"])}

    def _extra_resultado(self, intentos):
        ms = [i["ollama"] for i in intentos if i.get("ollama")]
        versiones = sorted({m["model_version"] for m in ms if m.get("model_version")})
        extra = {"llm_fecha_utc": self._fecha_llamada,
                 "llm_modelo_version_respuesta": versiones[0] if len(versiones) == 1 else versiones or None,
                 "llm_tokens_thinking_total": _suma(m.get("tokens_thinking") for m in ms),
                 "llm_tokens_cache_total": _suma(m.get("tokens_cache") for m in ms),
                 "llm_costo_usd_estimado": _suma(m.get("costo_usd_estimado") for m in ms),
                 "llm_tarifa": PRECIOS_GEMINI_USD_POR_MTOK.get(self.modelo)}
        return extra

    def recomendar(self, resumen, deadline_actual, contexto=None, diferir_cierre=False, **mirada):
        self._fecha_llamada = _fecha_utc()
        r = super().recomendar(resumen, deadline_actual, contexto, diferir_cierre, **mirada)   # ErrorAPILLM: se registra
        versiones = r.get("llm_modelo_version_respuesta")
        if versiones and versiones != self.modelo:
            r["llm_avisos"].append("model_version de la respuesta (%s) distinto del modelo pedido (%s)"
                                   % (versiones, self.modelo))
        return r

    def _info_modelo(self):
        cliente = self._sdk()

        def obtener():
            try:
                return cliente.models.get(model=self.modelo)
            except Exception as e:
                raise self._error_api(e)
        m, reintentos = self._con_reintentos_api(obtener, etapa="info_modelo")
        detalles = {"proveedor": "vertex_ai", "proyecto": self.proyecto, "ubicacion": self.ubicacion,
                    "thinking_level": self.thinking_level, "sdk": "google-genai %s" % self._sdk_version,
                    "nombre_api": m.name, "version_api": m.version, "reintentos_sdk": 0,
                    "timeout_s": self.timeout_s, "esperas_reintento_api_s": list(self.esperas_api_s),
                    "reintentos_api_info_modelo": reintentos}
        return {"llm_modelo": self.modelo, "llm_modelo_digest": None, "llm_modelo_detalles": detalles,
                "llm_ollama_version": None, "llm_temperatura": None, "llm_semilla": self.semilla,
                "llm_keep_alive": None, "llm_num_ctx": None, "avisos": [AVISO_TEMPERATURA_GEMINI]}


# Configuracion de los pipelines (P1, P2, P3): "proveedor" elige el cliente.
PROVEEDORES = ("ollama", "gemini")
DEFECTOS_PROVEEDOR = {
    "proveedor": "ollama",            # "ollama" (linea qwen3, PC) o "gemini" (linea llm-gemini, VM)
    "proyecto_gcp": None,             # None = variable GOOGLE_CLOUD_PROJECT
    "ubicacion": GEMINI_UBICACION,
    "thinking_level": GEMINI_THINKING_LEVEL,
}


def validar_proveedor(c, errores):
    """Valida las claves de DEFECTOS_PROVEEDOR (y el modelo si es Gemini); agrega los errores a la lista."""
    if c.get("proveedor") not in PROVEEDORES:
        errores.append("'proveedor' debe ser uno de %s" % (PROVEEDORES,))
        return
    if c["proveedor"] != "gemini":
        return
    e = validar_modelo_gemini(c.get("modelo"))
    if e:
        errores.append("'modelo': " + e)
    if c.get("thinking_level") not in NIVELES_THINKING:
        errores.append("'thinking_level' debe ser uno de %s" % (NIVELES_THINKING,))
    for k in ("ubicacion",):
        if not isinstance(c.get(k), str) or not c[k].strip():
            errores.append("'%s' debe ser un texto no vacio" % k)
    p = c.get("proyecto_gcp")
    if p is None and not os.environ.get("GOOGLE_CLOUD_PROJECT"):
        errores.append("con proveedor gemini hace falta 'proyecto_gcp' o la variable GOOGLE_CLOUD_PROJECT")
    elif p is not None and (not isinstance(p, str) or not p.strip()):
        errores.append("'proyecto_gcp' debe ser un texto o null")


def ajustar_config_proveedor(c):
    """Con Gemini, las claves propias de Ollama no se usan: quedan en None para que las tablas y el registro no
    muestren valores que no se aplicaron (temperatura 0, url, keep_alive, num_ctx). Sin precalentamiento."""
    if c.get("proveedor") == "gemini":
        c.update(url=None, temperatura=None, keep_alive=None, num_ctx=None, precalentar=False)
    return c


def cliente_gemini_de_config(cfg):
    """Fabrica de cliente para los pipelines (cfg ya validada). Sin tope: los pipelines corren con tope null."""
    return ClienteGemini(cfg["modelo"], proyecto=cfg.get("proyecto_gcp"), ubicacion=cfg["ubicacion"],
                         thinking_level=cfg["thinking_level"], semilla=cfg["semilla"], techo_ms=cfg["techo_ms"],
                         tope_negociacion_min=None, intentos=cfg["intentos"], timeout_s=cfg["timeout_s"],
                         ruta_registro=cfg.get("_ruta_registro"), medir_costo=cfg["medir_costo"],
                         plantilla=cfg.get("plantilla_ruta") or PLANTILLA,
                         plantilla_primera=cfg.get("plantilla_primera_ruta") or PLANTILLA_PRIMERA,
                         clave=cfg.get("clave_parametro", CLAVE_DEADLINE), minimo_ms=cfg.get("minimo_ms", MINIMO_MS))


class LLMFalso(ClienteLLM):
    """LLM falso: valor fijo o funcion(resumen, deadline_actual) -> entero. Mismo resultado y registro.

    latencia_s   espera simulada por intento
    fallas       secuencia por intento de CADA llamada a recomendar (se reinicia en cada llamada):
                 None (responde bien), "json_invalido", "bajo_minimo" (0), "sobre_techo"
                 (techo + 1), "tiempo_agotado" (espera min(latencia_s, timeout_s) y falla) o
                 "error_conexion"; con mirada, tambien "mirada_invalida" ("pronto") y "mirada_bajo_minimo" (9).
    volver       volver_a_mirar_en (Fase 2): entero, None o funcion(resumen, deadline_actual). En la primera
                 consulta, None responde el minimo (10). El deadline (valor o funcion) no se usa en ella.
    nombre       texto para llm_modelo ("falso:<nombre>"); por defecto el valor o el nombre de la funcion.
    """
    tipo = "falso"
    FALLAS = (None, JSON_INVALIDO, BAJO_MINIMO, SOBRE_TECHO, TIEMPO_AGOTADO, ERROR_CONEXION,
              MIRADA_INVALIDA, MIRADA_BAJO_MINIMO)

    def __init__(self, valor=None, funcion=None, latencia_s=0.0, fallas=(), nombre=None, volver=None, **comunes):
        if (valor is None) == (funcion is None):
            raise ValueError("entregar valor o funcion (uno de los dos)")
        for f in fallas:
            if f not in self.FALLAS:
                raise ValueError("falla desconocida: %r" % (f,))
        comunes.setdefault("medir_costo", False)
        super().__init__(**comunes)
        self.valor, self.funcion, self.latencia_s, self.fallas = valor, funcion, latencia_s, list(fallas)
        self.nombre = nombre or ("valor=%s" % valor if funcion is None else getattr(funcion, "__name__", "funcion"))
        self.volver = volver
        self._n = 0

    def recomendar(self, resumen, deadline_actual, contexto=None, diferir_cierre=False, **mirada):
        self._n = 0
        return super().recomendar(resumen, deadline_actual, contexto, diferir_cierre, **mirada)

    def _llamar(self, prompt, timeout_s, resumen, deadline_actual):
        falla = self.fallas[self._n] if self._n < len(self.fallas) else None
        self._n += 1
        if falla == TIEMPO_AGOTADO:
            time.sleep(min(self.latencia_s, timeout_s))
            raise ErrorLLM(TIEMPO_AGOTADO, "sin respuesta en %g s (simulado)" % timeout_s)
        if self.latencia_s:
            time.sleep(self.latencia_s)
        if falla == ERROR_CONEXION:
            raise ErrorLLM(ERROR_CONEXION, "conexion rechazada (simulado)")
        if falla == JSON_INVALIDO:
            return '{"deadline_ms": 6000, "justificacion": "sin cerrar', None
        just = "LLM falso (%s)" % self.nombre
        if self.mirada is not None:
            if falla == MIRADA_INVALIDA:
                m = "pronto"
            elif falla == MIRADA_BAJO_MINIMO:
                m = MINIMO_MIRADA - 1
            else:
                m = self.volver(resumen, deadline_actual) if callable(self.volver) else self.volver
                m = MINIMO_MIRADA if m is None and self.mirada == PRIMERA else m
            if self.mirada == PRIMERA:
                return json.dumps({"volver_a_mirar_en": m, "justificacion": just}), None
        if falla == BAJO_MINIMO:
            v = self.minimo_ms - 1
        elif falla == SOBRE_TECHO:
            v = self.techo_ms + 1
        else:
            v = self.valor if self.funcion is None else self.funcion(resumen, deadline_actual)
        if self.mirada is not None:
            return json.dumps({"deadline_ms": v, "volver_a_mirar_en": m, "justificacion": just}), None
        return json.dumps({self.clave: v, "justificacion": just}), None

    def _info_modelo(self):
        return {"llm_modelo": "falso:%s" % self.nombre, "llm_modelo_digest": None, "llm_modelo_detalles": None,
                "llm_ollama_version": None, "llm_temperatura": None, "llm_semilla": None, "llm_keep_alive": None,
                "llm_num_ctx": None,
                "avisos": []}


# ── Agregacion de registros ─────────────────────────────────────────────────

METRICAS_AGREGADAS = (
    ("latencia_ms", lambda r: r.get("llm_latencia_ms")),
    ("tiempo_total_intentos_ms", lambda r: r.get("llm_tiempo_total_intentos_ms")),
    ("reintentos", lambda r: r.get("llm_n_reintentos")),
    ("ollama_total_ms", lambda r: (r.get("llm_ollama") or {}).get("total_ms")),
    ("ollama_carga_ms", lambda r: (r.get("llm_ollama") or {}).get("carga_ms")),
    ("tokens_prompt", lambda r: (r.get("llm_ollama") or {}).get("tokens_prompt")),
    ("tokens_generados", lambda r: (r.get("llm_ollama") or {}).get("tokens_generados")),
    ("tokens_por_s", lambda r: (r.get("llm_ollama") or {}).get("tokens_por_s")),
    ("vram_max_mib", lambda r: ((r.get("llm_costo") or {}).get("gpu") or {}).get("vram_max_mib")),
    ("energia_gpu_j", lambda r: ((r.get("llm_costo") or {}).get("gpu") or {}).get("energia_j_estimada")),
    ("energia_reposo_j", lambda r: ((r.get("llm_costo") or {}).get("gpu_reposo") or {}).get("energia_reposo_j")),
)


def percentil(valores, p):
    """Percentil p (0-100) con interpolacion lineal entre los valores ordenados (metodo 'inclusive')."""
    v = sorted(valores)
    if not v:
        return None
    if len(v) == 1:
        return v[0]
    k = (len(v) - 1) * p / 100.0
    i = int(math.floor(k))
    if i + 1 >= len(v):
        return v[-1]
    return v[i] + (v[i + 1] - v[i]) * (k - i)


def agregar_registros(rutas, salida_csv=None):
    """Media, mediana, p95 y maximo de las metricas de costo de varios registros, por modelo.

    Devuelve las filas (dicts); si se da salida_csv, tambien las escribe.
    Columnas: llm_tipo, llm_modelo, metrica, n, media, mediana, p95, maximo.
    """
    grupos = {}
    for ruta in rutas:
        for r in Registro(ruta).leer()["llamadas"]:
            grupos.setdefault((r.get("llm_tipo"), r.get("llm_modelo")), []).append(r)
    filas = []
    for (tipo, modelo) in sorted(grupos, key=lambda k: (str(k[0]), str(k[1]))):
        llamadas = grupos[(tipo, modelo)]
        for nombre, extraer in METRICAS_AGREGADAS:
            v = [x for x in (extraer(r) for r in llamadas) if isinstance(x, (int, float)) and not isinstance(x, bool)]
            filas.append({"llm_tipo": tipo, "llm_modelo": modelo, "metrica": nombre, "n": len(v),
                          "media": round(statistics.mean(v), 3) if v else "",
                          "mediana": round(statistics.median(v), 3) if v else "",
                          "p95": round(percentil(v, 95), 3) if v else "",
                          "maximo": max(v) if v else ""})
    if salida_csv:
        with open(salida_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["llm_tipo", "llm_modelo", "metrica", "n", "media", "mediana", "p95",
                                              "maximo"])
            w.writeheader()
            w.writerows(filas)
    return filas


# ── Linea de comandos ───────────────────────────────────────────────────────

def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Cliente LLM para recomendar DEADLINE_MS.")
    sub = p.add_subparsers(dest="orden", required=True)
    pr = sub.add_parser("probar", help="resume una corrida y pide una recomendacion")
    pr.add_argument("--corrida", required=True, help="carpeta corridas/<etiqueta>")
    pr.add_argument("--fraccion", type=float, help="resumir solo la primera fraccion de filas")
    pr.add_argument("--modelo", help="modelo de Ollama o ID de Gemini en Vertex AI")
    pr.add_argument("--proveedor", choices=PROVEEDORES, default="ollama")
    pr.add_argument("--proyecto", help="proyecto de GCP (Gemini; defecto GOOGLE_CLOUD_PROJECT)")
    pr.add_argument("--ubicacion", default=GEMINI_UBICACION, help="location de Vertex AI (Gemini)")
    pr.add_argument("--thinking-level", default=GEMINI_THINKING_LEVEL, choices=NIVELES_THINKING)
    pr.add_argument("--falso", type=int, help="usar el LLM falso con este valor fijo")
    pr.add_argument("--url", default="http://127.0.0.1:11434")
    pr.add_argument("--techo", type=int, default=TECHO_MS)
    pr.add_argument("--timeout", type=float, default=120.0)
    pr.add_argument("--semilla", type=int, default=42)
    pr.add_argument("--keep-alive", default="5m")
    pr.add_argument("--num-ctx", type=int, default=NUM_CTX, help="ventana de contexto (options.num_ctx)")
    pr.add_argument("--registro", help="archivo JSON donde agregar la llamada")
    pr.add_argument("--sin-costo", action="store_true", help="no medir GPU ni procesos")
    ag = sub.add_parser("agregar", help="estadisticas de costo de varios registros")
    ag.add_argument("--salida", required=True, help="CSV de salida")
    ag.add_argument("registros", nargs="+")
    a = p.parse_args(argv)
    if a.orden == "agregar":
        filas = agregar_registros(a.registros, a.salida)
        print("%d filas -> %s" % (len(filas), a.salida))
        return 0
    if (a.modelo is None) == (a.falso is None):
        p.error("entregar --modelo o --falso")
    cfg = rl.leer_configuracion(a.corrida)
    resumen = rl.resumir_corrida(a.corrida, fraccion=a.fraccion)
    comunes = dict(techo_ms=a.techo, tope_negociacion_min=cfg.get("tope_negociacion_min"), timeout_s=a.timeout,
                   ruta_registro=a.registro, medir_costo=not a.sin_costo)
    if a.falso is not None:
        cliente = LLMFalso(valor=a.falso, **comunes)
    elif a.proveedor == "gemini":
        cliente = ClienteGemini(a.modelo, proyecto=a.proyecto, ubicacion=a.ubicacion,
                                thinking_level=a.thinking_level, semilla=a.semilla, **comunes)
    else:
        cliente = ClienteOllama(a.modelo, url=a.url, semilla=a.semilla, keep_alive=a.keep_alive,
                                num_ctx=a.num_ctx, **comunes)
    r = cliente.recomendar(resumen, cfg["deadline_ms"], contexto={"corrida": os.path.basename(a.corrida.rstrip("/\\")),
                                                                   "fraccion": a.fraccion})
    sin_prompt = {k: v for k, v in r.items() if k not in ("llm_prompt", "llm_intentos")}
    print(json.dumps(sin_prompt, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
