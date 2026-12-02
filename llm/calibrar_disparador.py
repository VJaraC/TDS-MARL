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

Salidas (en --salida):
  calibracion.csv          una fila por combinacion x escenario
  calibracion_detalle.csv  una fila por combinacion x corrida
  calibracion_tabla.md     tabla resumen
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
import os
import statistics
import sys
import time

from llm import disparador as dp
from llm import resumen_logs as rl

ESCENARIOS = {"datosShovelTrucksPequeno.owl": "pequeno", "datosShovelTrucksMediano.owl": "mediano",
              "datosShovelTrucksGrande_original.owl": "grande"}
ORDEN_ESCENARIOS = ("pequeno", "mediano", "grande")


def grilla_por_defecto():
    """Grilla propuesta (las razones estan en llm/BITACORA.md, etapa 4).

    - cada_n (control): n = 100, 250, 500, 1000.
    - reglas de tasa: ventanas de 25, 50 y 100 negociaciones; calentamiento 30 y 100
      (con ventana 100 el calentamiento no cambia nada: la ventana llena ya exige 100).
      Umbrales alrededor de las tasas totales observadas en las corridas base
      (pequeno, mediano, grande):
        llega al deadline   ~1 %, ~3 %, ~5 %  -> 0.02, 0.05, 0.10, 0.20
        DISCONFIRM          ~0.7 %, ~2 %, ~3 % -> 0.02, 0.05, 0.10
        cierre por deadline ~0.1-0.3 %        -> 0.005, 0.01, 0.02, 0.05
        sin ganador         ~94 %, ~90 %, ~87 % -> 0.80, 0.90, 0.95
    - tres combinaciones de llegar al deadline con DISCONFIRM (ventana 50).
    Todas con max_disparos = 1 y espera = 0.
    """
    g = [{"regla": "cada_n", "n": n} for n in (100, 250, 500, 1000)]
    umbrales = (("tasa_llega_deadline", (0.02, 0.05, 0.10, 0.20)),
                ("tasa_disconfirm", (0.02, 0.05, 0.10)),
                ("tasa_cierre_deadline", (0.005, 0.01, 0.02, 0.05)),
                ("tasa_sin_ganador", (0.80, 0.90, 0.95)))
    for regla, us in umbrales:
        for v in (25, 50, 100):
            for u in us:
                for cal in (30, 100):
                    g.append({"regla": regla, "ventana": v, "umbral": u, "calentamiento": cal})
    for op, ul, ud in (("o", 0.10, 0.05), ("o", 0.20, 0.10), ("y", 0.10, 0.05)):
        g.append({"regla": "combinacion", "operador": op, "calentamiento": 30,
                  "reglas": [{"regla": "tasa_llega_deadline", "ventana": 50, "umbral": ul},
                             {"regla": "tasa_disconfirm", "ventana": 50, "umbral": ud}]})
    for c in g:
        c.setdefault("calentamiento", 0)
        c.setdefault("max_disparos", 1)
        c.setdefault("espera", 0)
    return g


def describir(config):
    """Texto corto de una configuracion (para la tabla)."""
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


def reproducir_corrida(config, deadline_ms, negs):
    """Disparos de la regla sobre una corrida, entregando las negociaciones una por una.

    Se deja de leer cuando la regla ya no puede dispararse (max_disparos alcanzado):
    eso no cambia ningun disparo.
    """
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


def calibrar(corridas, grilla):
    """Corre la grilla sobre las corridas. Devuelve (filas_detalle, filas_agregadas)."""
    detalle, agregadas = [], []
    for i, config in enumerate(grilla, 1):
        rid = "R%03d" % i
        texto = json.dumps(config, ensure_ascii=False, sort_keys=True)
        por_escenario = {}
        for etiqueta, escenario, deadline, negs in corridas:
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
        orden = sorted(por_escenario, key=lambda e: (ORDEN_ESCENARIOS.index(e) if e in ORDEN_ESCENARIOS else 9, e))
        for escenario in orden:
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


COLUMNAS_AGREGADAS = ["regla_id", "descripcion", "configuracion", "escenario", "corridas", "corridas_con_disparo",
                      "n_vistas_mediana", "n_vistas_min", "n_vistas_max", "minutos_mediana", "minutos_min",
                      "minutos_max", "fraccion_vista_mediana", "fraccion_vista_min", "fraccion_vista_max",
                      "disparos_promedio"]
COLUMNAS_DETALLE = ["regla_id", "descripcion", "escenario", "corrida", "negociaciones_total", "disparos",
                    "primer_n_vistas", "primer_minutos", "primer_fraccion_vista", "n_vistas_todos"]

NOTAS_TABLA = """\
Notas:
- Se considera el PRIMER disparo de cada corrida. "n" = negociaciones vistas al
  dispararse (mediana y rango entre las corridas que dispararon); "%" = fraccion
  de la negociacion vista (mediana). Los minutos estan en calibracion.csv, solo
  como informacion: se calculan con las horas del propio registro.
- Umbrales como fraccion; la regla se cumple con tasa > umbral (estricto) y solo
  con la ventana llena. "v" = ventana, "u" = umbral, "cal" = calentamiento.
- Llega al deadline: duracion >= deadline_ms - 10 ms.
- La tasa de DISCONFIRM incluye DISCONFIRM espurios del codigo original: el
  camion se compara consigo mismo o con CFPs que aun no proceso (H19 en
  HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md; cerca de la mitad en el escenario pequeno).
- Sin ganador incluye el barrido normal ("No hubieron propuestas").
"""


def tabla_markdown(agregadas, corridas):
    escenarios = [e for e in ORDEN_ESCENARIOS if any(a["escenario"] == e for a in agregadas)]
    escenarios += sorted({a["escenario"] for a in agregadas} - set(escenarios))
    n_por_esc = {e: sum(1 for c in corridas if c[1] == e) for e in escenarios}
    lineas = ["# Calibracion del disparador", "",
              "Corridas: " + ", ".join("%s %d" % (e, n_por_esc[e]) for e in escenarios) + ".", "",
              NOTAS_TABLA,
              "| id | regla | " + " | ".join(escenarios) + " |",
              "|---|---|" + "---|" * len(escenarios)]
    por_id = {}
    for a in agregadas:
        por_id.setdefault((a["regla_id"], a["descripcion"]), {})[a["escenario"]] = a
    for (rid, desc), fila in por_id.items():
        celdas = []
        for e in escenarios:
            a = fila.get(e)
            if a is None:
                celdas.append("")
            elif not a["corridas_con_disparo"]:
                celdas.append("0/%d" % a["corridas"])
            else:
                rango = "%g-%g" % (a["n_vistas_min"], a["n_vistas_max"])
                celdas.append("%d/%d · n %g (%s) · %g %%" % (a["corridas_con_disparo"], a["corridas"],
                                                              a["n_vistas_mediana"], rango,
                                                              round(100 * a["fraccion_vista_mediana"], 1)))
        lineas.append("| %s | %s | %s |" % (rid, desc, " | ".join(celdas)))
    return "\n".join(lineas) + "\n"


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
        dp.crear_regla(c, deadline_ms=5000)
    t0 = time.perf_counter()
    corridas = cargar_corridas(a.corridas, a.patron)
    if not corridas:
        p.error("no hay corridas en %s con el patron %s" % (a.corridas, a.patron))
    detalle, agregadas = calibrar(corridas, grilla)
    os.makedirs(a.salida, exist_ok=True)
    escribir_csv(os.path.join(a.salida, "calibracion.csv"), COLUMNAS_AGREGADAS, agregadas)
    escribir_csv(os.path.join(a.salida, "calibracion_detalle.csv"), COLUMNAS_DETALLE, detalle)
    with open(os.path.join(a.salida, "calibracion_tabla.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(tabla_markdown(agregadas, corridas))
    with open(os.path.join(a.salida, "grilla.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(grilla, f, ensure_ascii=False, indent=1)
    print("%d combinaciones x %d corridas en %.1f s -> %s" % (len(grilla), len(corridas),
                                                               time.perf_counter() - t0, a.salida))
    return 0


if __name__ == "__main__":
    sys.exit(main())
