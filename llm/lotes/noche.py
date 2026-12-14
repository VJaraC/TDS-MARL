"""Noche del 2026-12-13 (bitacora E47): P1 y despues P2, escenario pequeno, 5 casos cada uno, desde llm-p2.

Plan del usuario (13-12, 00:20):
  - P1: pequeno, 5 casos, deadline inicial 5000, qwen3:4b-instruct-2507-q4_K_M, plantilla v4 (la vigente).
  - P2: pequeno, 5 casos, deadline inicial 5000, N = 40 negociaciones cerradas (E29), validacion [2001, 15000],
    3 intentos, plantilla v4.
  - Mismo Java y misma propiedad de vigilancia que base_p2 (regla de E44): todas las corridas se lanzan con
    -Dtds.archivoDeadline. P2 ya lo hace (su archivo de cambio). P1 usa por defecto pipelines.LanzadorJade, que NO
    pasa esa propiedad: aqui se le entrega un lanzador (parametro 'lanzador' de ejecutar_p1, sin tocar
    pipeline_p1.py) que lanza con LanzadorJadeVivo y -Dtds.archivoDeadline=<archivo que nunca se escribe>, igual que
    base_p2.
  - Pausa: crear corridas/_noche/PAUSAR. Este script crea entonces DETENER en la carpeta del pipeline en curso:
    el caso en curso termina y no empieza otro; si P1 no habia terminado, P2 no empieza. Nunca se corta un caso.

Despues de CADA corrida se revisa configuracion.json y el log (git_sucio false, plan fijo false, NINGUNO, tope null,
'[DeadlineEnVivo] vigilando', mismo commit). Si algo no calza: DETENER en el pipeline en curso y no se sigue.

Uso: python noche.py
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
from llm import pipelines as pl  # noqa: E402

AQUI = Path(__file__).resolve().parent
NOCHE = REPO / "corridas" / "_noche"
PAUSAR = NOCHE / "PAUSAR"
ARCHIVO_P1 = NOCHE / "deadline_en_vivo_P1_NUNCA_SE_ESCRIBE.txt"
URL = "http://127.0.0.1:11434"
MODELO = "qwen3:4b-instruct-2507-q4_K_M"
COMMIT_JAVA_BASE_P2 = "3fe90b9"
CONFIG_P1 = {"escenario": "pequeno", "deadline_inicial": 5000, "repeticiones": 5, "nombre": "noche"}
CONFIG_P2 = {"escenario": "pequeno", "deadline_inicial": 5000, "n_disparo": 40, "repeticiones": 5, "nombre": "noche"}
ESPERADO_CFG = {"tope_negociacion_min": None, "usar_plan_inicial_fijo": False, "metodo_rescheduling": "NINGUNO",
                "git_sucio": False}

estado = {"dir_pipeline": None, "fallo": None, "pausado": False, "dirs": []}
# Categorias que son una FALLA del montaje (no un resultado): detienen la noche antes del caso siguiente.
FALLA_P1 = {"inicial_fallida", "llm_fallida", "configuracion_no_verificada"}
FALLA_P2 = {"fallida", "cambio_no_confirmado", "configuracion_no_verificada", "puertos_ocupados", "interrumpido",
            "sin_disparo"}
COLUMNAS_REGISTRO = ["pipeline", "caso", "categoria", "llm_modelo", "llm_plantilla_version", "temperatura", "semilla",
                     "deadline_inicial_ms", "llm_recomendacion", "llm_deadline_aplicado_ms", "llm_uso_respaldo",
                     "llm_motivo_respaldo", "llm_n_intentos", "disparo_s", "disparo_n_vistas", "cambio_confirmado",
                     "etiqueta", "toneladas", "solapes", "carpeta_pipeline"]


def casos_de(d):
    out = []
    for f in sorted(Path(d).glob("caso_c*/caso.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out


def escribir_registro():
    """corridas/_noche/registro_casos.csv: por caso, modelo, version del prompt, temperatura, semilla, deadline
    recomendado y aplicado y, en P2, el momento del disparo (segundos desde el lanzamiento y negociaciones vistas)."""
    filas = []
    for d in estado["dirs"]:
        d = Path(d)
        es_p1 = d.parent.name == "_p1"
        conf = {}
        try:
            conf = json.loads((d / ("p1_config.json" if es_p1 else "p2_config.json")).read_text(encoding="utf-8"))["config"]
        except (OSError, ValueError, KeyError):
            pass
        for c in casos_de(d):
            f = (p1 if es_p1 else p2).fila_caso(c)
            filas.append({
                "pipeline": "P1" if es_p1 else "P2", "caso": f.get("caso"), "categoria": f.get("categoria"),
                "llm_modelo": f.get("llm_modelo"), "llm_plantilla_version": f.get("llm_plantilla_version"),
                "temperatura": conf.get("temperatura"), "semilla": conf.get("semilla"),
                "deadline_inicial_ms": f.get("deadline_inicial_ms"), "llm_recomendacion": f.get("llm_recomendacion"),
                "llm_deadline_aplicado_ms": f.get("llm_deadline_aplicado_ms"), "llm_uso_respaldo": f.get("llm_uso_respaldo"),
                "llm_motivo_respaldo": f.get("llm_motivo_respaldo"), "llm_n_intentos": f.get("llm_n_intentos"),
                "disparo_s": f.get("disparo_s"), "disparo_n_vistas": f.get("disparo_n_vistas"),
                "cambio_confirmado": f.get("cambio_confirmado"),
                "etiqueta": f.get("etiqueta_llm") if es_p1 else f.get("etiqueta"),
                "toneladas": f.get("toneladas_llm") if es_p1 else f.get("toneladas"),
                "solapes": f.get("solapes_llm") if es_p1 else f.get("solapes"), "carpeta_pipeline": d.name})
    tmp = NOCHE / "registro_casos.csv.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_REGISTRO)
        w.writeheader()
        for fila in filas:
            w.writerow({k: ("" if v is None else v) for k, v in fila.items()})
    os.replace(tmp, NOCHE / "registro_casos.csv")
    return filas


def fallas_en(d):
    """Casos terminados del pipeline d con una categoria de falla."""
    falla = FALLA_P1 if Path(d).parent.name == "_p1" else FALLA_P2
    return ["caso %s: %s (%s)" % (c.get("caso"), c.get("categoria"), c.get("motivo") or c.get("motivo_exclusion"))
            for c in casos_de(d) if c.get("terminado") and c.get("categoria") in falla]


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=str(REPO), capture_output=True, text=True).stdout.strip()


def log(msg):
    linea = "%s %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(linea, flush=True)
    with open(NOCHE / "noche.log", "a", encoding="utf-8") as f:
        f.write(linea + "\n")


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
            detener_pipeline("pausa pedida por el usuario (corridas/_noche/PAUSAR)")
        time.sleep(5)


def revisar(r, commit, con_cambio_permitido):
    """Problemas de una corrida terminada (vacia = todo calza)."""
    p = []
    if r.get("estado") not in pl.ESTADOS_CON_PLAN:
        return ["estado %s (%s)" % (r.get("estado"), r.get("motivo"))]
    try:
        cfg = json.loads((Path(r["carpeta"]) / "configuracion.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return ["no se pudo leer configuracion.json: %s" % e]
    for k, v in ESPERADO_CFG.items():
        if cfg.get(k, "FALTA") != v:
            p.append("configuracion.json %s = %r (se esperaba %r)" % (k, cfg.get(k, "FALTA"), v))
    if cfg.get("git_commit") != commit:
        p.append("git_commit %s (se esperaba %s)" % (cfg.get("git_commit"), commit))
    if not con_cambio_permitido and cfg.get("deadline_cambios"):
        p.append("deadline_cambios no vacio en P1: %r" % cfg.get("deadline_cambios"))
    texto = ""
    if r.get("log"):
        try:
            texto = (Path(r["dir_lote"]) / r["log"]).read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    if "[DeadlineEnVivo] vigilando" not in texto:
        p.append("el log no dice '[DeadlineEnVivo] vigilando'")
    if not con_cambio_permitido:
        for otra in ("cambio aplicado", "sin cambio:", "valor invalido"):
            if "[DeadlineEnVivo] " + otra in texto:
                p.append("el log tiene '[DeadlineEnVivo] %s'" % otra)
    if not con_cambio_permitido and ARCHIVO_P1.exists():
        p.append("el archivo vigilado de P1 existe (no debia escribirse nunca)")
    return p


class LanzadorRevisado(pl.LanzadorJadeVivo):
    """LanzadorJadeVivo que revisa cada corrida al terminar. Para P1 (es_p1) agrega -Dtds.archivoDeadline y se
    comporta como LanzadorJade al retomar (carpeta ya existente con resumen_plan.json = retomada)."""

    def __init__(self, es_p1, commit, **kw):
        super().__init__(**kw)
        self.es_p1 = es_p1
        self.commit = commit

    def correr(self, nombre, escenario, parametros, dir_lote, tope_negociacion_min=None, n_disparo=None,
               al_disparar=None, al_lanzar=None, propiedades_extra=None):
        d = Path(dir_lote).parent.parent
        estado["dir_pipeline"] = d
        if str(d) not in estado["dirs"]:
            estado["dirs"].append(str(d))
        escribir_registro()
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
        extra = list(propiedades_extra or [])
        if self.es_p1:
            extra.append("-Dtds.archivoDeadline=%s" % ARCHIVO_P1.resolve())
            et = nombre + "_r01"
            if pl.carpeta_corrida(et).exists():          # retomar, como LanzadorJade
                est, plan_vacio = pl.cl.estado_de(et)
                log("  %s ya existia: se toma tal cual (estado %s)" % (et, est))
                return {"etiqueta": et, "carpeta": str(pl.carpeta_corrida(et)), "estado": est or "fallida",
                        "motivo": None if est else "carpeta a medias", "duracion_s": None, "retomada": True,
                        "dir_lote": str(dir_lote), "plan_vacio": plan_vacio}
        if git("rev-parse", "HEAD") != self.commit or git("status", "--porcelain"):
            estado["fallo"] = "cambio el commit o hay cambios sin commit antes de %s" % nombre
            detener_pipeline(estado["fallo"])
            raise pl.ErrorLote(estado["fallo"])
        log("  corrida %s (deadline %s ms) ..." % (nombre, parametros.get("deadline_ms")))
        t0 = time.time()
        r = super().correr(nombre, escenario, parametros, dir_lote, tope_negociacion_min, n_disparo,
                           al_disparar, al_lanzar, extra)
        r.setdefault("retomada", False)
        problemas = revisar(r, self.commit, con_cambio_permitido=not self.es_p1)
        log("  corrida %s: %s en %.1f min; revision: %s" % (nombre, r.get("estado"), (time.time() - t0) / 60,
                                                          "OK" if not problemas else "; ".join(problemas)))
        if problemas:
            estado["fallo"] = "%s: %s" % (nombre, "; ".join(problemas))
            detener_pipeline("algo no calza en " + estado["fallo"])
        return r


def resumen_casos(res, nombre):
    if res.get("carpeta") and res["carpeta"] not in estado["dirs"]:
        estado["dirs"].append(res["carpeta"])
    for f in escribir_registro():
        if f["pipeline"] == nombre:
            log("  %s caso %s: %s; %s, prompt %s, T %s, semilla %s; recomendado %s, aplicado %s%s"
                % (nombre, f["caso"], f["categoria"], f["llm_modelo"], f["llm_plantilla_version"], f["temperatura"],
                   f["semilla"], f["llm_recomendacion"], f["llm_deadline_aplicado_ms"],
                   "" if nombre == "P1" else "; disparo a los %s s (%s vistas)" % (f["disparo_s"], f["disparo_n_vistas"])))
    fallas = fallas_en(res["carpeta"]) if res.get("carpeta") else []
    if fallas and not estado["fallo"]:
        estado["fallo"] = "caso con falla: " + "; ".join(fallas)


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    NOCHE.mkdir(parents=True, exist_ok=True)
    shutil.copy2(AQUI / "noche.py", NOCHE / "noche.py")
    if PAUSAR.exists():
        log("Existe %s: no se lanza nada." % PAUSAR)
        return 3
    commit = git("rev-parse", "HEAD")
    if git("status", "--porcelain"):
        log("El arbol tiene cambios sin commit: no se lanza.")
        return 4
    if git("diff", "--name-only", COMMIT_JAVA_BASE_P2, "HEAD", "--", "src"):
        log("src/ difiere de %s (Java de base_p2): no se lanza." % COMMIT_JAVA_BASE_P2)
        return 4
    if p1.DEFECTOS["url"] != URL or p2.DEFECTOS["url"] != URL or cll.TECHO_MS != 15000 or cll.MINIMO_MS != 2001 \
            or cll.INTENTOS != 3:
        log("Defectos inesperados: url P1 %s, url P2 %s, rango [%s, %s], intentos %s"
            % (p1.DEFECTOS["url"], p2.DEFECTOS["url"], cll.MINIMO_MS, cll.TECHO_MS, cll.INTENTOS))
        return 4
    version = cll.leer_version_plantilla(cll.PLANTILLA)
    if version != "v4":
        log("La plantilla vigente es %s, no v4: no se lanza." % version)
        return 4
    v, faltan = cm.verificar_ollama(URL, [MODELO])
    if faltan:
        log("Ollama %s en %s no tiene %s: no se lanza." % (v, URL, MODELO))
        return 5
    log("NOCHE: rama %s, commit %s (src igual a %s); Ollama %s en %s con %s; plantilla %s"
        % (git("branch", "--show-current"), commit[:7], COMMIT_JAVA_BASE_P2, v, URL, MODELO, version))
    threading.Thread(target=vigilar_pausa, daemon=True).start()

    # ── P1 ──
    retomar_p1 = sys.argv[sys.argv.index("--retomar-p1") + 1] if "--retomar-p1" in sys.argv else None
    log("P1: %s" % (CONFIG_P1 if not retomar_p1 else "RETOMA de %s (configuracion guardada)" % retomar_p1))
    lz1 = LanzadorRevisado(True, commit, tiempo_maximo_min=p1.DEFECTOS["tiempo_maximo_por_corrida_min"], compilar=True,
                           intervalo_s=1.0, espera_puertos_s=60)
    try:
        if retomar_p1:
            r1 = p1.ejecutar_p1(None, retomar=retomar_p1, lanzador=lz1, avisar=lambda m: log("[P1] " + m))
        else:
            r1 = p1.ejecutar_p1(dict(CONFIG_P1), lanzador=lz1, avisar=lambda m: log("[P1] " + m))
        resumen_casos(r1, "P1")
    except Exception as e:                                  # noqa: BLE001
        log("P1 termino con error: %s\n%s" % (e, traceback.format_exc()))
        escribir_registro()
        log("NOCHE DETENIDA en P1")
        return 6
    if estado["fallo"]:
        log("NOCHE DETENIDA despues de P1: %s" % estado["fallo"])
        return 2
    if PAUSAR.exists() or r1.get("detenido"):
        log("NOCHE EN PAUSA despues de P1 (detenido = %s): P2 no empieza." % r1.get("detenido"))
        return 0
    estado["dir_pipeline"] = None

    # ── P2 ──
    log("P2: %s" % CONFIG_P2)
    lz2 = LanzadorRevisado(False, commit, tiempo_maximo_min=p2.DEFECTOS["tiempo_maximo_por_corrida_min"],
                           compilar=True, intervalo_s=p2.DEFECTOS["intervalo_lectura_s"],
                           espera_puertos_s=p2.DEFECTOS["espera_puertos_s"])
    try:
        r2 = p2.ejecutar_p2(dict(CONFIG_P2), lanzador=lz2, avisar=lambda m: log("[P2] " + m))
        resumen_casos(r2, "P2")
    except Exception as e:                                  # noqa: BLE001
        log("P2 termino con error: %s\n%s" % (e, traceback.format_exc()))
        escribir_registro()
        log("NOCHE DETENIDA en P2")
        return 7
    if estado["fallo"]:
        log("NOCHE DETENIDA en P2: %s" % estado["fallo"])
        return 2
    log("NOCHE COMPLETA" if not r2.get("detenido") else "NOCHE EN PAUSA durante P2 (detenido)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
