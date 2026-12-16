"""Piezas comunes de los pipelines con LLM (P1 ahora; P2 y P3 deben seguir el mismo patron).

Que hay aqui:
  LanzadorJade         lanza UNA corrida de JADE con correr_lote.py (importado, sin modificarlo):
                       arma el lote en memoria, lo valida con correr_lote.validar_datos y lo corre
                       con correr_lote.correr en una carpeta de lote propia. Devuelve el estado
                       (OK / NO VALIDA / fallida / colgada) y la carpeta corridas/<etiqueta>/.
  verificar_configuracion   revisa en configuracion.json que Java aplico lo pedido
                       (deadline_ms, tope_negociacion_min null, usar_plan_inicial_fijo false).
  datos_plan / comparar_planes   lee resumen_plan.json y compara dos corridas:
                       principal = toneladas_descargadas_en_turno; validez = corrida_valida y
                       0 solapes (por pala y en total).
  validar_* / marca_fecha / escribir_json   ayudas para validar configuraciones y escribir.
  LanzadorJadeVivo     (P3) lanza UNA corrida con las piezas de correr_lote (validar_datos, compilar,
                       comando, terminar, estado_de; sin modificarlo), lee en vivo
                       <prefijo>negotiations.csv y, al cerrar N negociaciones (en el orden del
                       archivo), llama a al_disparar; si este devuelve un entero k, lo vuelve a llamar
                       k negociaciones despues (Fase 2); si devuelve "detener", termina la
                       JVM, espera a que los puertos de JADE queden libres y guarda los CSV crudos de la corrida detenida.
  leer_linea_configuracion / verificar_log_configuracion   la linea [ConfiguracionCorrida] que Java
                       escribe al arrancar (ConfiguracionCorrida.java:244-248): deadline, tope y
                       parametros con su origen. Es lo unico que queda de una corrida detenida
                       (configuracion.json se escribe al final, EstadisticasPlanInicial.java:103).
  contar_escenario     palas y camiones del .owl, contados como Java.
  puertos_ocupados / esperar_puertos_libres   puertos de JADE (1099 y 7778) en estado LISTEN.

Patron de un pipeline (para P2 y P3):
  validar_config_pX(datos) -> config completa (con defectos) o ValueError con TODOS los errores;
  ejecutar_pX(config, *, lanzador=None, fabrica_cliente=None, avisar=print) -> dict con el resumen;
  python -m llm.pipeline_pX ... (linea de comandos). interfaz_lotes.py podra llamar a ejecutar_pX
  sin cambiar el pipeline.

Una sola corrida a la vez (JADE usa el puerto 1099).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from xml.dom import minidom

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import correr_lote as cl  # noqa: E402  (despues de ajustar sys.path)
from llm import resumen_logs as rl  # noqa: E402

ErrorLote = cl.ErrorLote
MOTIVO_PLAN_VACIO = "no valida: plan vacio"      # toneladas_descargadas_en_turno = 0 (X8a)
ESTADOS_CON_PLAN = ("OK", "NO VALIDA")      # estados en que la corrida dejo resumen_plan.json


# ───────────────────────── ayudas de validacion y archivos ─────────────────────────

def es_entero(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validar_entero(datos, clave, errores, minimo=None, maximo=None):
    """Agrega un error si datos[clave] no es un entero en [minimo, maximo]."""
    v = datos.get(clave)
    if not es_entero(v) or (minimo is not None and v < minimo) or (maximo is not None and v > maximo):
        rango = ("entre %d y %d" % (minimo, maximo) if maximo is not None
                 else ">= %d" % minimo if minimo is not None else "")
        errores.append("'%s' debe ser un entero %s (se recibio %s)" % (clave, rango, json.dumps(v)))


def validar_booleano(datos, clave, errores):
    if not isinstance(datos.get(clave), bool):
        errores.append("'%s' debe ser true o false (se recibio %s)" % (clave, json.dumps(datos.get(clave))))


def validar_nombre(datos, clave, errores):
    v = datos.get(clave)
    if not isinstance(v, str) or not cl.NOMBRE_VALIDO.match(v):
        errores.append("'%s' solo puede tener letras, numeros, _ . - (se recibio %s)" % (clave, json.dumps(v)))


def marca_fecha():
    """Fecha y hora para nombres de carpeta: 20261208_153012."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def escribir_json(ruta, datos):
    """Escritura atomica (archivo temporal + reemplazo), como correr_lote."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    cl.escribir_json(ruta, datos)


def leer_json(ruta):
    """dict del archivo, o None si no existe o no es JSON valido."""
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def carpeta_corrida(etiqueta):
    """corridas/<etiqueta>/ segun el REPO de correr_lote (las pruebas lo cambian)."""
    return Path(cl.REPO) / "corridas" / etiqueta


# ───────────────────────── lanzador de JADE ─────────────────────────

class LanzadorJade:
    """Lanza corridas de JADE de a una con correr_lote.correr (importado, sin modificarlo).

    tiempo_maximo_min   seguro contra corridas colgadas (defecto 360, el de correr_lote; None = sin limite).
                        No es el tope de la negociacion: ese va en correr(..., tope_negociacion_min).
    compilar            compilar src/ antes de la primera corrida (como correr_lote); despues no.
    """

    def __init__(self, tiempo_maximo_min=cl.TIEMPO_MAXIMO_POR_DEFECTO_MIN, compilar=True):
        self.tiempo_maximo_min = tiempo_maximo_min
        self.compilar = compilar
        self._compilado = False

    def armar_lote(self, nombre, escenario, parametros, tope_negociacion_min=None):
        """JSON de lote de correr_lote con una configuracion de 1 repeticion.
        tope_negociacion_min None = sin tope (se entrega -Dtds.topeNegociacionMin=null)."""
        conf = {"nombre": nombre, "escenario": escenario, "repeticiones": 1}
        conf.update(parametros or {})
        return {"tiempo_maximo_por_corrida_min": self.tiempo_maximo_min,
                "tope_negociacion_min": tope_negociacion_min,
                "configuraciones": [conf]}

    def correr(self, nombre, escenario, parametros, dir_lote, tope_negociacion_min=None):
        """Corre (o retoma) la corrida <nombre>_r01. Devuelve
        {"etiqueta", "carpeta", "estado", "motivo", "duracion_s", "retomada", "dir_lote", "plan_vacio"}.

        estado: OK / NO VALIDA (dejo resumen_plan.json), fallida (sin resumen_plan.json) o colgada.
        Si corridas/<etiqueta>/ ya existe, correr_lote la salta: se toma su resumen_plan.json
        (retomada = True) o, si no lo tiene, queda fallida (carpeta a medias: hay que moverla).
        ErrorLote si la configuracion es invalida o la compilacion falla.
        """
        datos = self.armar_lote(nombre, escenario, parametros, tope_negociacion_min)
        gen, corridas = cl.validar_datos(datos)
        dir_lote = Path(dir_lote)
        dir_lote.mkdir(parents=True, exist_ok=True)
        ruta_json = dir_lote / "experimento.json"
        escribir_json(ruta_json, datos)
        compilar_ahora = self.compilar and not self._compilado
        cl.correr(str(ruta_json), gen, corridas, dir_lote=dir_lote, compilar_antes=compilar_ahora)
        if compilar_ahora:
            self._compilado = True
        etiqueta = corridas[0]["etiqueta"]
        registro = leer_json(dir_lote / "lote.json") or {}
        fila = next((c for c in reversed(registro.get("corridas", [])) if c.get("etiqueta") == etiqueta), {})
        estado, motivo = fila.get("estado"), fila.get("motivo")
        retomada = estado == "saltada"
        plan_vacio = bool(fila.get("plan_vacio"))
        if retomada or estado is None:
            est, plan_vacio = cl.estado_de(etiqueta)
            estado = est or "fallida"
            if est is None:
                motivo = ("corridas/%s ya existia sin resumen_plan.json (corrida a medias): muevela para repetirla"
                          % etiqueta)
        return {"etiqueta": etiqueta, "carpeta": str(carpeta_corrida(etiqueta)), "estado": estado,
                "motivo": motivo, "duracion_s": fila.get("duracion_s"), "retomada": retomada,
                "dir_lote": str(dir_lote), "plan_vacio": plan_vacio}


# ───────────────────────── verificacion y comparacion ─────────────────────────

def verificar_configuracion(carpeta, deadline_esperado, tope_esperado=None):
    """Revisa en configuracion.json que Java aplico lo pedido. Devuelve
    {"ok", "problemas": [...], "deadline_ms", "origen_deadline", "tope_negociacion_min",
     "usar_plan_inicial_fijo"}."""
    cfg = leer_json(Path(carpeta) / "configuracion.json")
    if cfg is None:
        return {"ok": False, "problemas": ["no hay configuracion.json legible en %s" % carpeta],
                "deadline_ms": None, "origen_deadline": None, "tope_negociacion_min": None,
                "usar_plan_inicial_fijo": None}
    problemas = []
    dl = cfg.get("deadline_ms")
    if dl != deadline_esperado:
        problemas.append("deadline_ms = %s, se esperaba %s" % (json.dumps(dl), deadline_esperado))
    origen = (cfg.get("origen_parametros") or {}).get("deadline_ms")
    if origen != "propiedad":
        problemas.append("origen de deadline_ms = %s, se esperaba \"propiedad\" (el -D no se leyo)"
                         % json.dumps(origen))
    if "tope_negociacion_min" not in cfg:
        problemas.append("configuracion.json no trae tope_negociacion_min")
    elif cfg["tope_negociacion_min"] != tope_esperado:
        problemas.append("tope_negociacion_min = %s, se esperaba %s"
                         % (json.dumps(cfg["tope_negociacion_min"]), json.dumps(tope_esperado)))
    if cfg.get("usar_plan_inicial_fijo") is not False:
        problemas.append("usar_plan_inicial_fijo = %s, se esperaba false" % json.dumps(cfg.get("usar_plan_inicial_fijo")))
    return {"ok": not problemas, "problemas": problemas, "deadline_ms": dl, "origen_deadline": origen,
            "tope_negociacion_min": cfg.get("tope_negociacion_min"),
            "usar_plan_inicial_fijo": cfg.get("usar_plan_inicial_fijo")}


def datos_plan(carpeta):
    """Lo que se compara de resumen_plan.json, o None si no existe.

    valida_p1 = corrida_valida (negociacion completa) Y sin solapes (total y por pala) Y
    toneladas_descargadas_en_turno > 0 (X8a: Java da corrida_valida = true con un plan vacio).
    motivo_no_valida = MOTIVO_PLAN_VACIO si las toneladas son 0; None si no es por eso."""
    d = leer_json(Path(carpeta) / "resumen_plan.json")
    if d is None:
        return None
    por_pala = {p.get("pala"): p.get("solapes") for p in (d.get("palas") or []) if isinstance(p, dict)}
    solapes_total = d.get("solapes_total")
    suma_palas = sum(v for v in por_pala.values() if es_entero(v)) if por_pala else None
    sin_solapes = solapes_total == 0 and (suma_palas in (None, 0))
    t = d.get("toneladas_descargadas_en_turno")
    con_toneladas = isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0
    sin_carga = not con_toneladas and t is not None
    return {"toneladas_descargadas_en_turno": d.get("toneladas_descargadas_en_turno"),
            "toneladas_planificadas_en_turno": d.get("toneladas_planificadas_en_turno"),
            "ciclos_planificados_en_turno": d.get("ciclos_planificados_en_turno"),
            "corrida_valida": d.get("corrida_valida"),
            "motivo_fin_negociacion": d.get("motivo_fin_negociacion"),
            "plan_vacio": d.get("plan_vacio"),
            "solapes_total": solapes_total,
            "solapes_por_pala": por_pala,
            "palas_con_solapes": sorted(p for p, v in por_pala.items() if es_entero(v) and v > 0),
            "duracion_negociacion_inicial_ms": d.get("duracion_negociacion_inicial_ms"),
            "negociaciones_total": d.get("negociaciones_total"),
            "motivo_no_valida": MOTIVO_PLAN_VACIO if sin_carga else None,
            "valida_p1": d.get("corrida_valida") is True and sin_solapes and con_toneladas}


def motivo_invalidez(plan, descripcion):
    """Texto para cerrar un caso no valido: el motivo propio del plan (plan vacio) o la descripcion general."""
    return (plan or {}).get("motivo_no_valida") or descripcion


def comparar_planes(inicial, con_llm):
    """Compara dos datos_plan (o None). Devuelve
    {"comparable", "motivo_no_comparable", "toneladas_inicial", "toneladas_llm",
     "diferencia_toneladas", "diferencia_pct", "valida_inicial", "valida_llm", "solapes_inicial",
     "solapes_llm", "palas_con_solapes_inicial", "palas_con_solapes_llm"}.

    comparable = ambas validas (valida_p1) y con toneladas numericas. La diferencia se informa
    igual si hay toneladas, aunque alguna no sea valida (el analisis decide que hacer con ella)."""
    ini, llm = inicial or {}, con_llm or {}
    t_ini, t_llm = ini.get("toneladas_descargadas_en_turno"), llm.get("toneladas_descargadas_en_turno")
    numeros = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (t_ini, t_llm))
    motivos = []
    if inicial is None:
        motivos.append("la corrida inicial no dejo resumen_plan.json")
    elif not ini.get("valida_p1"):
        motivos.append("la corrida inicial no es valida")
    if con_llm is None:
        motivos.append("la corrida con el deadline del LLM no dejo resumen_plan.json")
    elif not llm.get("valida_p1"):
        motivos.append("la corrida con el deadline del LLM no es valida")
    if not numeros and not motivos:
        motivos.append("falta toneladas_descargadas_en_turno")
    dif = (t_llm - t_ini) if numeros else None
    return {"comparable": not motivos, "motivo_no_comparable": "; ".join(motivos) or None,
            "toneladas_inicial": t_ini, "toneladas_llm": t_llm, "diferencia_toneladas": dif,
            "diferencia_pct": round(100.0 * dif / t_ini, 3) if numeros and t_ini else None,
            "valida_inicial": ini.get("valida_p1") if inicial else None,
            "valida_llm": llm.get("valida_p1") if con_llm else None,
            "solapes_inicial": ini.get("solapes_total"), "solapes_llm": llm.get("solapes_total"),
            "palas_con_solapes_inicial": ini.get("palas_con_solapes"),
            "palas_con_solapes_llm": llm.get("palas_con_solapes")}


# ───────────────────────── corrida en vivo (P3) ─────────────────────────

PUERTOS_JADE = (1099, 7778)          # JICP (MainContainer.java:44) y HTTP-MTP (aparece en el log de JADE)
MARCA_CONFIG = "[ConfiguracionCorrida] etiqueta="
SUFIJOS_CRUDOS = ("negotiations.csv", "messages.csv", "schedules.csv")
DETENER = "detener"                  # lo que devuelve al_disparar para terminar la corrida


def prefijo_registros(escenario_archivo):
    """<prefijo> de los CSV en vivo: el .owl hasta el primer punto + "SinRL"
    (ParametrosConfiguracion.prefijoArchivos, con LEARNING_ENABLED = "false")."""
    nombre = Path(escenario_archivo).name
    return (nombre[:nombre.index(".")] if "." in nombre else nombre) + "SinRL"


def _numero(texto):
    try:
        return int(texto)
    except ValueError:
        v = float(texto)
        return int(v) if v.is_integer() else v


def leer_linea_configuracion(texto_log):
    """La linea [ConfiguracionCorrida] del log de Java -> dict, o None si no esta.

    {"linea", "etiqueta", "escenario", "deadline_ms", "tope_negociacion_min" (None = sin tope),
     "parametros": los nueve de resumen_logs.PARAMETROS_NEGOCIACION con "origen" (misma forma que
     resumen_logs.leer_configuracion()["parametros"]), "origen": el origen de todo lo que trae la linea}.
    Los numeros enteros que Java escribe como double (2.0) quedan como int, igual que en
    configuracion.json."""
    for linea in (texto_log or "").splitlines():
        i = linea.find(MARCA_CONFIG)
        if i < 0:
            continue
        resto = linea[i + len("[ConfiguracionCorrida] "):].strip()
        origen = {}
        m = re.search(r"\sorigen=\{(.*)\}\s*$", resto)
        if m:
            for par in m.group(1).split(","):
                if "=" in par:
                    k, v = par.split("=", 1)
                    origen[k.strip()] = v.strip()
            resto = resto[:m.start()]
        tope = None
        mt = re.search(r"tope_negociacion=(sin tope|(\S+) min)", resto)
        if mt:
            if mt.group(2) is not None:
                tope = _numero(mt.group(2))
            resto = resto[:mt.start()] + resto[mt.end():]
        valores = dict(re.findall(r"(\w+)=(\S+)", resto))
        try:
            params = {nombre: (_numero(valores[nombre]) if nombre in valores else None)
                      for nombre, _ in rl.PARAMETROS_NEGOCIACION}
            deadline = _numero(valores["deadline_ms"]) if "deadline_ms" in valores else None
        except ValueError:
            return None
        params["origen"] = {nombre: origen.get(nombre) for nombre, _ in rl.PARAMETROS_NEGOCIACION}
        return {"linea": linea[i:].strip(), "etiqueta": valores.get("etiqueta"), "escenario": valores.get("escenario"),
                "deadline_ms": deadline, "tope_negociacion_min": tope, "parametros": params, "origen": origen}
    return None


def verificar_log_configuracion(info, deadline_esperado, tope_esperado=None):
    """Como verificar_configuracion, pero con la linea [ConfiguracionCorrida] del log (corrida detenida).
    usar_plan_inicial_fijo no aparece en la linea: es la constante false de ParametrosSimulador.java:137."""
    base = {"fuente": "log", "usar_plan_inicial_fijo": None,
            "nota": "usar_plan_inicial_fijo no esta en el log (constante false en ParametrosSimulador.java:137)"}
    if info is None:
        base.update(ok=False, problemas=["el log no trae la linea [ConfiguracionCorrida]"], deadline_ms=None,
                    origen_deadline=None, tope_negociacion_min=None)
        return base
    problemas = []
    if info["deadline_ms"] != deadline_esperado:
        problemas.append("deadline_ms = %s, se esperaba %s" % (json.dumps(info["deadline_ms"]), deadline_esperado))
    if info["origen"].get("deadline_ms") != "propiedad":
        problemas.append("origen de deadline_ms = %s, se esperaba \"propiedad\"" % json.dumps(info["origen"].get("deadline_ms")))
    if info["tope_negociacion_min"] != tope_esperado:
        problemas.append("tope_negociacion = %s, se esperaba %s" % (json.dumps(info["tope_negociacion_min"]),
                                                                   json.dumps(tope_esperado)))
    if info["origen"].get("tope_negociacion_min") != "propiedad":
        problemas.append("origen de tope_negociacion_min = %s, se esperaba \"propiedad\""
                         % json.dumps(info["origen"].get("tope_negociacion_min")))
    base.update(ok=not problemas, problemas=problemas, deadline_ms=info["deadline_ms"],
                origen_deadline=info["origen"].get("deadline_ms"), tope_negociacion_min=info["tope_negociacion_min"])
    return base


def contar_escenario(ruta_owl):
    """{"palas", "camiones"} del .owl, contados como Java: palas = rdf:ID distintos de mine:Shovel
    (InicializadorSimulador.registrarPalas), camiones = elementos trans:Truck (MainContainer.java:122-123)."""
    doc = minidom.parse(str(ruta_owl))
    palas = {e.getAttribute("rdf:ID") for e in doc.getElementsByTagName("mine:Shovel")}
    return {"palas": len(palas), "camiones": len(doc.getElementsByTagName("trans:Truck"))}


def puertos_ocupados(puertos=PUERTOS_JADE):
    """Sockets TCP en LISTEN en esos puertos: [{"puerto", "pid", "direccion"}]. None si no se puede saber
    (sin psutil y sin netstat)."""
    try:
        import psutil
        ocupados = []
        for c in psutil.net_connections(kind="tcp"):
            if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port in puertos:
                ocupados.append({"puerto": c.laddr.port, "pid": c.pid, "direccion": c.laddr.ip})
        return sorted(ocupados, key=lambda x: (x["puerto"], str(x["direccion"])))
    except ImportError:
        pass
    except Exception:          # p. ej. AccessDenied en algunos sistemas: se intenta con netstat
        pass
    try:
        r = subprocess.run(["netstat", "-an"], capture_output=True, text=True, errors="replace", timeout=20,
                           **cl.SIN_VENTANA)
    except (OSError, subprocess.SubprocessError):
        return None
    ocupados = []
    for linea in r.stdout.splitlines():
        partes = linea.split()
        if len(partes) < 4 or not partes[0].upper().startswith("TCP") or "LISTEN" not in linea.upper():
            continue
        local = partes[1] if partes[0].upper() == "TCP" else partes[3]
        try:
            puerto = int(local.rsplit(":", 1)[1])
        except (IndexError, ValueError):
            continue
        if puerto in puertos:
            ocupados.append({"puerto": puerto, "pid": None, "direccion": local.rsplit(":", 1)[0]})
    return ocupados


def esperar_puertos_libres(puertos=PUERTOS_JADE, timeout_s=60.0, intervalo_s=0.5):
    """Espera hasta que ningun socket escuche en `puertos`. Devuelve
    {"puertos", "libres" (True / False / None = no se pudo saber), "ocupados", "espera_s"}."""
    t0 = time.time()
    while True:
        ocupados = puertos_ocupados(puertos)
        if ocupados is None or not ocupados or time.time() - t0 >= timeout_s:
            return {"puertos": list(puertos), "libres": None if ocupados is None else not ocupados,
                    "ocupados": ocupados or [], "espera_s": round(time.time() - t0, 2)}
        time.sleep(intervalo_s)


class LanzadorJadeVivo(LanzadorJade):
    """Lanza UNA corrida de JADE, la vigila en vivo y la puede detener (P3).

    No usa correr_lote.correr (que espera a que la corrida termine): arma el comando con
    correr_lote.validar_datos y correr_lote.comando, la lanza con subprocess (como correr_lote)
    y la termina con correr_lote.terminar. Repite de correr_lote solo el seguro contra corridas
    colgadas (tiempo_maximo_min) y Ctrl-C.

    Lectura en vivo (solo si se da n_disparo):
      - empieza cuando el log trae la linea [ConfiguracionCorrida] y, si <prefijo>negotiations.csv ya
        existia (es de la corrida anterior), la linea "[sim] borrado: <prefijo>negotiations.csv";
      - ademas ignora las negociaciones que empezaron antes del lanzamiento (seguro);
      - cuenta en el orden del archivo, solo la fase inicial (t_sim_ms = -1). Sin reloj: intervalo_s es
        solo la frecuencia de lectura.
    Al cerrar n_disparo negociaciones llama a al_disparar(negociaciones, disparo, contexto) con las primeras
    n_disparo. Si devuelve un entero k >= 1, lo vuelve a llamar al cerrar k mas, contadas desde las que ya vio
    (no desde las que cerraron mientras respondia), con todas las primeras n_disparo + k; y asi hasta que
    devuelva None (no llamar mas) o DETENER. Cada llamada queda en disparos ("disparo" = la primera).
    contexto = {"pid", "config_log", "t0_epoch_ms", "log", "viva" (funcion: la JVM sigue corriendo),
    "csv" (ruta del CSV crudo en vivo)}. Si devuelve DETENER, termina
    la JVM, espera los puertos y copia los CSV crudos a <dir_lote>/crudos_detenida/ (la corrida
    siguiente los borra al arrancar). Si no, la corrida sigue (P2 cambia el deadline en vivo).
    propiedades_extra: opciones -D que correr_lote no conoce (P2: -Dtds.archivoDeadline=<ruta>); se
    agregan al comando antes de -cp, sin tocar correr_lote.
    """

    def __init__(self, tiempo_maximo_min=cl.TIEMPO_MAXIMO_POR_DEFECTO_MIN, compilar=True, intervalo_s=1.0,
                 puertos=PUERTOS_JADE, espera_puertos_s=60.0):
        super().__init__(tiempo_maximo_min=tiempo_maximo_min, compilar=compilar)
        if intervalo_s <= 0:
            raise ValueError("intervalo_s debe ser > 0")
        self.intervalo_s = intervalo_s
        self.puertos = tuple(puertos)
        self.espera_puertos_s = espera_puertos_s

    def correr(self, nombre, escenario, parametros, dir_lote, tope_negociacion_min=None, n_disparo=None,
               al_disparar=None, al_lanzar=None, propiedades_extra=None):
        """Corre <nombre>_r01. al_lanzar(contexto) se llama una vez, apenas arranca la JVM (contexto =
        {"pid", "t0_epoch_ms"}); P3 lo usa para terminar trabajo pendiente fuera del tiempo descartado. Devuelve un dict con
        etiqueta, carpeta, estado, motivo, duracion_s, dir_lote, log, plan_vacio, codigo_salida,
        inicio_epoch_ms, fin_epoch_ms, config_log, disparo, disparos, detenida, negociaciones_al_detener,
        crudos_detenida, puertos_antes, puertos_despues, lectura (avisos y filas del lector).

        estado: OK / NO VALIDA (dejo resumen_plan.json), fallida, colgada, detenida (al_disparar pidio
        detenerla), interrumpida (Ctrl-C) o puertos_ocupados (no se lanzo: otro JADE escucha).
        ErrorLote si la configuracion es invalida, la compilacion falla o corridas/<etiqueta>/ ya existe."""
        if n_disparo is not None and (not es_entero(n_disparo) or n_disparo < 1):
            raise ValueError("n_disparo debe ser un entero >= 1")
        extra = list(propiedades_extra or [])
        if any(not isinstance(x, str) or not x.startswith("-D") or "=" not in x for x in extra):
            raise ValueError("propiedades_extra debe ser una lista de '-Dclave=valor'")
        datos = self.armar_lote(nombre, escenario, parametros, tope_negociacion_min)
        gen, corridas = cl.validar_datos(datos)
        c = corridas[0]
        et = c["etiqueta"]
        carpeta = carpeta_corrida(et)
        if carpeta.exists():
            raise ErrorLote("corridas/%s ya existe: P3 no retoma corridas (usa otro nombre)" % et)
        dir_lote = Path(dir_lote)
        dir_lote.mkdir(parents=True, exist_ok=True)
        escribir_json(dir_lote / "experimento.json", datos)
        archivo_log = open(dir_lote / "lote.log", "a", encoding="utf-8")

        def escribir(msg):
            archivo_log.write(msg + "\n")
            archivo_log.flush()

        try:
            if self.compilar and not self._compilado:
                cl.compilar(gen, escribir)
                self._compilado = True
            return self._correr(c, gen, et, carpeta, dir_lote, escribir, n_disparo, al_disparar,
                                tope_negociacion_min, al_lanzar, extra)
        finally:
            archivo_log.close()

    def _correr(self, c, gen, et, carpeta, dir_lote, escribir, n_disparo, al_disparar, tope, al_lanzar=None,
                extra=()):
        res = {"etiqueta": et, "carpeta": str(carpeta), "estado": None, "motivo": None, "duracion_s": None,
               "dir_lote": str(dir_lote), "log": None, "plan_vacio": False, "codigo_salida": None,
               "inicio_epoch_ms": None, "fin_epoch_ms": None, "config_log": None, "disparo": None, "disparos": [],
               "detenida": False, "negociaciones_al_detener": None, "crudos_detenida": None,
               "puertos_antes": None, "puertos_despues": None, "lectura": None,
               "tope_negociacion_min": tope}
        antes = puertos_ocupados(self.puertos)
        res["puertos_antes"] = {"puertos": list(self.puertos), "ocupados": antes}
        if antes:
            res.update(estado="puertos_ocupados",
                       motivo="otro proceso escucha en %s: no se lanza la corrida" % ", ".join(
                           "%s (pid %s)" % (o["puerto"], o["pid"]) for o in antes))
            escribir("%s: %s" % (et, res["motivo"]))
            escribir_json(dir_lote / "corrida.json", res)
            return res
        prefijo = prefijo_registros(c["escenario"])
        ruta_csv = Path(cl.REPO) / (prefijo + "negotiations.csv")
        existia = ruta_csv.exists()
        cmd = cl.comando(c, gen)
        if extra:
            i = cmd.index("-cp")
            cmd = cmd[:i] + list(extra) + cmd[i:]
        log = dir_lote / (et + ".log")
        res.update(log=log.name, comando=cmd, prefijo=prefijo, csv_previo_existia=existia)
        escribir("%s: corriendo (log: %s)" % (et, log))
        proximo = n_disparo                  # negociaciones cerradas de la siguiente llamada; None = no vigilar
        lector = None
        negs = []
        tmax = self.tiempo_maximo_min
        t0 = time.time()
        t0_ms = int(t0 * 1000)
        res["inicio_epoch_ms"] = t0_ms
        motivo_fin = None
        with open(log, "w", encoding="utf-8", errors="replace") as salida:
            proc = subprocess.Popen(cmd, cwd=str(cl.REPO), stdout=salida, stderr=subprocess.STDOUT, **cl.SIN_VENTANA)
            res["pid"] = proc.pid
            try:
                if al_lanzar is not None:
                    al_lanzar({"pid": proc.pid, "t0_epoch_ms": t0_ms})
                while proc.poll() is None:
                    if tmax is not None and time.time() - t0 > tmax * 60:
                        motivo_fin = "colgada"
                        cl.terminar(proc)
                        break
                    if proximo is not None:
                        if lector is None and self._log_listo(log, ruta_csv, prefijo, existia, t0):
                            lector = rl.LectorIncremental(str(ruta_csv))
                            res["lectura_desde_s"] = round(time.time() - t0, 2)
                        if lector is not None:
                            reinicios = lector.reinicios
                            nuevas = [x for x in lector.leer_nuevas() if x.inicio_ms >= t0_ms]
                            if lector.reinicios != reinicios:          # el archivo se achico: se empieza de nuevo
                                negs = []
                            negs.extend(nuevas)
                            if len(negs) >= proximo:
                                d = {"numero": len(res["disparos"]) + 1, "n_vistas": proximo,
                                     "fin_ultima_ms": negs[proximo - 1].fin_ms,
                                     "negociaciones_leidas": len(negs), "filas_leidas": lector.filas_leidas,
                                     "hora_deteccion_ms": int(time.time() * 1000),
                                     "segundos_desde_lanzamiento": round(time.time() - t0, 2)}
                                res["disparos"].append(d)
                                res["disparo"] = res["disparos"][0]
                                escribir("%s: disparo en la negociacion %d (leidas %d)" % (
                                    et, d["n_vistas"], d["negociaciones_leidas"]))
                                decision = None
                                if al_disparar is not None:
                                    contexto = {"pid": proc.pid, "t0_epoch_ms": t0_ms, "log": str(log),
                                                "viva": lambda: proc.poll() is None, "csv": str(ruta_csv),
                                                "config_log": leer_linea_configuracion(_leer_texto(log)),
                                                "ruta_mensajes": str(Path(cl.REPO) / (prefijo + "messages.csv"))}
                                    decision = al_disparar(list(negs[:d["n_vistas"]]), d, contexto)
                                d["decision"] = decision
                                if decision is not None and decision != DETENER and (
                                        not es_entero(decision) or decision < 1):
                                    raise ValueError("al_disparar devolvio %r: debe ser None, un entero >= 1 o %r"
                                                     % (decision, DETENER))
                                proximo = proximo + decision if es_entero(decision) else None
                                if decision == DETENER:
                                    if proc.poll() is None:
                                        res["detencion_epoch_ms"] = int(time.time() * 1000)
                                        cl.terminar(proc)
                                        motivo_fin = "detenida"
                                    else:
                                        motivo_fin = None       # termino sola mientras se decidia
                                    break
                    time.sleep(self.intervalo_s)
            except KeyboardInterrupt:
                cl.terminar(proc)
                motivo_fin = "interrumpida"
            except BaseException:
                cl.terminar(proc)        # p. ej. ErrorAPILLM (falla de la API de Gemini): no dejar la JVM viva
                raise
        fin = time.time()
        res.update(fin_epoch_ms=int(fin * 1000), duracion_s=round(fin - t0, 1), codigo_salida=proc.returncode)
        if lector is not None:
            res["lectura"] = {"filas_leidas": lector.filas_leidas, "filas_malas": lector.filas_malas,
                              "filas_filtradas": lector.filas_filtradas, "reinicios": lector.reinicios,
                              "avisos": list(lector.avisos), "negociaciones_vistas": len(negs)}
        res["puertos_despues"] = esperar_puertos_libres(self.puertos, self.espera_puertos_s)
        res["config_log"] = leer_linea_configuracion(_leer_texto(log))
        if motivo_fin in ("detenida", "interrumpida"):
            res["detenida"] = True
            try:
                todas = [x for x in rl.leer_negociaciones(str(ruta_csv)) if x.inicio_ms >= t0_ms]
                res["negociaciones_al_detener"] = len(todas)
            except (OSError, ValueError) as e:
                res["negociaciones_al_detener"] = None
                res["motivo"] = "no se pudo leer %s al detener: %r" % (ruta_csv.name, e)
            res["crudos_detenida"] = self._copiar_crudos(prefijo, dir_lote / "crudos_detenida")
            res["estado"] = motivo_fin
            res["motivo"] = res["motivo"] or ("detenida por el pipeline" if motivo_fin == "detenida"
                                              else "Ctrl-C: se termino la JVM")
        elif motivo_fin == "colgada":
            res.update(estado="colgada", motivo="supero %g min; el proceso se termino" % tmax)
        else:
            est, vacio = cl.estado_de(et)
            res["estado"] = est or "fallida"
            res["plan_vacio"] = vacio
            if est is None:
                res["motivo"] = ("el proceso termino (codigo %s) sin dejar resumen_plan.json; ver el log"
                                 % proc.returncode)
        escribir("%s: %s en %.1f min" % (et, res["estado"].upper(), (fin - t0) / 60))
        escribir_json(dir_lote / "corrida.json", res)
        return res

    @staticmethod
    def _log_listo(log, ruta_csv, prefijo, existia, t0):
        """Se puede empezar a leer: Java ya arranco (linea [ConfiguracionCorrida]) y el CSV en vivo ya no es
        el de la corrida anterior (Java lo borro, ya no existe, o se modifico despues del lanzamiento: si Java
        no pudo borrarlo, agrega filas al final y las viejas se descartan por su hora de inicio).
        Java no avisa si File.delete() devuelve false (InicializadorSimulador.java:49)."""
        texto = _leer_texto(log)
        if MARCA_CONFIG not in texto:
            return False
        if not existia or ("[sim] borrado: %snegotiations.csv" % prefijo) in texto:
            return True
        try:
            return os.path.getmtime(str(ruta_csv)) >= t0
        except OSError:
            return True             # ya no existe: Java lo borro

    @staticmethod
    def _copiar_crudos(prefijo, destino):
        destino.mkdir(parents=True, exist_ok=True)
        copiados = []
        for sufijo in SUFIJOS_CRUDOS:
            origen = Path(cl.REPO) / (prefijo + sufijo)
            if origen.is_file():
                shutil.copy2(str(origen), str(destino / origen.name))
                copiados.append(origen.name)
        return {"carpeta": str(destino), "archivos": copiados}


def _leer_texto(ruta):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""
