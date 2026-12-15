"""Lote de la linea Gemini en la VM (bitacora llm/BITACORA_GEMINI.md, G0). PREPARADO, NO LANZADO.

Adaptado de llm/lotes/lote_p3.py (linea qwen3, E49-E50) con estas diferencias:
  - el LLM es Gemini en Vertex AI (proveedor "gemini", ADC, sin claves); antes de lanzar y antes de cada
    corrida se comprueba que el modelo responde (models.get, no consume tokens);
  - el plan (pasos) se lee de un JSON (ver plan_gemini_ejemplo.json); pasos "base", "P1", "P2" y "P3";
  - todas las condiciones, incluida la base sin LLM, se corren en la VM (regla de G0: no se mezclan con las
    del PC);
  - tope de gasto: si el costo estimado acumulado (llm_registro.json de los pasos de este lote) llega a
    "costo_maximo_usd", no empieza ninguna corrida mas.

Igual que lote_p3.py (regla de E44): mismo Java que base_p2 (src/ igual a 3fe90b9) y TODAS las corridas con
-Dtds.archivoDeadline (P2 pasa su archivo de cambio; base, P1 y P3 un archivo que nunca se escribe).

Despues de CADA corrida se revisa (revisar()): configuracion.json (tope null, plan fijo false, NINGUNO,
git_sucio false, git_commit = el del lote; deadline_cambios vacio salvo en P2) y el log ('[DeadlineEnVivo]
vigilando'; fuera de P2, sin lineas de cambio y el archivo vigilado sin crear). Una corrida DETENIDA de P3 se
revisa por su log y los puertos. Si algo no calza, una categoria de falla, el commit o el arbol cambian, o la
API de Gemini falla: DETENER y el lote no sigue (codigo != 0).

Pausa: crear corridas/_lote_gemini/PAUSAR (el caso en curso termina y no empieza otro).

Uso (en la VM, desde la raiz del repo; normalmente a traves de llm/lotes/lanzar_lote_vm.sh, que lo corre en
tmux bajo Xvfb y apaga la VM al terminar):
  python llm/lotes/lote_gemini.py <plan.json> --simular      comprueba todo y muestra los pasos, sin correr nada
  python llm/lotes/lote_gemini.py <plan.json>                lanza
  python llm/lotes/lote_gemini.py <plan.json> --desde <paso> retoma desde ese paso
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

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO))
from llm import cliente_llm as cll  # noqa: E402
from llm import pipeline_p1 as p1  # noqa: E402
from llm import pipeline_p2 as p2  # noqa: E402
from llm import pipeline_p3 as p3  # noqa: E402
from llm import pipelines as pl  # noqa: E402

AQUI = Path(__file__).resolve().parent
LOTE = REPO / "corridas" / "_lote_gemini"
PAUSAR = LOTE / "PAUSAR"
ARCHIVO_VIGILADO = LOTE / "deadline_en_vivo_NUNCA_SE_ESCRIBE.txt"     # base, P1 y P3
MODELO = "gemini-3.5-flash-lite"
COMMIT_JAVA_BASE_P2 = "3fe90b9"
ESPERADO_CFG = {"tope_negociacion_min": None, "usar_plan_inicial_fijo": False, "metodo_rescheduling": "NINGUNO",
                "git_sucio": False}
LLM_FIJO = {"proveedor": "gemini", "modelo": MODELO, "ubicacion": "global", "thinking_level": "minimal"}
MODULO = {"P1": p1, "P2": p2, "P3": p3}
N_ESPERADO = {"pequeno": 40, "mediano": 150}
FALLA = {"P1": {"inicial_fallida", "llm_fallida", "configuracion_no_verificada"},
         "P2": {"fallida", "cambio_no_confirmado", "configuracion_no_verificada", "puertos_ocupados", "interrumpido",
                "sin_disparo"},
         "P3": {"inicial_fallida", "reinicio_fallida", "configuracion_no_verificada", "puertos_ocupados",
                "interrumpido", "sin_disparo"}}
COLUMNAS_REGISTRO = ["paso", "pipeline", "escenario", "caso", "categoria", "llm_modelo", "llm_plantilla_version",
                     "semilla", "deadline_inicial_ms", "n_disparo", "llm_recomendacion", "llm_deadline_aplicado_ms",
                     "llm_uso_respaldo", "llm_motivo_respaldo", "llm_n_intentos", "llm_latencia_ms", "disparo_s",
                     "disparo_n_vistas", "cambio_confirmado", "hubo_reinicio", "descartado_s",
                     "descartado_hasta_relanzar_s", "descartado_negociaciones", "deadline_final_ms", "etiqueta",
                     "toneladas", "solapes", "valida", "caso_min", "carpeta_pipeline"]

estado = {"dir_pipeline": None, "fallo": None, "pausado": False, "hechos": [], "costo_maximo_usd": None}


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=str(REPO), capture_output=True, text=True).stdout.strip()


def log(msg):
    linea = "%s %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(linea, flush=True)
    with open(LOTE / "lote.log", "a", encoding="utf-8") as f:
        f.write(linea + "\n")


# ───────────────────────── plan ─────────────────────────

def leer_plan(ruta):
    """{"costo_maximo_usd": float, "pasos": [{"paso", "pipeline", "config"}]} -> (pasos, costo_maximo, errores).
    A los pasos con LLM se les fija LLM_FIJO (si el plan trae otro valor de esas claves, es un error)."""
    errores = []
    with open(ruta, encoding="utf-8") as f:
        plan = json.load(f)
    costo = plan.get("costo_maximo_usd")
    if isinstance(costo, bool) or not isinstance(costo, (int, float)) or costo <= 0:
        errores.append("'costo_maximo_usd' debe ser un numero > 0")
    pasos, vistos = [], set()
    for i, p in enumerate(plan.get("pasos") or []):
        pid, conf, nom = p.get("pipeline"), dict(p.get("config") or {}), p.get("paso")
        if not isinstance(nom, str) or not nom or nom in vistos:
            errores.append("paso %d: 'paso' debe ser un nombre unico" % (i + 1))
        vistos.add(nom)
        if pid == "base":
            for k in ("escenario", "repeticiones", "nombre"):
                if k not in conf:
                    errores.append("paso %s: falta '%s'" % (nom, k))
            conf.setdefault("deadline_ms", 5000)
        elif pid in MODULO:
            for k, v in LLM_FIJO.items():
                if k in conf and conf[k] != v:
                    errores.append("paso %s: '%s' = %r (en esta linea es %r)" % (nom, k, conf[k], v))
            conf.update(LLM_FIJO)
            conf.setdefault("proyecto_gcp", None)
            try:
                if pid == "P1":
                    p1.validar_config_p1(conf)
                elif pid == "P2":
                    p2.validar_config_p2(conf)
                else:
                    p3.validar_config_p3(conf)
            except ValueError as e:
                errores.append("paso %s: %s" % (nom, e))
        else:
            errores.append("paso %s: pipeline %r desconocido (base, P1, P2, P3)" % (nom, pid))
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
    """Suma de llm_costo_usd_estimado de los llm_registro.json de los pasos con LLM de este lote (USD)."""
    total = 0.0
    for paso, pid, d in estado["hechos"] + ([("?", "?", estado["dir_pipeline"])] if estado["dir_pipeline"] else []):
        reg = Path(d) / "llm_registro.json"
        if pid == "base" or not reg.exists():
            continue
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
            elif pid == "P3":
                fila.update(etiqueta=f.get("etiqueta_final"), toneladas=f.get("toneladas_final"),
                            solapes=f.get("solapes_final"), valida=f.get("valida_final"),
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


COLUMNAS_RESPALDO = ["paso", "pipeline", "caso", "disparo", "fecha_utc", "llm_modelo", "deadline_vigente_ms",
                     "deadline_aplicado_ms", "n_intentos", "rechazos_por_motivo", "motivo", "registro"]


def escribir_respaldos():
    """corridas/_lote_gemini/respaldos.csv: una fila por CADA uso del respaldo (los 3 intentos con respuesta
    invalida -> se mantiene el deadline vigente, igual que en qwen3), leida de los llm_registro.json. Devuelve
    las filas. Las fallas de la API no estan aqui: detienen el lote."""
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


def informar_respaldos(paso):
    filas = escribir_respaldos()
    propias = [f for f in filas if f["paso"] == paso]
    for f in propias:
        log("  RESPALDO en %s %s caso %s: deadline vigente %s ms se mantiene; %s"
            % (paso, f["pipeline"], f["caso"], f["deadline_vigente_ms"], f["motivo"]))
    log("PASO %s: %d uso(s) del respaldo; %d en todo el lote (respaldos.csv)" % (paso, len(propias), len(filas)))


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
        log("  corrida %s: %s en %.1f min; revision: %s" % (nombre, r.get("estado"), (time.time() - t0) / 60,
                                                          "OK" if not problemas else "; ".join(problemas)))
        if problemas:
            estado["fallo"] = "%s: %s" % (nombre, "; ".join(problemas))
            detener_pipeline("algo no calza en " + estado["fallo"])
        return r


TIEMPO_MAXIMO_BASE_MIN = 120      # el de base_p2 (corridas/_base_p2/lotes/*/experimento.json); es solo un seguro


def lanzador_para(pid, commit):
    m = MODULO.get(pid, p3)
    tmax = TIEMPO_MAXIMO_BASE_MIN if pid == "base" else m.DEFECTOS["tiempo_maximo_por_corrida_min"]
    return LanzadorRevisado(pid, commit, tiempo_maximo_min=tmax,
                            compilar=True, intervalo_s=p3.DEFECTOS["intervalo_lectura_s"],
                            espera_puertos_s=p3.DEFECTOS["espera_puertos_s"])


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
        r = lanzador.correr(nombre, esc, {"deadline_ms": conf["deadline_ms"]}, d / ("c%02d" % n),
                            tope_negociacion_min=None)
        r["deadline_pedido_ms"] = conf["deadline_ms"]
        pl.escribir_json(d / ("c%02d" % n) / "corrida.json", r)
        if estado["fallo"]:
            break
    return {"carpeta": str(d), "detenido": False}


def ejecutar(paso, pid, config, lanzador):
    avisar = lambda m: log("[%s] %s" % (pid, m))       # noqa: E731
    if pid == "base":
        return ejecutar_base(paso, config, lanzador)
    if pid == "P1":
        return p1.ejecutar_p1(dict(config), lanzador=lanzador, avisar=avisar)
    if pid == "P2":
        return p2.ejecutar_p2(dict(config), lanzador=lanzador, avisar=avisar)
    return p3.ejecutar_p3(dict(config), lanzador=lanzador, avisar=avisar)


def comprobar_previo():
    prob = []
    commit = git("rev-parse", "HEAD")
    if git("branch", "--show-current") != "llm-gemini":
        prob.append("la rama no es llm-gemini")
    if git("status", "--porcelain"):
        prob.append("el arbol tiene cambios sin commit")
    if git("diff", "--name-only", COMMIT_JAVA_BASE_P2, "HEAD", "--", "src"):
        prob.append("src/ difiere de %s (Java de base_p2)" % COMMIT_JAVA_BASE_P2)
    if (cll.TECHO_MS, cll.MINIMO_MS, cll.INTENTOS) != (15000, 2001, 3):
        prob.append("rango/intentos inesperados: [%s, %s], %s" % (cll.MINIMO_MS, cll.TECHO_MS, cll.INTENTOS))
    if p3.DEFECTOS["max_reinicios"] != 1:
        prob.append("max_reinicios de P3 = %s (se esperaba 1)" % p3.DEFECTOS["max_reinicios"])
    for esc, n in N_ESPERADO.items():
        if p3.N_POR_ESCENARIO.get(esc) != n or p2.N_POR_ESCENARIO.get(esc) != n:
            prob.append("N de %s distinto de %s" % (esc, n))
    version = cll.leer_version_plantilla(cll.PLANTILLA)
    if version != "v4":
        prob.append("plantilla vigente %s, no v4" % version)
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


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 1
    simular = "--simular" in sys.argv
    pasos, costo_max, prob = leer_plan(args[0])
    estado["costo_maximo_usd"] = costo_max
    ids = [p[0] for p in pasos]
    desde = sys.argv[sys.argv.index("--desde") + 1] if "--desde" in sys.argv else (ids[0] if ids else None)
    if desde not in ids:
        print("paso desconocido %s; pasos: %s" % (desde, ", ".join(map(str, ids))))
        return 1
    pasos = pasos[ids.index(desde):]
    LOTE.mkdir(parents=True, exist_ok=True)
    commit, prob2, version = comprobar_previo()
    prob += prob2
    if PAUSAR.exists():
        prob.append("existe %s" % PAUSAR)
    if simular:
        print("SIMULACION (no corre nada). Rama %s, commit %s, modelo %s, plantilla %s, tope de gasto USD %s."
              % (git("branch", "--show-current"), commit[:7], MODELO, version, costo_max))
        for paso, pid, conf in pasos:
            n = MODULO[pid].N_POR_ESCENARIO.get(conf["escenario"]) if pid in ("P2", "P3") else None
            print("  %-12s %-4s %-7s %d caso(s), nombre %-10s deadline %s%s" % (
                paso, pid, conf["escenario"], conf["repeticiones"], conf["nombre"],
                conf.get("deadline_ms", conf.get("deadline_inicial", 5000)), ", N = %d" % n if n else ""))
        print("Problemas previos: %s" % ("; ".join(prob) if prob else "ninguno"))
        return 0 if not prob else 4
    shutil.copy2(AQUI / "lote_gemini.py", LOTE / "lote_gemini.py")
    shutil.copy2(args[0], LOTE / "plan.json")
    if prob:
        log("NO SE LANZA: %s" % "; ".join(prob))
        return 4
    try:
        estado["hechos"] = [(x["paso"], x["pipeline"], x["carpeta"])
                            for x in json.loads((LOTE / "pasos_hechos.json").read_text("utf-8"))]
    except (OSError, ValueError, KeyError):
        estado["hechos"] = []
    log("LOTE GEMINI: rama %s, commit %s (src igual a %s); %s (global, thinking minimal); plantilla %s; "
        "tope de gasto USD %s; desde %s" % (git("branch", "--show-current"), commit[:7], COMMIT_JAVA_BASE_P2,
                                            MODELO, version, costo_max, desde))
    threading.Thread(target=vigilar_pausa, daemon=True).start()
    for paso, pid, conf in pasos:
        if PAUSAR.exists() or estado["pausado"]:
            log("LOTE EN PAUSA antes de %s. Para seguir: borrar PAUSAR y --desde %s" % (paso, paso))
            return 0
        log("PASO %s: %s %s" % (paso, pid, conf))
        estado["dir_pipeline"] = None
        try:
            res = ejecutar(paso, pid, conf, lanzador_para(pid, commit))
        except Exception as e:                              # noqa: BLE001  (incluye ErrorAPILLM de Gemini)
            if estado["dir_pipeline"] is not None:
                estado["hechos"].append((paso, pid, str(estado["dir_pipeline"])))
                estado["dir_pipeline"] = None
                guardar_hechos()
            escribir_registro()
            informar_respaldos(paso)
            log("PASO %s termino con error: %s\n%s" % (paso, e, traceback.format_exc()))
            log("LOTE DETENIDO en %s; gasto estimado USD %.4f" % (paso, costo_acumulado()))
            return 6
        estado["hechos"].append((paso, pid, res["carpeta"]))
        estado["dir_pipeline"] = None
        guardar_hechos()
        escribir_registro()
        informar_respaldos(paso)
        log("PASO %s terminado; gasto estimado acumulado USD %.4f" % (paso, costo_acumulado()))
        fallas = fallas_en(pid, res["carpeta"])
        if fallas and not estado["fallo"]:
            estado["fallo"] = "falla: " + "; ".join(fallas)
        if estado["fallo"]:
            log("LOTE DETENIDO despues de %s: %s" % (paso, estado["fallo"]))
            return 2
        if res.get("detenido"):
            log("LOTE EN PAUSA durante %s (detenido). Revisar que casos faltan antes de seguir." % paso)
            return 0
    log("LOTE COMPLETO; gasto estimado USD %.4f" % costo_acumulado())
    return 0


if __name__ == "__main__":
    sys.exit(main())
