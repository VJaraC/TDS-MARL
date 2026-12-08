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

Patron de un pipeline (para P2 y P3):
  validar_config_pX(datos) -> config completa (con defectos) o ValueError con TODOS los errores;
  ejecutar_pX(config, *, lanzador=None, fabrica_cliente=None, avisar=print) -> dict con el resumen;
  python -m llm.pipeline_pX ... (linea de comandos). interfaz_lotes.py podra llamar a ejecutar_pX
  sin cambiar el pipeline.

Una sola corrida a la vez (JADE usa el puerto 1099).
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import correr_lote as cl  # noqa: E402  (despues de ajustar sys.path)

ErrorLote = cl.ErrorLote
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

    valida_p1 = corrida_valida (negociacion completa) Y sin solapes (total y por pala)."""
    d = leer_json(Path(carpeta) / "resumen_plan.json")
    if d is None:
        return None
    por_pala = {p.get("pala"): p.get("solapes") for p in (d.get("palas") or []) if isinstance(p, dict)}
    solapes_total = d.get("solapes_total")
    suma_palas = sum(v for v in por_pala.values() if es_entero(v)) if por_pala else None
    sin_solapes = solapes_total == 0 and (suma_palas in (None, 0))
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
            "valida_p1": d.get("corrida_valida") is True and sin_solapes}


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
