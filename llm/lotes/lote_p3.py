"""Lote del 2026-12-13 (bitacora E49 y E50): A = P3 pequeno (5 casos); B = mediano intercalado, 5 rondas de
P1 -> P2 -> P3 (1 caso cada uno, nombre propio por ronda). B empieza apenas termina A.

Encargo del usuario (13-12):
  - P3: opcion A del disparador, N = 40 (pequeno) / 150 (mediano) (E29, defecto de pipeline_p3), maximo 1
    reinicio (E31), deadline inicial 5000, qwen3:4b-instruct-2507-q4_K_M, plantilla v4, T 0, semilla 42.
    Si el LLM devuelve el deadline vigente: sin reinicio (categoria sin_reinicio / sin_reinicio_respaldo).
  - Mediano: base de comparacion = base_p2 mediano (E46). P2 y P3 disparan en N = 150; P1 no usa N.
  - Mismo Java y misma propiedad de vigilancia que base_p2 (regla de E44): TODAS las corridas con
    -Dtds.archivoDeadline. P2 ya la pasa (su archivo de cambio). P1 y P3 NO la pasan por defecto
    (pipeline_p1 usa LanzadorJade; pipeline_p3.py:351 no pasa propiedades_extra): aqui se les entrega un
    lanzador (parametro 'lanzador', sin tocar los pipelines) que agrega
    -Dtds.archivoDeadline=<archivo que nunca se escribe>, igual que base_p2 y que P1 anoche (E47).
  - Registro del lote: por caso, modelo, version del prompt, temperatura, semilla, deadline recomendado y
    aplicado, disparo y, en P3, el tiempo descartado de LAS DOS formas (E32): hasta la detencion
    (descartado_s) y hasta el relanzamiento (descartado_hasta_relanzar_s). Cual se informa: lo decide el
    usuario al redactar.
  - Pausa: crear corridas/_lote_p3/PAUSAR. Se crea DETENER en el pipeline en curso: el caso en curso termina
    y no empieza otro paso. Nunca se corta un caso. Para seguir: python lote_p3.py --desde <paso>.
  - Si algo falla (categoria de falla, revision de una corrida, commit o arbol cambiados, Ollama caido):
    DETENER y el lote no sigue.

Despues de CADA corrida se revisa (revisar()):
  - corrida terminada (OK / NO VALIDA): configuracion.json (tope null, plan fijo false, NINGUNO, git_sucio
    false, git_commit = el del lote; deadline_cambios vacio en P1 y P3) y el log ('[DeadlineEnVivo]
    vigilando'; en P1 y P3, sin lineas de cambio y el archivo vigilado sin crear);
  - corrida DETENIDA de P3 (no deja configuracion.json): el log tiene '[DeadlineEnVivo] vigilando' y
    '[ConfiguracionCorrida]' con el deadline pedido y 'tope_negociacion=sin tope', sin lineas de cambio, y
    los puertos quedaron libres. (P3 ademas verifica esa linea por su cuenta: verificar_log_configuracion.)

Uso (desde la raiz del repo):
  python llm/lotes/lote_p3.py                 todo: A y despues B1..B5
  python llm/lotes/lote_p3.py --simular       muestra los pasos y comprueba lo previo, sin correr nada
  python llm/lotes/lote_p3.py --desde B2-P1   retoma desde ese paso (los nombres de cada paso son fijos)
Al lanzar se copia a corridas/_lote_p3/lote_p3.py junto con sus salidas (lote.log, registro_casos.csv,
pasos_hechos.json).
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

REPO = Path(r"C:\Users\Vito\Documents\TDS-MARL")
sys.path.insert(0, str(REPO))
from llm import cliente_llm as cll  # noqa: E402
from llm import comparar_modelos as cm  # noqa: E402
from llm import pipeline_p1 as p1  # noqa: E402
from llm import pipeline_p2 as p2  # noqa: E402
from llm import pipeline_p3 as p3  # noqa: E402
from llm import pipelines as pl  # noqa: E402

AQUI = Path(__file__).resolve().parent
LOTE = REPO / "corridas" / "_lote_p3"
PAUSAR = LOTE / "PAUSAR"
ARCHIVO_VIGILADO = LOTE / "deadline_en_vivo_NUNCA_SE_ESCRIBE.txt"     # P1 y P3
URL = "http://127.0.0.1:11434"
MODELO = "qwen3:4b-instruct-2507-q4_K_M"
COMMIT_JAVA_BASE_P2 = "3fe90b9"
ESPERADO_CFG = {"tope_negociacion_min": None, "usar_plan_inicial_fijo": False, "metodo_rescheduling": "NINGUNO",
                "git_sucio": False}
BASE = {"deadline_inicial": 5000}

# (id del paso, etapa, ronda, pipeline, config)
PASOS = [("A", "A", None, "P3", dict(BASE, escenario="pequeno", repeticiones=5, nombre="lote_peq"))]
for _r in range(1, 6):
    _nom = "med_r%02d" % _r
    PASOS += [("B%d-P1" % _r, "B", _r, "P1", dict(BASE, escenario="mediano", repeticiones=1, nombre=_nom)),
              ("B%d-P2" % _r, "B", _r, "P2", dict(BASE, escenario="mediano", repeticiones=1, nombre=_nom)),
              ("B%d-P3" % _r, "B", _r, "P3", dict(BASE, escenario="mediano", repeticiones=1, nombre=_nom))]
MODULO = {"P1": p1, "P2": p2, "P3": p3}
N_ESPERADO = {"pequeno": 40, "mediano": 150}

# Categorias que son una FALLA del montaje (no un resultado): detienen el lote.
FALLA = {"P1": {"inicial_fallida", "llm_fallida", "configuracion_no_verificada"},
         "P2": {"fallida", "cambio_no_confirmado", "configuracion_no_verificada", "puertos_ocupados", "interrumpido",
                "sin_disparo"},
         "P3": {"inicial_fallida", "reinicio_fallida", "configuracion_no_verificada", "puertos_ocupados",
                "interrumpido", "sin_disparo"}}
COLUMNAS_REGISTRO = ["paso", "etapa", "ronda", "pipeline", "escenario", "caso", "categoria", "llm_modelo",
                     "llm_plantilla_version", "temperatura", "semilla", "deadline_inicial_ms", "n_disparo",
                     "llm_recomendacion", "llm_deadline_aplicado_ms", "llm_uso_respaldo", "llm_motivo_respaldo",
                     "llm_n_intentos", "llm_latencia_ms", "disparo_s", "disparo_n_vistas", "cambio_confirmado",
                     "hubo_reinicio", "descartado_s", "descartado_hasta_relanzar_s", "descartado_negociaciones",
                     "deadline_final_ms", "etiqueta", "toneladas", "solapes", "valida", "caso_min",
                     "carpeta_pipeline"]

estado = {"dir_pipeline": None, "fallo": None, "pausado": False, "hechos": []}   # hechos: [(paso, carpeta)]


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=str(REPO), capture_output=True, text=True).stdout.strip()


def log(msg):
    linea = "%s %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(linea, flush=True)
    with open(LOTE / "lote.log", "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def casos_de(d):
    out = []
    for f in sorted(Path(d).glob("caso_c*/caso.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out


def pipeline_de(d):
    return {"_p1": "P1", "_p2": "P2", "_p3": "P3"}[Path(d).parent.name]


def escribir_registro():
    """corridas/_lote_p3/registro_casos.csv: una fila por caso de todos los pasos hechos (incluye los de una
    ejecucion anterior del lote, leidos de pasos_hechos.json)."""
    filas = []
    for paso, d in estado["hechos"]:
        d = Path(d)
        pid = pipeline_de(d)
        meta = next((x for x in PASOS if x[0] == paso), (paso, None, None, pid, {}))
        conf = {}
        try:
            conf = json.loads((d / ("%s_config.json" % pid.lower())).read_text(encoding="utf-8"))["config"]
        except (OSError, ValueError, KeyError):
            pass
        for c in casos_de(d):
            f = MODULO[pid].fila_caso(c)
            des = c.get("descartado") or {}
            fila = {"paso": paso, "etapa": meta[1], "ronda": meta[2], "pipeline": pid,
                    "escenario": meta[4].get("escenario"), "caso": f.get("caso"), "categoria": f.get("categoria"),
                    "llm_modelo": f.get("llm_modelo"), "llm_plantilla_version": f.get("llm_plantilla_version"),
                    "temperatura": conf.get("temperatura"), "semilla": conf.get("semilla"),
                    "deadline_inicial_ms": f.get("deadline_inicial_ms"), "n_disparo": f.get("n_disparo"),
                    "llm_recomendacion": f.get("llm_recomendacion"),
                    "llm_deadline_aplicado_ms": f.get("llm_deadline_aplicado_ms"),
                    "llm_uso_respaldo": f.get("llm_uso_respaldo"), "llm_motivo_respaldo": f.get("llm_motivo_respaldo"),
                    "llm_n_intentos": f.get("llm_n_intentos"), "llm_latencia_ms": f.get("llm_latencia_ms"),
                    "disparo_s": f.get("disparo_s"), "disparo_n_vistas": f.get("disparo_n_vistas"),
                    "cambio_confirmado": f.get("cambio_confirmado"), "carpeta_pipeline": "%s/%s" % (d.parent.name, d.name),
                    "caso_min": round(c["tiempos"]["caso_s"] / 60.0, 1) if (c.get("tiempos") or {}).get("caso_s") else None}
            if pid == "P1":
                fila.update(etiqueta=f.get("etiqueta_llm"), toneladas=f.get("toneladas_llm"),
                            solapes=f.get("solapes_llm"), valida=f.get("valida_llm"),
                            deadline_final_ms=f.get("llm_deadline_aplicado_ms"))
            elif pid == "P2":
                fila.update(etiqueta=f.get("etiqueta"), toneladas=f.get("toneladas"), solapes=f.get("solapes"),
                            valida=f.get("valida"), deadline_final_ms=f.get("deadline_final_ms"))
            else:
                fila.update(etiqueta=f.get("etiqueta_final"), toneladas=f.get("toneladas_final"),
                            solapes=f.get("solapes_final"), valida=f.get("valida_final"),
                            deadline_final_ms=f.get("deadline_final_ms"), hubo_reinicio=f.get("hubo_reinicio"),
                            descartado_s=des.get("segundos"),
                            descartado_hasta_relanzar_s=des.get("segundos_hasta_relanzar"),
                            descartado_negociaciones=des.get("negociaciones"))
            filas.append(fila)
    tmp = LOTE / "registro_casos.csv.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_REGISTRO)
        w.writeheader()
        for fila in filas:
            w.writerow({k: ("" if fila.get(k) is None else fila.get(k)) for k in COLUMNAS_REGISTRO})
    os.replace(tmp, LOTE / "registro_casos.csv")
    return filas


def linea_resumen(paso, pid, f):
    """Linea del log por caso. Usa f.get porque las filas de P1 y P2 no traen los campos propios de P3
    (hubo_reinicio, descartado_*); con f[...] el lote se cayo despues de B1-P1 (KeyError, 2026-12-13 17:11)."""
    g = f.get
    return ("  %s %s caso %s: %s; %s, prompt %s, T %s, semilla %s; recomendado %s, aplicado %s; disparo %s s "
            "(%s vistas); reinicio %s; descartado %s s hasta detener / %s s hasta relanzar (%s neg.); "
            "t %s; %s min" % (paso, pid, g("caso"), g("categoria"), g("llm_modelo"), g("llm_plantilla_version"),
                              g("temperatura"), g("semilla"), g("llm_recomendacion"),
                              g("llm_deadline_aplicado_ms"), g("disparo_s"), g("disparo_n_vistas"),
                              g("hubo_reinicio"), g("descartado_s"), g("descartado_hasta_relanzar_s"),
                              g("descartado_negociaciones"), g("toneladas"), g("caso_min")))


def guardar_hechos():
    pl.escribir_json(LOTE / "pasos_hechos.json", [{"paso": p, "carpeta": c} for p, c in estado["hechos"]])


def fallas_en(d):
    falla = FALLA[pipeline_de(d)]
    return ["caso %s: %s (%s)" % (c.get("caso"), c.get("categoria"), c.get("motivo") or c.get("motivo_exclusion"))
            for c in casos_de(d) if c.get("terminado") and c.get("categoria") in falla]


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
            detener_pipeline("pausa pedida por el usuario (corridas/_lote_p3/PAUSAR)")
        time.sleep(5)


def leer_log(r):
    if not r.get("log"):
        return ""
    try:
        return (Path(r["dir_lote"]) / r["log"]).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def revisar(r, commit, con_cambio_permitido, deadline):
    """Problemas de una corrida (vacia = todo calza). Ver el docstring del modulo."""
    texto = leer_log(r)
    p = []
    if "[DeadlineEnVivo] vigilando" not in texto:
        p.append("el log no dice '[DeadlineEnVivo] vigilando'")
    if not con_cambio_permitido:
        for otra in ("cambio aplicado", "sin cambio:", "valor invalido"):
            if "[DeadlineEnVivo] " + otra in texto:
                p.append("el log tiene '[DeadlineEnVivo] %s'" % otra)
        if ARCHIVO_VIGILADO.exists():
            p.append("el archivo vigilado de P1/P3 existe (no debia escribirse nunca)")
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


class LanzadorRevisado(pl.LanzadorJadeVivo):
    """LanzadorJadeVivo que comprueba antes y revisa despues de cada corrida. Con inyectar (P1 y P3) agrega
    -Dtds.archivoDeadline=ARCHIVO_VIGILADO (regla de E44). P2 pasa su propio archivo de cambio."""

    def __init__(self, pipeline, commit, **kw):
        super().__init__(**kw)
        self.pipeline = pipeline
        self.commit = commit

    def correr(self, nombre, escenario, parametros, dir_lote, tope_negociacion_min=None, n_disparo=None,
               al_disparar=None, al_lanzar=None, propiedades_extra=None):
        d = Path(dir_lote).parent.parent
        estado["dir_pipeline"] = d
        fallas = fallas_en(d)
        if fallas:
            estado["fallo"] = "caso con falla: " + "; ".join(fallas)
            detener_pipeline(estado["fallo"])
            raise pl.ErrorLote(estado["fallo"])
        try:
            _v, faltan = cm.verificar_ollama(URL, [MODELO])
        except Exception as e:                              # noqa: BLE001
            faltan = ["(Ollama no responde: %s)" % e]
        if faltan:
            estado["fallo"] = "Ollama en %s sin %s antes de %s" % (URL, faltan, nombre)
            detener_pipeline(estado["fallo"])
            raise pl.ErrorLote(estado["fallo"])
        if git("rev-parse", "HEAD") != self.commit or git("status", "--porcelain"):
            estado["fallo"] = "cambio el commit o hay cambios sin commit antes de %s" % nombre
            detener_pipeline(estado["fallo"])
            raise pl.ErrorLote(estado["fallo"])
        extra = list(propiedades_extra or [])
        inyectar = self.pipeline in ("P1", "P3")
        if inyectar:
            extra.append("-Dtds.archivoDeadline=%s" % ARCHIVO_VIGILADO.resolve())
        deadline = parametros.get("deadline_ms")
        log("  corrida %s (deadline %s ms%s) ..." % (nombre, deadline, ", N = %s" % n_disparo if n_disparo else ""))
        t0 = time.time()
        r = super().correr(nombre, escenario, parametros, dir_lote, tope_negociacion_min, n_disparo,
                           al_disparar, al_lanzar, extra)
        problemas = revisar(r, self.commit, con_cambio_permitido=not inyectar, deadline=deadline)
        log("  corrida %s: %s en %.1f min; revision: %s" % (nombre, r.get("estado"), (time.time() - t0) / 60,
                                                          "OK" if not problemas else "; ".join(problemas)))
        if problemas:
            estado["fallo"] = "%s: %s" % (nombre, "; ".join(problemas))
            detener_pipeline("algo no calza en " + estado["fallo"])
        return r


def lanzador_para(pid, commit):
    if pid == "P1":
        return LanzadorRevisado(pid, commit, tiempo_maximo_min=p1.DEFECTOS["tiempo_maximo_por_corrida_min"],
                                compilar=True, intervalo_s=1.0, espera_puertos_s=60)
    m = MODULO[pid]
    return LanzadorRevisado(pid, commit, tiempo_maximo_min=m.DEFECTOS["tiempo_maximo_por_corrida_min"], compilar=True,
                            intervalo_s=m.DEFECTOS["intervalo_lectura_s"], espera_puertos_s=m.DEFECTOS["espera_puertos_s"])


def ejecutar(pid, config, lanzador):
    avisar = lambda m: log("[%s] %s" % (pid, m))       # noqa: E731
    if pid == "P1":
        return p1.ejecutar_p1(dict(config), lanzador=lanzador, avisar=avisar)
    if pid == "P2":
        return p2.ejecutar_p2(dict(config), lanzador=lanzador, avisar=avisar)
    return p3.ejecutar_p3(dict(config), lanzador=lanzador, avisar=avisar)


def comprobar_previo():
    """Lo que debe calzar antes de lanzar. Devuelve (commit, version de Ollama, lista de problemas)."""
    prob = []
    commit = git("rev-parse", "HEAD")
    if git("status", "--porcelain"):
        prob.append("el arbol tiene cambios sin commit")
    if git("diff", "--name-only", COMMIT_JAVA_BASE_P2, "HEAD", "--", "src"):
        prob.append("src/ difiere de %s (Java de base_p2)" % COMMIT_JAVA_BASE_P2)
    for nom, m in MODULO.items():
        if m.DEFECTOS["url"] != URL:
            prob.append("url por defecto de %s = %s" % (nom, m.DEFECTOS["url"]))
    if (cll.TECHO_MS, cll.MINIMO_MS, cll.INTENTOS) != (15000, 2001, 3):
        prob.append("rango/intentos inesperados: [%s, %s], %s" % (cll.MINIMO_MS, cll.TECHO_MS, cll.INTENTOS))
    if p3.DEFECTOS["max_reinicios"] != 1:
        prob.append("max_reinicios de P3 = %s (se esperaba 1)" % p3.DEFECTOS["max_reinicios"])
    for esc, n in N_ESPERADO.items():
        if p3.N_POR_ESCENARIO.get(esc) != n or p2.N_POR_ESCENARIO.get(esc) != n:
            prob.append("N de %s: P2 %s, P3 %s (se esperaba %s)" % (esc, p2.N_POR_ESCENARIO.get(esc),
                                                                     p3.N_POR_ESCENARIO.get(esc), n))
    version = cll.leer_version_plantilla(cll.PLANTILLA)
    if version != "v4":
        prob.append("plantilla vigente %s, no v4" % version)
    v = None
    try:
        v, faltan = cm.verificar_ollama(URL, [MODELO])
        if faltan:
            prob.append("Ollama %s en %s sin %s" % (v, URL, faltan))
    except Exception as e:                                  # noqa: BLE001
        prob.append("Ollama no responde en %s: %s" % (URL, e))
    if ARCHIVO_VIGILADO.exists():
        prob.append("existe %s (no debe existir)" % ARCHIVO_VIGILADO)
    return commit, v, prob, version


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    simular = "--simular" in sys.argv
    desde = sys.argv[sys.argv.index("--desde") + 1] if "--desde" in sys.argv else PASOS[0][0]
    ids = [p[0] for p in PASOS]
    if desde not in ids:
        print("paso desconocido %s; pasos: %s" % (desde, ", ".join(ids)))
        return 1
    pasos = PASOS[ids.index(desde):]
    LOTE.mkdir(parents=True, exist_ok=True)
    if not simular:
        shutil.copy2(AQUI / "lote_p3.py", LOTE / "lote_p3.py")
    commit, v, prob, version = comprobar_previo()
    if PAUSAR.exists():
        prob.append("existe %s" % PAUSAR)
    if simular:
        print("SIMULACION (no corre nada). Commit %s, Ollama %s, plantilla %s." % (commit[:7], v, version))
        for paso, etapa, ronda, pid, conf in pasos:
            n = MODULO[pid].N_POR_ESCENARIO.get(conf["escenario"]) if pid != "P1" else None
            print("  %-6s %s %-7s %d caso(s), nombre %-8s deadline inicial %d%s%s" % (
                paso, pid, conf["escenario"], conf["repeticiones"], conf["nombre"], conf["deadline_inicial"],
                ", N = %d" % n if n else "", ", + -Dtds.archivoDeadline (lanzador del lote)" if pid != "P2"
                else ", -Dtds.archivoDeadline propio de P2"))
        print("Problemas previos: %s" % ("; ".join(prob) if prob else "ninguno"))
        return 0 if not prob else 4
    if prob:
        log("NO SE LANZA: %s" % "; ".join(prob))
        return 4
    try:
        estado["hechos"] = [(x["paso"], x["carpeta"]) for x in json.loads((LOTE / "pasos_hechos.json").read_text("utf-8"))]
    except (OSError, ValueError):
        estado["hechos"] = []
    log("LOTE P3: rama %s, commit %s (src igual a %s); Ollama %s en %s con %s; plantilla %s; desde %s"
        % (git("branch", "--show-current"), commit[:7], COMMIT_JAVA_BASE_P2, v, URL, MODELO, version, desde))
    threading.Thread(target=vigilar_pausa, daemon=True).start()
    for paso, etapa, ronda, pid, conf in pasos:
        if PAUSAR.exists() or estado["pausado"]:
            log("LOTE EN PAUSA antes de %s. Para seguir: borrar PAUSAR y python llm/lotes/lote_p3.py --desde %s" % (paso, paso))
            return 0
        log("PASO %s: %s %s" % (paso, pid, conf))
        estado["dir_pipeline"] = None
        try:
            res = ejecutar(pid, conf, lanzador_para(pid, commit))
        except Exception as e:                              # noqa: BLE001
            if estado["dir_pipeline"] is not None:
                estado["hechos"].append((paso, str(estado["dir_pipeline"])))
                guardar_hechos()
            escribir_registro()
            log("PASO %s termino con error: %s\n%s" % (paso, e, traceback.format_exc()))
            log("LOTE DETENIDO en %s" % paso)
            return 6
        estado["hechos"].append((paso, res["carpeta"]))
        guardar_hechos()
        for f in escribir_registro():
            if f["paso"] == paso:
                log(linea_resumen(paso, pid, f))
        fallas = fallas_en(res["carpeta"])
        if fallas and not estado["fallo"]:
            estado["fallo"] = "caso con falla: " + "; ".join(fallas)
        if estado["fallo"]:
            log("LOTE DETENIDO despues de %s: %s" % (paso, estado["fallo"]))
            return 2
        if res.get("detenido"):
            log("LOTE EN PAUSA durante %s (detenido). Revisar que casos faltan antes de seguir." % paso)
            return 0
    log("LOTE COMPLETO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
