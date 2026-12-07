#!/usr/bin/env python3
"""Simulador de calibracion del disparador (pieza 2): reproduce corridas hechas y prueba una grilla de reglas.

Cada corrida se reproduce en el orden de su archivo, como si fuera en vivo:
las negociaciones de la fase inicial del CSV crudo
(registros_negociacion/<prefijo>negotiations.csv, mismo filtro que
EstadisticasPlanInicial) se entregan a la regla una por una. Como la regla se
evalua despues de cada negociacion (ver llm/disparador.py), el resultado es el
mismo que daria el monitor en vivo con cualquier intervalo de lectura.

Por cada combinacion de la grilla y cada escenario reporta:
  - en cuantas corridas se disparo;
  - en que momento: mediana, minimo y maximo en negociaciones vistas y, solo
    como informacion, en minutos calculados con las horas del propio registro
    (fin de la negociacion que disparo - inicio de la primera negociacion);
  - que fraccion de la negociacion se habia visto (negociaciones vistas / total).
Se considera el PRIMER disparo de cada corrida (con max_disparos > 1 se
informa ademas cuantos hubo).

Ademas reporta, por corrida, la FASE INICIAL de DISCONFIRM y de "llega al
deadline": total de eventos, negociacion en que ya ocurrio al menos el 90 % de
ellos y negociacion del ultimo evento (ver fase_inicial()).

GRILLA
  Lista de configuraciones de crear_regla (llm/disparador.py). Cada una puede
  traer la clave opcional "escenarios": lista de escenarios (pequeno, mediano,
  grande) a los que se aplica; sin esa clave se aplica a todos.

Salidas (en --salida):
  calibracion.csv          una fila por combinacion x escenario
  calibracion_detalle.csv  una fila por combinacion x corrida
  fase_inicial.csv         una fila por corrida
  calibracion_tabla.md     tablas resumen, una seccion por escenario
  grilla.json              la grilla usada (para reproducir)

Uso:
  python3 -m llm.calibrar_disparador --corridas <carpeta con base_*> --salida resultados_llm/calibracion
  opciones: --grilla grilla.json (defecto: grilla_por_defecto())  --patron 'base_*'
  (en Windows: python)
"""
import argparse
import csv
import glob
import json
import math
import os
import statistics
import sys
import time

from llm import disparador as dp
from llm import resumen_logs as rl

ESCENARIOS = {"datosShovelTrucksPequeno.owl": "pequeno", "datosShovelTrucksMediano.owl": "mediano",
              "datosShovelTrucksGrande_original.owl": "grande"}
ORDEN_ESCENARIOS = ("pequeno", "mediano", "grande")
CLAVE_ESCENARIOS = "escenarios"

# Grilla por escenario (decidida en la conversacion de trabajo; ver llm/BITACORA.md, E10 y E11).
VALORES_VENTANA = {"pequeno": (10, 20, 30), "mediano": (25, 50, 100, 150), "grande": (50, 100, 200, 300)}
CADA_N = {"pequeno": (10, 20, 30), "mediano": (50, 100, 150), "grande": (100, 200, 300)}
PAR_COMBINACION = {"pequeno": 20, "mediano": 50, "grande": 100}
UMBRALES = (("tasa_llega_deadline", (0.1, 0.2, 0.3, 0.5, 0.7)),
            ("tasa_disconfirm", (0.1, 0.2, 0.3, 0.5, 0.7)),
            ("tasa_sin_ganador", (0.5, 0.9)),
            ("tasa_cierre_deadline", (0.1, 0.2)))


def pares_ventana_calentamiento(valores):
    """Pares (ventana, calentamiento) con calentamiento >= ventana.

    Con la regla de ventana llena, un calentamiento menor que la ventana no cambia
    nada (la primera evaluacion es en la negociacion max(calentamiento, ventana)).
    """
    return [(v, c) for v in valores for c in valores if c >= v]


def grilla_por_defecto():
    """Grilla ajustada por escenario, para explorar DENTRO de la fase inicial.

    Por escenario (valores de ventana y calentamiento; solo pares con calentamiento >= ventana):
      pequeno 10, 20, 30            -> 6 pares    cada_n 10, 20, 30
      mediano 25, 50, 100, 150      -> 10 pares   cada_n 50, 100, 150
      grande  50, 100, 200, 300     -> 10 pares   cada_n 100, 200, 300
    En cada par: llega al deadline y DISCONFIRM con umbrales 0.1, 0.2, 0.3, 0.5 y 0.7;
    sin ganador con 0.5 y 0.9; cierre por deadline con 0.1 y 0.2.
    Dos combinaciones de llega al deadline con DISCONFIRM en el par (v, v) con
    v = 20 / 50 / 100: "o" con umbral 0.3 y "y" con umbral 0.2.
    Todas con max_disparos = 1 y espera = 0. Total: 89 + 145 + 145 = 379.
    """
    g = []
    for esc in ORDEN_ESCENARIOS:
        e = {CLAVE_ESCENARIOS: [esc]}
        for n in CADA_N[esc]:
            g.append(dict({"regla": "cada_n", "n": n, "calentamiento": 0}, **e))
        for regla, umbrales in UMBRALES:
            for v, c in pares_ventana_calentamiento(VALORES_VENTANA[esc]):
                for u in umbrales:
                    g.append(dict({"regla": regla, "ventana": v, "umbral": u, "calentamiento": c}, **e))
        v = PAR_COMBINACION[esc]
        for op, u in (("o", 0.3), ("y", 0.2)):
            g.append(dict({"regla": "combinacion", "operador": op, "calentamiento": v,
                           "reglas": [{"regla": "tasa_llega_deadline", "ventana": v, "umbral": u},
                                      {"regla": "tasa_disconfirm", "ventana": v, "umbral": u}]}, **e))
    for c in g:
        c.setdefault("max_disparos", 1)
        c.setdefault("espera", 0)
    return g


def separar_escenarios(config):
    """(configuracion de la regla sin la clave "escenarios", lista de escenarios o None = todos)."""
    c = dict(config)
    esc = c.pop(CLAVE_ESCENARIOS, None)
    if esc is not None and (not isinstance(esc, list) or not all(isinstance(x, str) for x in esc) or not esc):
        raise ValueError('"escenarios" debe ser una lista no vacia de nombres de escenario')
    return c, esc


def describir(config):
    """Texto corto de una configuracion (para la tabla)."""
    config, _ = separar_escenarios(config)
    r = config["regla"]
    corto = r.replace("tasa_", "")
    if r == "cada_n":
        base = "cada_n n=%d" % config["n"]
    elif r == "combinacion":
        partes = [describir(dict(x, calentamiento=0, max_disparos=1, espera=0)).split(" cal=")[0]
                  for x in config["reglas"]]
        base = (" Y " if config["operador"] == "y" else " O ").join("(%s)" % p for p in partes)
    else:
        base = "%s v=%d u=%g" % (corto, config["ventana"], config["umbral"])
    extra = " cal=%d" % config.get("calentamiento", 0)
    if config.get("max_disparos", 1) != 1:
        extra += " max=%s" % config.get("max_disparos")
    if config.get("espera", 0):
        extra += " espera=%d" % config["espera"]
    return base + extra


def cargar_corridas(carpeta, patron="base_*"):
    """[(etiqueta, escenario, deadline_ms, negociaciones)] de cada corrida con resumen_plan.json."""
    corridas = []
    for d in sorted(glob.glob(os.path.join(carpeta, patron))):
        if not os.path.isfile(os.path.join(d, "resumen_plan.json")):
            continue
        datos = rl.leer_corrida(d)
        cfg = datos["configuracion"]
        archivo = cfg["escenario"]["archivo"]
        corridas.append((os.path.basename(d), ESCENARIOS.get(archivo, archivo), cfg["deadline_ms"],
                         datos["negociaciones"]))
    return corridas


def _momentos(eventos):
    """(total, negociacion en que ya ocurrio al menos el 90 % de los eventos, negociacion del ultimo)."""
    pos = [i + 1 for i, e in enumerate(eventos) if e]
    if not pos:
        return 0, None, None
    return len(pos), pos[int(math.ceil(0.9 * len(pos))) - 1], pos[-1]


def fase_inicial(negs, deadline_ms, tolerancia_ms=rl.TOLERANCIA_MS):
    """Donde termina la fase de DISCONFIRM y de "llega al deadline" en una corrida.

    Para cada tipo de evento: total, negociacion (1 = la primera del archivo) en que
    ya ocurrio al menos el 90 % de los eventos (el evento numero ceil(0.9 * total)) y
    negociacion del ultimo evento. Mismas definiciones que el resumen.
    """
    disc = _momentos([n.motivo == rl.MOTIVO_DISCONFIRM for n in negs])
    llega = _momentos([n.duracion_ms >= deadline_ms - tolerancia_ms for n in negs])
    return {"negociaciones": len(negs),
            "disconfirm_total": disc[0], "disconfirm_90": disc[1], "disconfirm_ultimo": disc[2],
            "llega_total": llega[0], "llega_90": llega[1], "llega_ultimo": llega[2]}


def reproducir_corrida(config, deadline_ms, negs):
    """Disparos de la regla sobre una corrida, entregando las negociaciones una por una.

    Se deja de leer cuando la regla ya no puede dispararse (max_disparos alcanzado):
    eso no cambia ningun disparo.
    """
    config, _ = separar_escenarios(config)
    regla = dp.crear_regla(config, deadline_ms=deadline_ms)
    for n in negs:
        regla.actualizar((n,))
        if regla.max_disparos is not None and len(regla.disparos) >= regla.max_disparos:
            break
    return regla.disparos


def _resumen(valores, decimales):
    if not valores:
        return "", "", ""
    return (round(statistics.median(valores), decimales), round(min(valores), decimales),
            round(max(valores), decimales))


def _orden(escenario):
    return (ORDEN_ESCENARIOS.index(escenario) if escenario in ORDEN_ESCENARIOS else 9, escenario)


def calibrar(corridas, grilla):
    """Corre la grilla sobre las corridas. Devuelve (filas_detalle, filas_agregadas).

    Una combinacion con "escenarios" solo se aplica a las corridas de esos escenarios.
    """
    detalle, agregadas = [], []
    for i, config in enumerate(grilla, 1):
        rid = "R%03d" % i
        _, escenarios = separar_escenarios(config)
        texto = json.dumps(config, ensure_ascii=False, sort_keys=True)
        por_escenario = {}
        for etiqueta, escenario, deadline, negs in corridas:
            if escenarios is not None and escenario not in escenarios:
                continue
            disparos = reproducir_corrida(config, deadline, negs)
            fila = {"regla_id": rid, "descripcion": describir(config), "escenario": escenario,
                    "corrida": etiqueta, "negociaciones_total": len(negs), "disparos": len(disparos),
                    "primer_n_vistas": "", "primer_minutos": "", "primer_fraccion_vista": "",
                    "n_vistas_todos": ";".join(str(d["n_vistas"]) for d in disparos)}
            if disparos:
                d = disparos[0]
                inicio = min(x.inicio_ms for x in negs[:d["n_vistas"]])
                fila["primer_n_vistas"] = d["n_vistas"]
                fila["primer_minutos"] = round((d["fin_ultima_ms"] - inicio) / 60000.0, 2)
                fila["primer_fraccion_vista"] = round(d["n_vistas"] / float(len(negs)), 3)
            detalle.append(fila)
            por_escenario.setdefault(escenario, []).append(fila)
        for escenario in sorted(por_escenario, key=_orden):
            filas = por_escenario[escenario]
            con = [f for f in filas if f["disparos"]]
            n = _resumen([f["primer_n_vistas"] for f in con], 1)
            m = _resumen([f["primer_minutos"] for f in con], 2)
            fr = _resumen([f["primer_fraccion_vista"] for f in con], 3)
            agregadas.append({
                "regla_id": rid, "descripcion": describir(config), "configuracion": texto, "escenario": escenario,
                "corridas": len(filas), "corridas_con_disparo": len(con),
                "n_vistas_mediana": n[0], "n_vistas_min": n[1], "n_vistas_max": n[2],
                "minutos_mediana": m[0], "minutos_min": m[1], "minutos_max": m[2],
                "fraccion_vista_mediana": fr[0], "fraccion_vista_min": fr[1], "fraccion_vista_max": fr[2],
                "disparos_promedio": round(sum(f["disparos"] for f in filas) / float(len(filas)), 2),
            })
    return detalle, agregadas


def fases(corridas):
    """Filas de fase_inicial.csv: una por corrida."""
    filas = []
    for etiqueta, escenario, deadline, negs in sorted(corridas, key=lambda c: (_orden(c[1]), c[0])):
        f = {"corrida": etiqueta, "escenario": escenario, "deadline_ms": deadline}
        f.update(fase_inicial(negs, deadline))
        filas.append(f)
    return filas


COLUMNAS_AGREGADAS = ["regla_id", "descripcion", "configuracion", "escenario", "corridas", "corridas_con_disparo",
                      "n_vistas_mediana", "n_vistas_min", "n_vistas_max", "minutos_mediana", "minutos_min",
                      "minutos_max", "fraccion_vista_mediana", "fraccion_vista_min", "fraccion_vista_max",
                      "disparos_promedio"]
COLUMNAS_DETALLE = ["regla_id", "descripcion", "escenario", "corrida", "negociaciones_total", "disparos",
                    "primer_n_vistas", "primer_minutos", "primer_fraccion_vista", "n_vistas_todos"]
COLUMNAS_FASE = ["corrida", "escenario", "deadline_ms", "negociaciones", "disconfirm_total", "disconfirm_90",
                 "disconfirm_ultimo", "llega_total", "llega_90", "llega_ultimo"]

NOTAS_TABLA = """\
Notas:
- Se considera el PRIMER disparo de cada corrida. "n" = negociaciones vistas al
  dispararse: mediana y rango (min-max) entre las corridas que dispararon;
  "% vista" = fraccion de la negociacion vista (mediana). Los minutos estan en
  calibracion.csv, solo como informacion: se calculan con las horas del propio
  registro.
- Umbrales como fraccion; la regla se cumple con tasa > umbral (estricto) y solo
  con la ventana llena. "v" = ventana, "u" = umbral, "cal" = calentamiento; la
  primera evaluacion es en la negociacion max(cal, v).
- Llega al deadline: duracion >= deadline_ms - 10 ms.
- La tasa de DISCONFIRM incluye DISCONFIRM espurios del codigo original: el
  camion se compara consigo mismo o con CFPs que aun no proceso (H19 en
  HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md; cerca de la mitad en el escenario pequeno).
- Sin ganador incluye el barrido normal ("No hubieron propuestas").
- Fase inicial: "90 %" = negociacion en que ya ocurrio al menos el 90 % de los
  eventos de la corrida (el evento numero ceil(0.9 x total)); "ultimo" =
  negociacion del ultimo evento. La causa de que los eventos se concentren al
  comienzo NO esta verificada (ver llm/BITACORA.md, E7).
"""


def tabla_markdown(agregadas, corridas, filas_fase=None):
    escenarios = sorted({c[1] for c in corridas}, key=_orden)
    n_por_esc = {e: sum(1 for c in corridas if c[1] == e) for e in escenarios}
    lineas = ["# Calibracion del disparador", "",
              "Corridas: " + ", ".join("%s %d" % (e, n_por_esc[e]) for e in escenarios) + ".", "",
              NOTAS_TABLA]
    for e in escenarios:
        lineas += ["## %s" % e, ""]
        if filas_fase:
            lineas += ["Fase inicial por corrida:", "",
                       "| corrida | negociaciones | DISCONFIRM (total / 90 % / ultimo) | llega al deadline (total / 90 % / ultimo) |",
                       "|---|---|---|---|"]
            for f in filas_fase:
                if f["escenario"] == e:
                    lineas.append("| %s | %d | %s / %s / %s | %s / %s / %s |" % (
                        f["corrida"], f["negociaciones"], f["disconfirm_total"], f["disconfirm_90"] or "-",
                        f["disconfirm_ultimo"] or "-", f["llega_total"], f["llega_90"] or "-",
                        f["llega_ultimo"] or "-"))
            lineas.append("")
        lineas += ["| id | regla | corridas con disparo | n mediana (rango) | % vista (mediana) |",
                   "|---|---|---|---|---|"]
        for a in agregadas:
            if a["escenario"] != e:
                continue
            if a["corridas_con_disparo"]:
                n = "%g (%g-%g)" % (a["n_vistas_mediana"], a["n_vistas_min"], a["n_vistas_max"])
                pct = "%g %%" % round(100 * a["fraccion_vista_mediana"], 1)
            else:
                n, pct = "-", "-"
            lineas.append("| %s | %s | %d/%d | %s | %s |" % (a["regla_id"], a["descripcion"],
                                                             a["corridas_con_disparo"], a["corridas"], n, pct))
        lineas.append("")
    return "\n".join(lineas)


def escribir_csv(ruta, columnas, filas):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        w.writerows(filas)


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Calibra el disparador sobre corridas ya hechas.")
    p.add_argument("--corridas", required=True, help="carpeta con las corridas (subcarpetas con resumen_plan.json)")
    p.add_argument("--salida", required=True, help="carpeta donde escribir los resultados")
    p.add_argument("--grilla", help="archivo JSON con una lista de configuraciones (defecto: grilla_por_defecto)")
    p.add_argument("--patron", default="base_*", help="patron de las subcarpetas (defecto base_*)")
    a = p.parse_args(argv)
    if a.grilla:
        with open(a.grilla, encoding="utf-8") as f:
            grilla = json.load(f)
    else:
        grilla = grilla_por_defecto()
    for c in grilla:                                   # valida antes de leer las corridas
        dp.crear_regla(separar_escenarios(c)[0], deadline_ms=5000)
    t0 = time.perf_counter()
    corridas = cargar_corridas(a.corridas, a.patron)
    if not corridas:
        p.error("no hay corridas en %s con el patron %s" % (a.corridas, a.patron))
    detalle, agregadas = calibrar(corridas, grilla)
    filas_fase = fases(corridas)
    os.makedirs(a.salida, exist_ok=True)
    escribir_csv(os.path.join(a.salida, "calibracion.csv"), COLUMNAS_AGREGADAS, agregadas)
    escribir_csv(os.path.join(a.salida, "calibracion_detalle.csv"), COLUMNAS_DETALLE, detalle)
    escribir_csv(os.path.join(a.salida, "fase_inicial.csv"), COLUMNAS_FASE, filas_fase)
    with open(os.path.join(a.salida, "calibracion_tabla.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(tabla_markdown(agregadas, corridas, filas_fase))
    with open(os.path.join(a.salida, "grilla.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(grilla, f, ensure_ascii=False, indent=1)
    print("%d combinaciones x %d corridas en %.1f s -> %s" % (len(grilla), len(corridas),
                                                               time.perf_counter() - t0, a.salida))
    return 0


if __name__ == "__main__":
    sys.exit(main())
