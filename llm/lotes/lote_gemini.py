"""Lote de la linea Gemini en la VM (bitacora llm/BITACORA_GEMINI.md, G0-G2).

Adaptado de llm/lotes/lote_p3.py (linea qwen3, E49-E50) con estas diferencias:
  - el LLM es Gemini en Vertex AI (proveedor "gemini", ADC, sin claves); antes de lanzar y antes de cada
    corrida se comprueba que el modelo responde (models.get, no consume tokens);
  - el plan (pasos) se lee de un JSON (ver plan_lote_gemini.json); pasos "base", "P1", "P2" y "P3";
  - todas las condiciones, incluida la base sin LLM, se corren en la VM (regla de G0: no se mezclan con las
    del PC);
  - tope de gasto: si el costo estimado acumulado (todos los llm_registro.json del lote, incluidos los de casos
    descartados) llega a "costo_maximo_usd", no empieza ninguna corrida mas.

Igual que lote_p3.py (regla de E44): mismo Java que base_p2 (src/ igual a 3fe90b9) y TODAS las corridas con
-Dtds.archivoDeadline (P2 pasa su archivo de cambio; base, P1 y P3 un archivo que nunca se escribe). Seguro
contra corridas colgadas, POR CORRIDA (cada lanzamiento de Java; no por caso): 120 min en la base (el de
base_p2) y 360 min en P1, P2 y P3 (como en qwen3: con deadlines de hasta 15000 ms una corrida puede pasar de
120 min).

UN CASO POR PASO (G2): cada paso del plan tiene repeticiones = 1 y es la unidad de guardado y de reanudacion.

DOS VMs (G2): el lote real se reparte por rondas en plan_lote_gemini_vmA.json (tds-marl-vm, rondas 1-3) y
plan_lote_gemini_vmB.json (tds-marl-vm-b, rondas 4-5). La clave "vm" del plan dice en que VM debe correr (si el
hostname no coincide, no arranca); cada resultado (estado_lote, registro_casos) anota la VM. El tope de gasto
("costo_maximo_usd") es POR VM: cada lote suma solo los llm_registro.json de su propia carpeta. Al inicio de cada
lanzamiento (tambien al retomar) se guarda corridas/_lote_gemini/maquina_<fecha>_<vm>.txt (VM, HEAD, java -version,
lscpu, Python y sistema).

Despues de CADA corrida se revisa (revisar()): configuracion.json (tope null, plan fijo false, NINGUNO,
git_sucio false, git_commit = el del lote; deadline_cambios vacio salvo en P2) y el log ('[DeadlineEnVivo]
vigilando'; fuera de P2, sin lineas de cambio y el archivo vigilado sin crear). Ademas se anota su validez:
negociacion completa (motivo_fin_negociacion = negociacion_completa, corrida_valida), 0 solapes en cada
pala y toneladas_descargadas_en_turno > 0 (si es 0: "no valida: plan vacio").
Una corrida DETENIDA de P3 (la inicial, al reiniciar) se revisa por su log y los puertos.
Al terminar cada caso se revisa ademas la respuesta del LLM (P1-P3): al menos una llamada y cada deadline
aplicado entero en [1, 15000]. El uso del respaldo (3 intentos invalidos -> se mantiene el deadline
vigente o, si es menor que 2001, 5000; origen "respaldo, no LLM") NO es falla: se registra
(respaldos.csv y estado del lote).
Errores pasajeros de Gemini (429, 408, 5xx, tiempo agotado, conexion): el cliente (llm/cliente_llm.py) repite la
llamada hasta 3 veces con esperas de 5, 30 y 120 s; cada reintento queda en el llm_registro.json del caso, en
registro_casos.csv (llm_reintentos_api, llm_reintentos_api_espera_s; llm_latencia_ms los incluye) y en
reintentos_api.csv. Si el cuarto envio falla, o el error no es pasajero (401/403, 404 modelo inexistente, 400),
el lote se detiene (falla).

Resultado de cada caso (corridas/_lote_gemini/estado_lote.json y estado_lote.csv, escritos y sincronizados
al disco apenas termina el caso):
  ok          todo calza y todas las corridas son validas;
  no_valido   termino y todo calza, pero alguna corrida no es valida (negociacion incompleta o solapes):
              se anota y el lote SIGUE con el caso siguiente; nunca se repite (es un resultado, no una falla);
  falla       falla de infraestructura o de control: una corrida de Java se cayo o la corto el seguro de
              tiempo, la API de Gemini no respondio tras los reintentos, se llego al tope de gasto, o la
              revision no calza (commit/arbol cambiados, configuracion.json o log distintos de lo pedido) o el
              LLM no dio un deadline en [1, 15000]: el lote SE DETIENE; al retomar este caso se descarta y
              se repite completo.
Mientras un caso corre existe corridas/_lote_gemini/EN_CURSO.json; si el lote se corta (falla, reinicio de
Google, VM detenida), ese caso queda a medias.

Retomar (--retomar): se saltan los casos ok y no_valido; los restos de un caso a medias o con falla
(corridas/_lote_gemini/<paso>/ y corridas/<etiquetas del caso>/) se MUEVEN a
corridas/_lote_gemini/_descartados/<paso>_<fecha>/ (no se borran) y el caso se repite completo. Sin
--retomar, el lote no arranca si la carpeta ya tiene un lote empezado.

Pausa: crear corridas/_lote_gemini/PAUSAR (el caso en curso termina y no empieza otro).

Uso (en la VM, desde la raiz del repo; normalmente a traves de llm/lotes/lanzar_lote_vm.sh, que lo corre en
tmux bajo Xvfb y apaga la VM al terminar):
  python llm/lotes/lote_gemini.py <plan.json> --simular             comprueba todo y muestra los casos
  python llm/lotes/lote_gemini.py <plan.json>                       lanza (carpeta del lote sin empezar)
  python llm/lotes/lote_gemini.py <plan.json> --retomar             sigue desde el primer caso pendiente
  python llm/lotes/lote_gemini.py <plan.json> --retomar --simular   muestra que casos se saltan, cuales se
                                                                    descartan y desde donde sigue
  python llm/lotes/lote_gemini.py <plan.json> --listar-corridas     carpetas de corridas/ de los pasos del plan
                                                                    (las empaqueta cerrar_lote_vm.sh)
"""
import csv
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO))
from llm import cliente_llm as cll  # noqa: E402
from llm import pipeline_p1 as p1  # noqa: E402
from llm import pipeline_p1_umbral as pu  # noqa: E402
from llm import pipeline_p2 as p2  # noqa: E402
from llm import pipeline_p3 as p3  # noqa: E402
from llm import pipelines as pl  # noqa: E402

AQUI = Path(__file__).resolve().parent
LOTE = PAUSAR = ARCHIVO_VIGILADO = EN_CURSO = ESTADO_JSON = ESTADO_CSV = DESCARTADOS = None


def fijar_lote(carpeta):
    """Carpeta del lote y sus archivos (las pruebas la cambian a una temporal)."""
    global LOTE, PAUSAR, ARCHIVO_VIGILADO, EN_CURSO, ESTADO_JSON, ESTADO_CSV, DESCARTADOS
    LOTE = Path(carpeta)
    PAUSAR = LOTE / "PAUSAR"
    ARCHIVO_VIGILADO = LOTE / "deadline_en_vivo_NUNCA_SE_ESCRIBE.txt"     # base, P1 y P3
    EN_CURSO = LOTE / "EN_CURSO.json"
    ESTADO_JSON = LOTE / "estado_lote.json"
    ESTADO_CSV = LOTE / "estado_lote.csv"
    DESCARTADOS = LOTE / "_descartados"


fijar_lote(REPO / "corridas" / "_lote_gemini")
FABRICA_CLIENTE = None     # None = Gemini real (cliente_llm.cliente_gemini_de_config); las pruebas ponen uno falso
LANZADOR_EXTRA = {}        # opciones extra de LanzadorJadeVivo (las pruebas: puertos, compilar, intervalos)
PREFIJO = {"base": "gbase", "P1": "p1", "P2": "p2", "P3": "p3", "P1U": "p1u"}
RONDA = {}                 # paso -> ronda del plan (opcional; solo se anota)
PLAN_VM = {"vm": None}     # "vm" del plan: la VM en que debe correr (G2: el lote real se reparte en dos VMs)


def nombre_vm():
    """Nombre de la VM en que corre el lote: el hostname (en Compute Engine es el nombre de la instancia)."""
    return socket.gethostname().split(".")[0]
MODELO = "gemini-3.5-flash-lite"
RAMA_ESPERADA = "llm-fase2"   # Fase 3 (17-12): antes "llm-gemini" (G0-G4)
RAMAS_ESPERADAS = (RAMA_ESPERADA, "llm-umbral")   # llm-umbral (19-12): paso P1U, el LLM recomienda el umbral
COMMIT_JAVA_BASE_P2 = "3fe90b9"
ESPERADO_CFG = {"tope_negociacion_min": None, "usar_plan_inicial_fijo": False, "metodo_rescheduling": "NINGUNO",
                "git_sucio": False}
LLM_FIJO = {"proveedor": "gemini", "modelo": MODELO, "ubicacion": "global", "thinking_level": "minimal"}
MODULO = {"P1": p1, "P2": p2, "P3": p3, "P1U": pu}
N_ESPERADO = {"pequeno": 40, "mediano": 150, "grande": 400}
FALLA = {"P1": {"inicial_fallida", "llm_fallida", "configuracion_no_verificada"},
         "P2": {"fallida", "cambio_no_confirmado", "configuracion_no_verificada", "puertos_ocupados", "interrumpido",
                "sin_disparo"},
         "P3": {"inicial_fallida", "reinicio_fallida", "configuracion_no_verificada", "puertos_ocupados",
                "interrumpido", "sin_disparo"}}
FALLA["P1U"] = FALLA["P1"]
COLUMNAS_REGISTRO = ["paso", "vm", "pipeline", "escenario", "caso", "categoria", "llm_modelo", "llm_plantilla_version",
                     "semilla", "deadline_inicial_ms", "n_disparo", "llm_recomendacion", "llm_deadline_aplicado_ms",
                     "llm_origen_deadline", "llm_uso_respaldo", "llm_motivo_respaldo", "llm_n_intentos",
                     "llm_latencia_ms", "llm_reintentos_api", "llm_reintentos_api_espera_s", "disparo_s",
                     "disparo_n_vistas", "cambio_confirmado", "hubo_reinicio", "descartado_s",
                     "descartado_hasta_relanzar_s", "descartado_negociaciones", "deadline_final_ms", "etiqueta",
                     "toneladas", "solapes", "valida", "caso_min", "carpeta_pipeline", "umbral_final_ms"]

estado = {}


def reiniciar_estado():
    estado.clear()
    estado.update({"dir_pipeline": None, "fallo": None, "pausado": False, "hechos": [], "costo_maximo_usd": None,
                   "corridas_caso": []})


reiniciar_estado()


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=str(REPO), capture_output=True, text=True).stdout.strip()


def log(msg):
    linea = "%s %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(linea, flush=True)
    with open(LOTE / "lote.log", "a", encoding="utf-8") as f:
        f.write(linea + "\n")


# ───────────────────────── plan ─────────────────────────

def prefijo_caso(pid, conf):
    """Comienzo comun de las etiquetas de las corridas del caso (correr_lote agrega _r01; P1 _ini/_llm, P3
    _ini/_rei): gbase_|p1_|p2_|p3_<escenario>_<nombre>_c01."""
    corto = p3.nombre_escenario(pl.cl.resolver_escenario(conf["escenario"]))
    return "%s_%s_%s_c01" % (PREFIJO[pid], corto, conf["nombre"])


def leer_plan(ruta):
    """{"costo_maximo_usd": float, "pasos": [{"paso", "pipeline", "config"}]} -> (pasos, costo_maximo, errores).
    A los pasos con LLM se les fija LLM_FIJO (si el plan trae otro valor de esas claves, es un error)."""
    errores = []
    RONDA.clear()
    with open(ruta, encoding="utf-8") as f:
        plan = json.load(f)
    costo = plan.get("costo_maximo_usd")
    if isinstance(costo, bool) or not isinstance(costo, (int, float)) or costo <= 0:
        errores.append("'costo_maximo_usd' debe ser un numero > 0")
    PLAN_VM["vm"] = plan.get("vm")
    if PLAN_VM["vm"] is not None and (not isinstance(PLAN_VM["vm"], str) or not PLAN_VM["vm"].strip()):
        errores.append("'vm' debe ser el nombre de la VM (texto)")
    pasos, vistos, prefijos = [], set(), {}
    for i, p in enumerate(plan.get("pasos") or []):
        pid, conf, nom = p.get("pipeline"), dict(p.get("config") or {}), p.get("paso")
        if not isinstance(nom, str) or not nom or nom in vistos or "/" in nom or nom.startswith("_"):
            errores.append("paso %d: 'paso' debe ser un nombre unico (sin '/' ni '_' inicial)" % (i + 1))
        vistos.add(nom)
        if conf.get("repeticiones") != 1:
            errores.append("paso %s: 'repeticiones' debe ser 1 (un caso por paso: es la unidad de guardado y "
                           "reanudacion)" % nom)
        if "salida" in conf:
            errores.append("paso %s: 'salida' la fija el lote (corridas/_lote_gemini/<paso>/)" % nom)
        if "ronda" in p and (isinstance(p["ronda"], bool) or not isinstance(p["ronda"], int)):
            errores.append("paso %s: 'ronda' debe ser un entero" % nom)
        RONDA[nom] = p.get("ronda")
        if pid in PREFIJO and isinstance(conf.get("escenario"), str) and isinstance(conf.get("nombre"), str):
            try:
                pre = prefijo_caso(pid, conf)
                if pre in prefijos:
                    errores.append("pasos %s y %s: mismas etiquetas (%s_*): cambia 'nombre'"
                                   % (prefijos[pre], nom, pre))
                prefijos[pre] = nom
            except Exception as e:                          # noqa: BLE001
                errores.append("paso %s: escenario %r: %s" % (nom, conf.get("escenario"), e))
        if pid == "base":
            for k in ("escenario", "repeticiones", "nombre"):
                if k not in conf:
                    errores.append("paso %s: falta '%s'" % (nom, k))
            conf.setdefault("deadline_ms", 5000)
            u = conf.get("umbral_confirmacion_ms")
            if u is not None and (isinstance(u, bool) or not isinstance(u, int) or u < 0):
                errores.append("paso %s: 'umbral_confirmacion_ms' debe ser un entero >= 0" % nom)
        elif pid in MODULO:
            for k, v in LLM_FIJO.items():
                if k in conf and conf[k] != v:
                    errores.append("paso %s: '%s' = %r (en esta linea es %r)" % (nom, k, conf[k], v))
            conf.update(LLM_FIJO)
            conf.setdefault("proyecto_gcp", None)
            try:
                if pid == "P1":
                    p1.validar_config_p1(conf)
                elif pid == "P1U":
                    pu.validar_config(conf)
                elif pid == "P2":
                    p2.validar_config_p2(conf)
                else:
                    p3.validar_config_p3(conf)
            except ValueError as e:
                errores.append("paso %s: %s" % (nom, e))
        else:
            errores.append("paso %s: pipeline %r desconocido (base, P1, P2, P3, P1U)" % (nom, pid))
        pasos.append((nom, pid, conf))
    if not pasos:
        errores.append("el plan no tiene pasos")
    return pasos, costo, errores


# ───────────────────────── registro ─────────────────────────

def casos_de(d):
    out = []
    for f in sorted(Path(d).glob("caso_c*/caso.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out


def costo_acumulado():
    """Suma de llm_costo_usd_estimado de TODOS los llm_registro.json bajo la carpeta del lote, incluidos el caso
    en curso y los casos descartados (ese gasto tambien se pago) (USD)."""
    total = 0.0
    for reg in sorted(LOTE.rglob("llm_registro.json")):
        for ll in (pl.leer_json(reg) or {}).get("llamadas", []):
            v = ll.get("llm_costo_usd_estimado")
            total += v if isinstance(v, (int, float)) else 0.0
    return round(total, 6)


def escribir_registro():
    filas = []
    for paso, pid, d in estado["hechos"]:
        d = Path(d)
        if pid == "base":
            for c in sorted(d.glob("c*/corrida.json")):
                r = pl.leer_json(c) or {}
                dp = pl.datos_plan(r["carpeta"]) if r.get("carpeta") else None
                filas.append({"paso": paso, "pipeline": "base", "caso": c.parent.name, "categoria": r.get("estado"),
                              "deadline_inicial_ms": r.get("deadline_pedido_ms"),
                              "deadline_final_ms": r.get("deadline_pedido_ms"), "etiqueta": r.get("etiqueta"),
                              "toneladas": (dp or {}).get("toneladas_descargadas_en_turno"),
                              "solapes": (dp or {}).get("solapes_total"), "valida": (dp or {}).get("valida_p1"),
                              "caso_min": round(r["duracion_s"] / 60.0, 1) if r.get("duracion_s") else None,
                              "carpeta_pipeline": "%s/%s" % (d.parent.name, d.name)})
            continue
        for c in casos_de(d):
            f = MODULO[pid].fila_caso(c)
            des = c.get("descartado") or {}
            fila = {k: f.get(k) for k in COLUMNAS_REGISTRO if k in f}
            fila.update(paso=paso, pipeline=pid, carpeta_pipeline="%s/%s" % (d.parent.name, d.name),
                        caso_min=round(c["tiempos"]["caso_s"] / 60.0, 1) if (c.get("tiempos") or {}).get("caso_s")
                        else None)
            if pid == "P1":
                fila.update(etiqueta=f.get("etiqueta_llm"), toneladas=f.get("toneladas_llm"),
                            solapes=f.get("solapes_llm"), valida=f.get("valida_llm"),
                            deadline_final_ms=f.get("llm_deadline_aplicado_ms"))
            elif pid == "P1U":       # llm_* son del umbral; el deadline no cambia
                fila.update(etiqueta=f.get("etiqueta_llm"), toneladas=f.get("toneladas_llm"),
                            solapes=f.get("solapes_llm"), valida=f.get("valida_llm"),
                            deadline_inicial_ms=f.get("deadline_fijo_ms"), deadline_final_ms=f.get("deadline_fijo_ms"),
                            llm_deadline_aplicado_ms=None, llm_origen_deadline=None,
                            umbral_final_ms=f.get("llm_umbral_aplicado_ms"))
            elif pid == "P3":
                fila.update(etiqueta=f.get("etiqueta_final"), toneladas=f.get("toneladas_final"),
                            solapes=f.get("solapes_final"), valida=f.get("valida_final"),
                            descartado_s=des.get("segundos"),
                            descartado_hasta_relanzar_s=des.get("segundos_hasta_relanzar"),
                            descartado_negociaciones=des.get("negociaciones"))
            filas.append(fila)
    for fila in filas:
        fila["vm"] = nombre_vm()          # la carpeta del lote es de una sola VM
    tmp = LOTE / "registro_casos.csv.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_REGISTRO)
        w.writeheader()
        for fila in filas:
            w.writerow({k: ("" if fila.get(k) is None else fila.get(k)) for k in COLUMNAS_REGISTRO})
    os.replace(tmp, LOTE / "registro_casos.csv")
    return filas


COLUMNAS_RESPALDO = ["paso", "pipeline", "caso", "disparo", "fecha_utc", "llm_modelo", "deadline_vigente_ms",
                     "deadline_aplicado_ms", "origen_deadline", "n_intentos", "rechazos_por_motivo", "motivo", "registro"]


def escribir_respaldos():
    """corridas/_lote_gemini/respaldos.csv: una fila por CADA uso del respaldo (los 3 intentos con respuesta
    invalida -> se mantiene el deadline vigente o, si es menor que 2001, 5000), leida de los
    llm_registro.json. Devuelve las filas. Las fallas de la API no estan aqui: detienen el lote."""
    filas = []
    for paso, pid, d in estado["hechos"]:
        reg = Path(d) / "llm_registro.json"
        if pid == "base" or not reg.exists():
            continue
        for ll in (pl.leer_json(reg) or {}).get("llamadas", []):
            if not ll.get("llm_uso_respaldo"):
                continue
            ctx = ll.get("contexto") or {}
            filas.append({"paso": paso, "pipeline": pid, "caso": ctx.get("caso"), "disparo": ctx.get("disparo"),
                          "fecha_utc": ll.get("llm_fecha_utc"), "llm_modelo": ll.get("llm_modelo"),
                          "deadline_vigente_ms": ll.get("llm_deadline_actual_ms"),
                          "deadline_aplicado_ms": ll.get("llm_deadline_aplicado_ms"),
                          "origen_deadline": ll.get("llm_origen_deadline"),
                          "n_intentos": ll.get("llm_n_intentos"),
                          "rechazos_por_motivo": json.dumps(ll.get("llm_rechazos_por_motivo"), ensure_ascii=False),
                          "motivo": ll.get("llm_motivo_respaldo"), "registro": os.path.relpath(reg, REPO)})
    tmp = LOTE / "respaldos.csv.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_RESPALDO)
        w.writeheader()
        for fila in filas:
            w.writerow({k: ("" if fila.get(k) is None else fila.get(k)) for k in COLUMNAS_RESPALDO})
    os.replace(tmp, LOTE / "respaldos.csv")
    return filas


COLUMNAS_REINTENTOS_API = ["paso", "vm", "pipeline", "caso", "disparo", "fecha_utc", "intento", "reintento", "codigo",
                           "detalle", "envio_ms", "espera_s", "llm_latencia_ms", "llm_detenido", "registro"]


def escribir_reintentos_api():
    """corridas/_lote_gemini/reintentos_api.csv: una fila por CADA reintento ante un error pasajero de la API de
    Gemini (429, 408, 5xx, tiempo agotado, conexion), leida de los llm_registro.json de los pasos hechos.
    llm_latencia_ms es la de la llamada completa (incluye los envios fallidos y las esperas). Devuelve las filas."""
    filas = []
    for paso, pid, d in estado["hechos"]:
        reg = Path(d) / "llm_registro.json"
        if pid == "base" or not reg.exists():
            continue
        for ll in (pl.leer_json(reg) or {}).get("llamadas", []):
            ctx = ll.get("contexto") or {}
            for r in ll.get("llm_reintentos_api_detalle") or []:
                filas.append({"paso": paso, "vm": nombre_vm(), "pipeline": pid, "caso": ctx.get("caso"),
                              "disparo": ctx.get("disparo"), "fecha_utc": ll.get("llm_fecha_utc"),
                              "intento": r.get("intento"), "reintento": r.get("reintento"), "codigo": r.get("codigo"),
                              "detalle": r.get("detalle"), "envio_ms": r.get("envio_ms"),
                              "espera_s": r.get("espera_s"), "llm_latencia_ms": ll.get("llm_latencia_ms"),
                              "llm_detenido": bool(ll.get("llm_detenido")), "registro": os.path.relpath(reg, REPO)})
    tmp = LOTE / "reintentos_api.csv.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_REINTENTOS_API)
        w.writeheader()
        for fila in filas:
            w.writerow({k: ("" if fila.get(k) is None else fila.get(k)) for k in COLUMNAS_REINTENTOS_API})
    os.replace(tmp, LOTE / "reintentos_api.csv")
    return filas


def informar_respaldos(paso):
    filas = escribir_respaldos()
    propias = [f for f in filas if f["paso"] == paso]
    for f in propias:
        log("  RESPALDO en %s %s caso %s: deadline vigente %s ms, aplicado %s ms (%s); %s"
            % (paso, f["pipeline"], f["caso"], f["deadline_vigente_ms"], f["deadline_aplicado_ms"],
               f["origen_deadline"], f["motivo"]))
    log("PASO %s: %d uso(s) del respaldo; %d en todo el lote (respaldos.csv)" % (paso, len(propias), len(filas)))
    reint = escribir_reintentos_api()
    propios = [f for f in reint if f["paso"] == paso]
    for f in propios:
        log("  REINTENTO API en %s %s caso %s: %s, espera %s s (latencia total de la llamada %s ms)"
            % (paso, f["pipeline"], f["caso"], f["codigo"], f["espera_s"], f["llm_latencia_ms"]))
    log("PASO %s: %d reintento(s) ante errores pasajeros de Gemini; %d en todo el lote (reintentos_api.csv)"
        % (paso, len(propios), len(reint)))


def guardar_hechos():
    pl.escribir_json(LOTE / "pasos_hechos.json",
                     [{"paso": p, "pipeline": pid, "carpeta": c} for p, pid, c in estado["hechos"]])


def fallas_en(pid, d):
    if pid == "base":
        return ["%s: %s" % (c.parent.name, (pl.leer_json(c) or {}).get("estado"))
                for c in sorted(Path(d).glob("c*/corrida.json"))
                if (pl.leer_json(c) or {}).get("estado") not in pl.ESTADOS_CON_PLAN]
    return ["caso %s: %s (%s)" % (c.get("caso"), c.get("categoria"), c.get("motivo") or c.get("motivo_exclusion"))
            for c in casos_de(d) if c.get("terminado") and c.get("categoria") in FALLA[pid]]


def detener_pipeline(motivo):
    d = estado["dir_pipeline"]
    if d is not None and not (Path(d) / "DETENER").exists():
        Path(d).mkdir(parents=True, exist_ok=True)
        (Path(d) / "DETENER").write_text(motivo + "\n", encoding="utf-8")
        log("DETENER creado en %s (%s)" % (d, motivo))


def vigilar_pausa():
    while True:
        if PAUSAR.exists() and not estado["pausado"]:
            estado["pausado"] = True
            log("PAUSAR detectado: el caso en curso termina y no empieza otro.")
        if estado["pausado"]:
            detener_pipeline("pausa pedida (corridas/_lote_gemini/PAUSAR)")
        time.sleep(5)


# ───────────────────────── revision de cada corrida ─────────────────────────

def leer_log(r):
    if not r.get("log"):
        return ""
    try:
        return (Path(r["dir_lote"]) / r["log"]).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def revisar(r, commit, con_cambio_permitido, deadline):
    """Problemas de una corrida (vacia = todo calza). Igual que lote_p3.revisar."""
    texto = leer_log(r)
    p = []
    if "[DeadlineEnVivo] vigilando" not in texto:
        p.append("el log no dice '[DeadlineEnVivo] vigilando'")
    if not con_cambio_permitido:
        for otra in ("cambio aplicado", "sin cambio:", "valor invalido"):
            if "[DeadlineEnVivo] " + otra in texto:
                p.append("el log tiene '[DeadlineEnVivo] %s'" % otra)
        if ARCHIVO_VIGILADO.exists():
            p.append("el archivo vigilado existe (no debia escribirse nunca)")
    if r.get("estado") == "detenida":
        lineas = [x for x in texto.splitlines() if x.startswith("[ConfiguracionCorrida]")]
        if not lineas:
            p.append("corrida detenida sin linea [ConfiguracionCorrida] en el log")
        else:
            if " deadline_ms=%d " % deadline not in lineas[0] + " ":
                p.append("[ConfiguracionCorrida] sin deadline_ms=%d" % deadline)
            if "tope_negociacion=sin tope" not in lineas[0]:
                p.append("[ConfiguracionCorrida] sin 'tope_negociacion=sin tope'")
        if (r.get("puertos_despues") or {}).get("libres") is False:
            p.append("puertos ocupados despues de detener: %s" % r["puertos_despues"].get("ocupados"))
        return p
    if r.get("estado") not in pl.ESTADOS_CON_PLAN:
        return p + ["estado %s (%s)" % (r.get("estado"), r.get("motivo"))]
    try:
        cfg = json.loads((Path(r["carpeta"]) / "configuracion.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return p + ["no se pudo leer configuracion.json: %s" % e]
    for k, v in ESPERADO_CFG.items():
        if cfg.get(k, "FALTA") != v:
            p.append("configuracion.json %s = %r (se esperaba %r)" % (k, cfg.get(k, "FALTA"), v))
    if cfg.get("git_commit") != commit:
        p.append("git_commit %s (se esperaba %s)" % (cfg.get("git_commit"), commit))
    if not con_cambio_permitido and cfg.get("deadline_cambios"):
        p.append("deadline_cambios no vacio: %r" % cfg.get("deadline_cambios"))
    return p


def verificar_gemini():
    """None si el modelo responde (models.get, sin tokens); si no, el motivo."""
    try:
        cll.ClienteGemini(MODELO, medir_costo=False).info_modelo()
        return None
    except (cll.ErrorAPILLM, ValueError) as e:
        return str(e)


class LanzadorRevisado(pl.LanzadorJadeVivo):
    """LanzadorJadeVivo que comprueba antes (fallas, Gemini, commit, arbol, gasto) y revisa despues de cada
    corrida. Fuera de P2 agrega -Dtds.archivoDeadline=ARCHIVO_VIGILADO (regla de E44)."""

    def __init__(self, pipeline, commit, **kw):
        super().__init__(**kw)
        self.pipeline = pipeline
        self.commit = commit

    def _fallar(self, motivo):
        estado["fallo"] = motivo
        detener_pipeline(motivo)
        raise pl.ErrorLote(motivo)

    def correr(self, nombre, escenario, parametros, dir_lote, tope_negociacion_min=None, n_disparo=None,
               al_disparar=None, al_lanzar=None, propiedades_extra=None):
        d = Path(dir_lote).parent.parent if self.pipeline != "base" else Path(dir_lote).parent
        estado["dir_pipeline"] = d
        fallas = fallas_en(self.pipeline, d)
        if fallas:
            self._fallar("caso con falla: " + "; ".join(fallas))
        if self.pipeline != "base":
            motivo = verificar_gemini()
            if motivo:
                self._fallar("Gemini no responde antes de %s: %s" % (nombre, motivo))
        gasto = costo_acumulado()
        if gasto >= estado["costo_maximo_usd"]:
            self._fallar("costo estimado acumulado USD %.4f >= tope %.2f antes de %s"
                         % (gasto, estado["costo_maximo_usd"], nombre))
        if git("rev-parse", "HEAD") != self.commit or git("status", "--porcelain"):
            self._fallar("cambio el commit o hay cambios sin commit antes de %s" % nombre)
        extra = list(propiedades_extra or [])
        inyectar = self.pipeline != "P2"
        if inyectar:
            extra.append("-Dtds.archivoDeadline=%s" % ARCHIVO_VIGILADO.resolve())
        deadline = parametros.get("deadline_ms")
        log("  corrida %s (deadline %s ms%s); gasto acumulado USD %.4f ..."
            % (nombre, deadline, ", N = %s" % n_disparo if n_disparo else "", gasto))
        t0 = time.time()
        r = super().correr(nombre, escenario, parametros, dir_lote, tope_negociacion_min, n_disparo,
                           al_disparar, al_lanzar, extra)
        problemas = revisar(r, self.commit, con_cambio_permitido=not inyectar, deadline=deadline)
        validez = validez_corrida(r)
        estado["corridas_caso"].append(dict(validez, etiqueta=r.get("etiqueta"), estado=r.get("estado"),
                                            deadline_ms=deadline, problemas=problemas))
        log("  corrida %s: %s en %.1f min; revision: %s; validez: %s" % (
            nombre, r.get("estado"), (time.time() - t0) / 60, "OK" if not problemas else "; ".join(problemas),
            validez["texto"]))
        if problemas:
            estado["fallo"] = "%s: %s" % (nombre, "; ".join(problemas))
            detener_pipeline("algo no calza en " + estado["fallo"])
        return r


def validez_corrida(r):
    """{"valida": True/False/None, "texto"}: negociacion completa (corrida_valida y motivo
    negociacion_completa), 0 solapes en cada pala y toneladas > 0 (X8a). None: la corrida no dejo plan (fallida) o fue detenida
    (la inicial de P3 al reiniciar: no se evalua)."""
    if r.get("estado") == "detenida":
        return {"valida": None, "texto": "detenida (no se evalua)"}
    dp = pl.datos_plan(r["carpeta"]) if r.get("estado") in pl.ESTADOS_CON_PLAN and r.get("carpeta") else None
    if dp is None:
        return {"valida": None, "texto": "sin plan"}
    malo = []
    if dp.get("motivo_fin_negociacion") != "negociacion_completa":
        malo.append("negociacion %s" % dp.get("motivo_fin_negociacion"))
    if dp.get("corrida_valida") is not True:
        malo.append("corrida_valida %s" % dp.get("corrida_valida"))
    if not dp.get("valida_p1") and dp.get("palas_con_solapes"):
        malo.append("solapes en %s" % ", ".join(dp["palas_con_solapes"]))
    elif dp.get("solapes_total") != 0:
        malo.append("solapes_total %s" % dp.get("solapes_total"))
    t = dp.get("toneladas_descargadas_en_turno")
    if dp.get("motivo_no_valida"):
        malo.append("plan vacio (%s t descargadas en el turno)" % t)
    elif t is None:
        malo.append("falta toneladas_descargadas_en_turno")
    return {"valida": not malo, "texto": "valida (negociacion completa, 0 solapes por pala, toneladas > 0)" if not malo
            else "NO VALIDA: " + "; ".join(malo)}


TIEMPO_MAXIMO_BASE_MIN = 120   # base: el de base_p2 (corridas/_base_p2/lotes/*/experimento.json)
TIEMPO_MAXIMO_LLM_MIN = 360    # P1, P2 y P3: el de qwen3 (DEFECTOS de los pipelines); con 15000 ms puede pasar de 120
# Los dos son POR CORRIDA: LanzadorJadeVivo cuenta desde que lanza cada JVM y la termina (estado "colgada") si se
# pasa. No hay seguro por caso.


def tiempo_maximo(pid):
    return TIEMPO_MAXIMO_BASE_MIN if pid == "base" else TIEMPO_MAXIMO_LLM_MIN


def lanzador_para(pid, commit):
    kw = {"tiempo_maximo_min": tiempo_maximo(pid), "compilar": True,
          "intervalo_s": p3.DEFECTOS["intervalo_lectura_s"], "espera_puertos_s": p3.DEFECTOS["espera_puertos_s"]}
    kw.update(LANZADOR_EXTRA)
    return LanzadorRevisado(pid, commit, **kw)


def ejecutar_base(paso, conf, lanzador):
    """Corridas sin LLM (deadline fijo), una carpeta por repeticion: corridas/_lote_gemini/<paso>/cNN/."""
    esc = pl.cl.resolver_escenario(conf["escenario"])
    corto = p3.nombre_escenario(esc)
    d = LOTE / paso
    for n in range(1, conf["repeticiones"] + 1):
        if PAUSAR.exists() or estado["pausado"] or (d / "DETENER").exists():
            return {"carpeta": str(d), "detenido": True}
        nombre = "gbase_%s_%s_c%02d" % (corto, conf["nombre"], n)
        if pl.carpeta_corrida(nombre + "_r01").exists():
            log("  %s_r01 ya existe: se salta" % nombre)
            continue
        params = {"deadline_ms": conf["deadline_ms"]}
        if conf.get("umbral_confirmacion_ms") is not None:     # llm-umbral: sensibilidad sin LLM
            params["umbral_confirmacion_ms"] = conf["umbral_confirmacion_ms"]
        r = lanzador.correr(nombre, esc, params, d / ("c%02d" % n), tope_negociacion_min=None)
        r["deadline_pedido_ms"] = conf["deadline_ms"]
        if "umbral_confirmacion_ms" in params:
            r["umbral_pedido_ms"] = params["umbral_confirmacion_ms"]
            problemas = pu.verificar_umbral(r["carpeta"], params["umbral_confirmacion_ms"]) \
                if r.get("estado") in pl.ESTADOS_CON_PLAN else []
            r["verificacion_umbral"] = problemas
            if problemas:
                estado["fallo"] = "%s: %s" % (nombre, "; ".join(problemas))
                detener_pipeline("algo no calza en " + estado["fallo"])
        pl.escribir_json(d / ("c%02d" % n) / "corrida.json", r)
        if estado["fallo"]:
            break
    return {"carpeta": str(d), "detenido": False}


def ejecutar(paso, pid, config, lanzador):
    avisar = lambda m: log("[%s] %s" % (pid, m))       # noqa: E731
    if pid == "base":
        return ejecutar_base(paso, config, lanzador)
    conf = dict(config, salida=str(LOTE / paso), tiempo_maximo_por_corrida_min=tiempo_maximo(pid))
    funcion = {"P1": p1.ejecutar_p1, "P2": p2.ejecutar_p2, "P3": p3.ejecutar_p3, "P1U": pu.ejecutar_p1u}[pid]
    return funcion(conf, lanzador=lanzador, fabrica_cliente=FABRICA_CLIENTE, avisar=avisar)


# ───────────────────────── estado del lote y reanudacion (G2) ─────────────────────────

COLUMNAS_ESTADO = ["paso", "ronda", "vm", "pipeline", "escenario", "resultado", "valido", "inicio_utc", "fin_utc",
                   "caso_min", "deadline_recomendado_ms", "deadline_aplicado_ms", "uso_respaldo", "origen_deadline", "n_corridas_java",
                   "etiquetas", "categoria", "motivo", "carpeta"]
TERMINADOS = ("ok", "no_valido")          # al retomar, estos casos NO se repiten


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sincronizar():
    """Baja al disco de la VM lo escrito (si Google reinicia o se detiene la VM, no se pierde)."""
    if hasattr(os, "sync"):
        os.sync()


def leer_estado():
    e = pl.leer_json(ESTADO_JSON) or {}
    e.setdefault("casos", {})
    e.setdefault("historial", [])
    return e


def anotar_caso(reg):
    """estado_lote.json (ultimo resultado de cada paso + historial) y una fila en estado_lote.csv."""
    e = leer_estado()
    e["casos"][reg["paso"]] = reg
    e["historial"].append(reg)
    pl.escribir_json(ESTADO_JSON, e)
    nuevo = not ESTADO_CSV.exists()
    with open(ESTADO_CSV, "a", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_ESTADO, extrasaction="ignore")
        if nuevo:
            w.writeheader()
        w.writerow({k: ("" if reg.get(k) is None else reg.get(k)) for k in COLUMNAS_ESTADO})
        fh.flush()
        os.fsync(fh.fileno())
    sincronizar()


def restos_de(paso, pid, conf):
    """Lo que dejo un intento anterior del caso: su carpeta en el lote y sus corridas en corridas/."""
    out = [LOTE / paso] if (LOTE / paso).exists() else []
    return out + sorted((Path(pl.cl.REPO) / "corridas").glob(prefijo_caso(pid, conf) + "_*"))


def listar_corridas(ruta_plan):
    """--listar-corridas: imprime (relativas al repo, una por linea) las carpetas de corridas/ que son de los
    pasos del plan (corridas/<prefijo del caso>_*), para empaquetarlas al cerrar el lote (cerrar_lote_vm.sh).
    No incluye corridas/_lote_gemini/ (va aparte) ni lo que no sea del plan (p. ej. el piloto). Codigo 0, o 1
    si el plan no es valido."""
    pasos, _, prob = leer_plan(ruta_plan)
    if prob:
        print("\n".join(prob), file=sys.stderr)
        return 1
    raiz = Path(pl.cl.REPO)
    for paso, pid, conf in pasos:
        for d in sorted((raiz / "corridas").glob(prefijo_caso(pid, conf) + "_*")):
            print(d.relative_to(raiz).as_posix())
    return 0


def descartar(paso, pid, conf, motivo):
    """Mueve los restos del caso a _descartados/<paso>_<fecha>/ (no borra nada) y lo anota."""
    restos = restos_de(paso, pid, conf)
    if not restos:
        return None
    destino = DESCARTADOS / ("%s_%s" % (paso, pl.marca_fecha()))
    (destino / "corridas").mkdir(parents=True, exist_ok=True)
    for r in restos:
        shutil.move(str(r), str(destino / "lote" if r == LOTE / paso else destino / "corridas" / r.name))
    estado["hechos"] = [h for h in estado["hechos"] if h[0] != paso]
    guardar_hechos()
    log("CASO %s: DESCARTADO (%s); se repite completo. Restos movidos a %s: %s"
        % (paso, motivo, os.path.relpath(destino, REPO), ", ".join(r.name for r in restos)))
    anotar_caso({"paso": paso, "ronda": RONDA.get(paso), "vm": nombre_vm(), "pipeline": pid, "escenario": conf.get("escenario"),
                 "resultado": "descartado", "fin_utc": utc(), "motivo": motivo,
                 "carpeta": os.path.relpath(destino, REPO)})
    return destino


def resumen_llm(carpeta):
    """Llamadas al LLM del caso (llm_registro.json de su carpeta): recomendado, aplicado, respaldo y problemas."""
    llamadas = []
    for reg in sorted(Path(carpeta).rglob("llm_registro.json")) if carpeta else []:
        llamadas += (pl.leer_json(reg) or {}).get("llamadas", [])
    problemas = [] if llamadas else ["el LLM no respondio en este caso (sin llamadas registradas)"]
    for ll in llamadas:
        v = ll.get("llm_deadline_aplicado_ms")
        if ll.get("llm_parametro") == cll.CLAVE_UMBRAL:      # P1U: el campo guarda el umbral
            lo, hi, que = pu.MINIMO_UMBRAL_MS, pu.TECHO_UMBRAL_MS, "umbral"
        else:
            lo, hi, que = cll.MINIMO_MS, cll.TECHO_MS, "deadline"
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            problemas.append("%s aplicado %r fuera de [%d, %d]" % (que, v, lo, hi))
    junta = lambda k: "|".join("" if ll.get(k) is None else str(ll.get(k)) for ll in llamadas)   # noqa: E731
    return {"n": len(llamadas), "recomendado": junta("llm_recomendacion"), "aplicado": junta("llm_deadline_aplicado_ms"),
            "respaldo": junta("llm_uso_respaldo"), "origen": junta("llm_origen_deadline"),
            "problemas": problemas}


def carpeta_del_caso(paso, pid):
    """Carpeta del caso si el error llego antes de la primera corrida: la base usa <lote>/<paso>/; P1-P3, la
    carpeta que el pipeline creo dentro de <lote>/<paso>/."""
    d = LOTE / paso
    if not d.is_dir():
        return None
    if pid == "base":
        return d
    hijas = sorted(x for x in d.iterdir() if x.is_dir() and not x.name.startswith("c"))
    return hijas[0] if hijas else d


def cerrar_caso(paso, pid, conf, inicio, t0, carpeta, error=None):
    """Clasifica el caso (ok / no_valido / falla), lo anota en el estado y borra EN_CURSO."""
    corridas = estado["corridas_caso"]
    problemas = ["error: %s" % error] if error else []
    if estado["fallo"]:
        problemas.append(estado["fallo"])
    categoria = None
    if carpeta:
        if pid == "base":
            cs = [pl.leer_json(c) or {} for c in sorted(Path(carpeta).glob("c*/corrida.json"))]
            categoria = ",".join(str(c.get("estado")) for c in cs) or None
        else:
            casos = casos_de(carpeta)
            categoria = casos[0].get("categoria") if casos else None
            if not casos or not casos[0].get("terminado"):
                problemas.append("el caso no termino (caso.json sin terminar)")
        problemas += fallas_en(pid, carpeta)
    if not corridas:
        problemas.append("no corrio ninguna corrida de Java")
    llm = resumen_llm(carpeta) if pid != "base" else None
    if llm:
        problemas += llm["problemas"]
    no_valido = any(c["valida"] is False for c in corridas) or categoria in ("inicial_no_valida", "llm_no_valida",
                                                                              "no_valida")
    resultado = "falla" if problemas else ("no_valido" if no_valido else "ok")
    malas = ["%s: %s" % (c["etiqueta"], c["texto"]) for c in corridas if c["valida"] is False]
    reg = {"paso": paso, "ronda": RONDA.get(paso), "vm": nombre_vm(), "pipeline": pid, "escenario": conf.get("escenario"),
           "resultado": resultado, "valido": None if resultado == "falla" else not no_valido,
           "inicio_utc": inicio, "fin_utc": utc(), "caso_min": round((time.time() - t0) / 60.0, 1),
           "deadline_recomendado_ms": llm["recomendado"] if llm else None,
           "deadline_aplicado_ms": llm["aplicado"] if llm else conf.get("deadline_ms"),
           "uso_respaldo": llm["respaldo"] if llm else None,
           "origen_deadline": llm["origen"] if llm else None, "n_corridas_java": len(corridas),
           "etiquetas": "|".join(str(c["etiqueta"]) for c in corridas), "categoria": categoria,
           "motivo": "; ".join(problemas + malas) or None,
           "carpeta": os.path.relpath(carpeta, REPO) if carpeta else None}
    anotar_caso(reg)
    if EN_CURSO.exists():
        EN_CURSO.unlink()
    sincronizar()
    return reg


PLANTILLAS_ESPERADAS = ["final_sin_pista", "final_sin_pista_miradas", "final_sin_pista_primera"]


def comprobar_previo():
    prob = []
    commit = git("rev-parse", "HEAD")
    if git("branch", "--show-current") not in RAMAS_ESPERADAS:
        prob.append("la rama no es %s" % " ni ".join(RAMAS_ESPERADAS))
    if git("status", "--porcelain"):
        prob.append("el arbol tiene cambios sin commit")
    if git("diff", "--name-only", COMMIT_JAVA_BASE_P2, "HEAD", "--", "src"):
        prob.append("src/ difiere de %s (Java de base_p2)" % COMMIT_JAVA_BASE_P2)
    if (cll.TECHO_MS, cll.MINIMO_MS, cll.INTENTOS) != (15000, 1, 3):
        prob.append("rango/intentos inesperados: [%s, %s], %s" % (cll.MINIMO_MS, cll.TECHO_MS, cll.INTENTOS))
    if p3.DEFECTOS["max_reinicios"] != 1:
        prob.append("max_reinicios de P3 = %s (se esperaba 1)" % p3.DEFECTOS["max_reinicios"])
    for esc, n in N_ESPERADO.items():
        if p3.N_POR_ESCENARIO.get(esc) != n or p2.N_POR_ESCENARIO.get(esc) != n:
            prob.append("N de %s distinto de %s" % (esc, n))
    vigentes = [cll.leer_version_plantilla(x) for x in (cll.PLANTILLA_P1, cll.PLANTILLA_FASE2, cll.PLANTILLA_PRIMERA)]
    if vigentes != PLANTILLAS_ESPERADAS:
        prob.append("plantillas vigentes %s, no %s" % (vigentes, PLANTILLAS_ESPERADAS))
    version = "%s (P1), %s (P2 y P3) y %s (primera consulta)" % tuple(vigentes)
    v_umbral = cll.leer_version_plantilla(str(REPO / pu.PLANTILLA_UMBRAL))
    if v_umbral != "umbral_v1":
        prob.append("plantilla del umbral %s, no umbral_v1" % v_umbral)
    version += "; %s (P1U)" % v_umbral
    if not os.environ.get("GOOGLE_CLOUD_PROJECT"):
        prob.append("falta la variable GOOGLE_CLOUD_PROJECT")
    if not os.environ.get("DISPLAY"):
        prob.append("no hay DISPLAY (correr bajo xvfb-run)")
    try:
        import psutil  # noqa: F401
    except ImportError:
        prob.append("falta psutil (usar el Python de ~/venv-gemini: sin el no se revisan los puertos de JADE)")
    motivo = verificar_gemini()
    if motivo:
        prob.append("Gemini no responde: %s" % motivo)
    if ARCHIVO_VIGILADO.exists():
        prob.append("existe %s (no debe existir)" % ARCHIVO_VIGILADO)
    return commit, prob, version


def salida_de(cmd):
    """stdout+stderr de un comando, o el motivo si no se pudo correr."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return (r.stdout + r.stderr).strip() or "(sin salida, codigo %s)" % r.returncode
    except (OSError, subprocess.SubprocessError) as e:
        return "no disponible: %s" % e


def documentar_maquina(commit):
    """Al inicio de cada lanzamiento (tambien al retomar): corridas/_lote_gemini/maquina_<fecha>_<vm>.txt con la VM,
    el HEAD, la version de Java, lscpu, Python y el sistema. Devuelve la ruta."""
    ruta = LOTE / ("maquina_%s_%s.txt" % (pl.marca_fecha(), nombre_vm()))
    partes = [("fecha (UTC)", utc()), ("vm (hostname)", nombre_vm()), ("HEAD", commit),
              ("rama", git("branch", "--show-current")), ("java -version", salida_de(["java", "-version"])),
              ("python", sys.version.replace("\n", " ")), ("sistema", platform.platform()),
              ("lscpu", salida_de(["lscpu"]))]
    ruta.write_text("".join("== %s\n%s\n\n" % kv for kv in partes), encoding="utf-8")
    sincronizar()
    return ruta


def describir(conf, pid):
    if pid == "P1U":
        return "%-7s deadline fijo %s, umbral %s -> LLM, etiquetas %s_*" % (
            conf["escenario"], conf.get("deadline_fijo", pu.DEFECTOS["deadline_fijo"]),
            conf.get("umbral_inicial", pu.UMBRAL_CODIGO_MS), prefijo_caso(pid, conf))
    if pid == "base" and conf.get("umbral_confirmacion_ms") is not None:
        return "%-7s deadline %s, umbral %s (sin LLM), etiquetas %s_*" % (
            conf["escenario"], conf.get("deadline_ms"), conf["umbral_confirmacion_ms"], prefijo_caso(pid, conf))
    n = MODULO[pid].N_POR_ESCENARIO.get(conf["escenario"]) if pid in ("P2", "P3") else None
    n = conf.get("n_disparo", n)
    return "%-7s deadline %s%s, etiquetas %s_*" % (conf["escenario"], conf.get("deadline_ms", conf.get(
        "deadline_inicial", 5000)), ", N = %d" % n if n else "", prefijo_caso(pid, conf))


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:] if argv is None else list(argv)
    reiniciar_estado()
    RONDA.clear()
    args = [a for a in argv if not a.startswith("--")]
    desconocidas = [a for a in argv if a.startswith("--") and a not in ("--simular", "--retomar",
                                                                        "--listar-corridas")]
    if not args or desconocidas:
        print(__doc__)
        return 1
    if "--listar-corridas" in argv:
        return listar_corridas(args[0])
    simular, retomar = "--simular" in argv, "--retomar" in argv
    pasos, costo_max, prob = leer_plan(args[0])
    estado["costo_maximo_usd"] = costo_max
    LOTE.mkdir(parents=True, exist_ok=True)
    commit, prob2, version = comprobar_previo()
    prob += prob2
    if PAUSAR.exists():
        prob.append("existe %s (borrarlo para lanzar o retomar)" % PAUSAR)
    est = leer_estado()
    en_curso = pl.leer_json(EN_CURSO) if EN_CURSO.exists() else None
    empezado = bool(est["casos"]) or EN_CURSO.exists() or (LOTE / "pasos_hechos.json").exists()
    if empezado and not retomar:
        prob.append("la carpeta %s ya tiene un lote empezado (%d caso(s) anotados%s): para seguirlo, --retomar; "
                    "para uno nuevo, mover esa carpeta" % (os.path.relpath(LOTE, REPO), len(est["casos"]),
                                                          ", uno a medias" if en_curso else ""))
    if PLAN_VM["vm"] and PLAN_VM["vm"] != nombre_vm():
        prob.append("el plan es para la VM %s y esta maquina es %s" % (PLAN_VM["vm"], nombre_vm()))
    if retomar and (LOTE / "plan.json").exists():
        try:
            guardado = [x["paso"] for x in json.loads((LOTE / "plan.json").read_text("utf-8"))["pasos"]]
        except (OSError, ValueError, KeyError, TypeError):
            guardado = None
        if guardado != [p[0] for p in pasos]:
            prob.append("el plan no tiene los mismos pasos que el del lote empezado (%s)"
                        % os.path.relpath(LOTE / "plan.json", REPO))
    hechos = {p: r for p, r in est["casos"].items() if r.get("resultado") in TERMINADOS}
    pendientes = [x for x in pasos if x[0] not in hechos]
    if simular:
        print("SIMULACION (no corre nada). VM %s (plan: %s). Rama %s, commit %s, modelo %s, plantilla %s, tope de "
              "gasto USD %s (de esta VM)%s." % (nombre_vm(), PLAN_VM["vm"] or "cualquiera", git("branch", "--show-current"),
                                                commit[:7], MODELO, version, costo_max, "; RETOMAR" if retomar else ""))
        for i, (paso, pid, conf) in enumerate(pasos, 1):
            if paso in hechos:
                que = "HECHO (%s): se salta" % hechos[paso]["resultado"]
            else:
                restos = restos_de(paso, pid, conf) if "escenario" in conf else []
                que = "pendiente" + (": se DESCARTAN sus restos (%s) y se repite completo"
                                     % ", ".join(r.name for r in restos) if restos else "")
            print("  %2d %-14s %-4s %s  -> %s" % (i, paso, pid, describir(conf, pid), que))
        print("Casos hechos: %d de %d; %s" % (len(hechos), len(pasos), "sigue desde %s" % pendientes[0][0]
                                               if pendientes else "no queda ninguno"))
        if en_curso:
            print("Caso a medias (EN_CURSO.json): %s, empezado %s" % (en_curso.get("paso"), en_curso.get("inicio_utc")))
        print("Problemas previos: %s" % ("; ".join(prob) if prob else "ninguno"))
        return 0 if not prob else 4
    if prob:
        log("NO SE LANZA: %s" % "; ".join(prob))
        return 4
    shutil.copy2(AQUI / "lote_gemini.py", LOTE / "lote_gemini.py")
    if not (LOTE / "plan.json").exists():
        shutil.copy2(args[0], LOTE / "plan.json")
    try:
        estado["hechos"] = [(x["paso"], x["pipeline"], x["carpeta"])
                            for x in json.loads((LOTE / "pasos_hechos.json").read_text("utf-8"))
                            if x["paso"] in hechos]
    except (OSError, ValueError, KeyError):
        estado["hechos"] = []
    guardar_hechos()
    maquina = documentar_maquina(commit)
    log("LOTE GEMINI en la VM %s (maquina: %s): rama %s, commit %s (src igual a %s); %s (global, thinking minimal); "
        "plantilla %s; tope de gasto USD %s; %d caso(s) en el plan; %s" % (
            nombre_vm(), os.path.relpath(maquina, REPO), git("branch", "--show-current"), commit[:7], COMMIT_JAVA_BASE_P2, MODELO, version, costo_max, len(pasos),
            "RETOMA: %d hecho(s) se saltan, sigue desde %s" % (len(hechos), pendientes[0][0] if pendientes else "-")
            if retomar else "lote nuevo"))
    threading.Thread(target=vigilar_pausa, daemon=True).start()
    for paso, pid, conf in pendientes:
        if PAUSAR.exists() or estado["pausado"]:
            log("LOTE EN PAUSA antes de %s. Para seguir: borrar PAUSAR y lanzar con --retomar" % paso)
            return 0
        if restos_de(paso, pid, conf):
            motivo = ("quedo a medias (EN_CURSO.json, empezado %s)" % en_curso.get("inicio_utc")
                      if en_curso and en_curso.get("paso") == paso else
                      "intento anterior: %s" % (est["casos"].get(paso) or {}).get("resultado", "sin anotar"))
            descartar(paso, pid, conf, motivo)
        if EN_CURSO.exists():
            EN_CURSO.unlink()
        inicio, t0 = utc(), time.time()
        pl.escribir_json(EN_CURSO, {"paso": paso, "pipeline": pid, "inicio_utc": inicio, "pid": os.getpid(),
                                    "vm": nombre_vm()})
        sincronizar()
        estado.update(dir_pipeline=None, fallo=None, corridas_caso=[])
        log("CASO %s (ronda %s): %s %s" % (paso, RONDA.get(paso), pid, describir(conf, pid)))
        error, res = None, {}
        try:
            res = ejecutar(paso, pid, conf, lanzador_para(pid, commit))
            carpeta = res.get("carpeta")
        except Exception as e:                              # noqa: BLE001  (incluye ErrorAPILLM de Gemini)
            error = e
            log("CASO %s termino con error: %s\n%s" % (paso, e, traceback.format_exc()))
            carpeta = estado["dir_pipeline"] or carpeta_del_caso(paso, pid)
        estado["dir_pipeline"] = None
        if carpeta:
            estado["hechos"].append((paso, pid, str(carpeta)))
            guardar_hechos()
        escribir_registro()
        informar_respaldos(paso)
        reg = cerrar_caso(paso, pid, conf, inicio, t0, carpeta, error)
        log("CASO %s: %s en %.1f min; %d corrida(s) de Java; deadline recomendado %s, aplicado %s, respaldo %s%s; "
            "gasto estimado acumulado USD %.4f" % (
                paso, reg["resultado"].upper(), reg["caso_min"], reg["n_corridas_java"], reg["deadline_recomendado_ms"],
                reg["deadline_aplicado_ms"], reg["uso_respaldo"], "; " + reg["motivo"] if reg["motivo"] else "",
                costo_acumulado()))
        if reg["resultado"] == "falla":
            log("LOTE DETENIDO en %s (falla). Al retomar (--retomar) este caso se descarta y se repite." % paso)
            return 6 if error else 2
        if reg["resultado"] == "no_valido":
            log("CASO %s: tiene corridas NO VALIDAS; queda anotado (no se repite) y el lote sigue." % paso)
    log("LOTE COMPLETO; gasto estimado USD %.4f" % costo_acumulado())
    return 0


if __name__ == "__main__":
    sys.exit(main())
