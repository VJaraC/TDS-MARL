#!/usr/bin/env python3
"""Analisis para fijar el N del disparador (opcion A: disparar al cerrar N negociaciones).

Solo analisis sobre corridas hechas: no lanza JADE ni llama a Ollama, y no es el disparador.

Para cada corrida (orden del archivo = orden de cierre, sin reordenar):
  - lee las negociaciones de la fase inicial con rl.leer_corrida (la lectura de P1) y comprueba
    que sean un prefijo de lo que leeria P3 en vivo (rl.leer_negociaciones sin la captura);
  - para cada N = 1..total arma el resumen cortado en N con rl.resumir(negs[:N], ...), la
    misma funcion que usaria P3, y guarda sus tasas;
  - "cerca" de una tasa con tolerancia T (puntos porcentuales): el menor N tal que, para TODO
    N' >= N, |tasa(N') - tasa final| <= T (desde ahi la tasa ya no vuelve a salirse; tocar la
    banda una vez no basta). Tasa final = la del resumen de la corrida completa.
    "Las cuatro" = el mayor de los N de las cuatro tasas principales.
  - fin de la fase inicial: max(negociacion en que ya ocurrio el 90 % de los DISCONFIRM, idem
    de "llega al deadline") (calibrar_disparador.fase_inicial, etapa 6).
  - complemento: el valor de las tasas en N candidatos (los cada_n de la grilla de la etapa 6,
    el fin de la fase inicial y el N "cerca" con 2 pp) comparado con su valor final.

Salidas (en --salida):
  n_cerca.csv         una fila por corrida x tasa x tolerancia (N, % de la corrida, minutos)
  fase_y_candidatos.csv   una fila por corrida x N candidato, con las tasas en N y las finales
  curvas.csv          las tasas segun N, ~200 puntos por corrida (escala logaritmica)
  tabla.md            tablas cortas por escenario y la conclusion
  graficos/<escenario>_<tasa>.svg   cada tasa segun N, las 5 corridas

Uso (desde la raiz del repo; en Windows: python):
  python -m llm.analisis_n_disparador --corridas "<carpeta con base_*>" --salida resultados_llm/n_disparador
"""
import argparse
import csv
import glob
import math
import os
import statistics
import sys
import time

from llm import calibrar_disparador as cb
from llm import resumen_logs as rl

TASAS = ("pct_llega_deadline", "pct_todos_responden_sin_propuesta_valida", "pct_disconfirm", "pct_con_ganador")
TASAS_EXTRA = ("pct_cierre_deadline", "pct_refuse_tras_request")
NOMBRE_TASA = {"pct_llega_deadline": "Llega al deadline",
               "pct_todos_responden_sin_propuesta_valida": "Todos responden sin propuesta válida",
               "pct_disconfirm": "DISCONFIRM", "pct_con_ganador": "Con ganador",
               "pct_cierre_deadline": "Cierre por deadline", "pct_refuse_tras_request": "Refuse tras request"}
NOMBRE_ESCENARIO = {"pequeno": "Pequeño", "mediano": "Mediano", "grande": "Grande"}
TOLERANCIAS = (1, 2, 5)
LAS_CUATRO = "las_cuatro"
# N de la regla cada_n en la grilla de la etapa 6 (llm/BITACORA.md, E12).
CADA_N_GRILLA = {"pequeno": (10, 20, 30), "mediano": (50, 100, 150), "grande": (100, 200, 300)}
PUNTOS_CURVA = 200
EPS = 1e-9


# ───────────────────────── calculo ─────────────────────────

def leer(dir_corrida):
    """(negociaciones, deadline_ms, escenario corto, comprobacion en vivo)."""
    datos = rl.leer_corrida(dir_corrida)
    negs = datos["negociaciones"]
    cfg = datos["configuracion"]
    ruta = rl._archivo_registro(dir_corrida, "negotiations.csv")
    vivo = rl.leer_negociaciones(ruta)                    # como en vivo: sin conocer la captura
    prefijo = [n.fila for n in vivo[:len(negs)]] == [n.fila for n in negs]
    comprobacion = {"prefijo_en_vivo": prefijo, "filas_en_vivo": len(vivo), "filas_fase_inicial": len(negs),
                    "filas_despues_de_la_captura": len(vivo) - len(negs)}
    archivo = cfg["escenario"]["archivo"]
    return negs, cfg["deadline_ms"], cb.ESCENARIOS.get(archivo, archivo), comprobacion


def curvas(negs, deadline_ms):
    """Lista (indice N-1) de dicts con las tasas y los minutos del resumen cortado en N."""
    filas = []
    for n in range(1, len(negs) + 1):
        r = rl.resumir(negs[:n], deadline_ms)
        t = r["totales"]
        fila = {k: t[k] for k in TASAS + TASAS_EXTRA}
        fila["minutos"] = r["cobertura"]["minutos_transcurridos"]
        filas.append(fila)
    return filas


def n_cerca(valores, final, tol):
    """Menor N (1 = primera) desde el cual |valor - final| <= tol para todos los N siguientes."""
    ultimo_fuera = 0
    for i, v in enumerate(valores, 1):
        if v is None or abs(v - final) > tol + EPS:
            ultimo_fuera = i
    return ultimo_fuera + 1 if ultimo_fuera < len(valores) else None


def puntos_log(total, extra=()):
    """~PUNTOS_CURVA valores de N espaciados en escala logaritmica, mas los extra y el total."""
    puntos = {1, total}
    for i in range(PUNTOS_CURVA):
        puntos.add(int(round(math.exp(math.log(total) * i / (PUNTOS_CURVA - 1)))))
    puntos.update(n for n in extra if n and 1 <= n <= total)
    return sorted(p for p in puntos if 1 <= p <= total)


def analizar_corrida(dir_corrida):
    negs, deadline, escenario, comprobacion = leer(dir_corrida)
    filas = curvas(negs, deadline)
    total = len(negs)
    final = filas[-1]
    fase = cb.fase_inicial(negs, deadline)
    con_eventos = [x for x in (fase["disconfirm_90"], fase["llega_90"]) if x is not None]
    n_fase = max(con_eventos) if con_eventos else None      # None: la corrida no tiene esos eventos
    cerca = {}
    for tasa in TASAS + TASAS_EXTRA:
        serie = [f[tasa] for f in filas]
        for tol in TOLERANCIAS:
            cerca[(tasa, tol)] = n_cerca(serie, final[tasa], tol)
    for tol in TOLERANCIAS:
        ns = [cerca[(t, tol)] for t in TASAS]
        cerca[(LAS_CUATRO, tol)] = None if None in ns else max(ns)
    return {"corrida": os.path.basename(dir_corrida.rstrip("/\\")), "escenario": escenario, "deadline_ms": deadline,
            "total": total, "filas": filas, "final": final, "fase": fase, "n_fase": n_fase, "cerca": cerca,
            "comprobacion": comprobacion}


def candidatos(a):
    """N candidatos de una corrida: [(etiqueta, N)]."""
    c = [("cada_n=%d" % n, n) for n in CADA_N_GRILLA.get(a["escenario"], ())]
    c.append(("fin_fase_inicial", a["n_fase"]))
    if a.get("n_recomendado"):
        c.append(("recomendado", a["n_recomendado"]))
    c.append(("cerca_2pp_las_cuatro", a["cerca"][(LAS_CUATRO, 2)]))
    return [(e, n) for e, n in c if n is not None and n <= a["total"]]


# ───────────────────────── agregados ─────────────────────────

def mediana_rango(valores, dec=0):
    v = [x for x in valores if x is not None]
    if not v:
        return None, None, None
    f = (lambda x: int(round(x))) if dec == 0 else (lambda x: round(x, dec))
    return f(statistics.median(v)), f(min(v)), f(max(v))


def fmt_mr(valores, dec=0, sufijo=""):
    m, lo, hi = mediana_rango(valores, dec)
    if m is None:
        return "—"
    return "%s%s (%s–%s)" % (num(m, dec), sufijo, num(lo, dec), num(hi, dec))


def num(x, dec=0):
    """Numero en formato chileno: punto de miles y coma decimal (1.483; 0,9)."""
    if x is None:
        return "—"
    if dec == 0:
        return "{:,}".format(int(round(x))).replace(",", ".")
    return (("%." + str(dec) + "f") % x).replace(".", ",")


def pct_de(n, total):
    return None if n is None else 100.0 * n / total


# ───────────────────────── archivos ─────────────────────────

def escribir_csv(ruta, columnas, filas):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        for fila in filas:
            w.writerow({k: ("" if fila.get(k) is None else fila.get(k)) for k in columnas})


def filas_n_cerca(analisis):
    filas = []
    for a in analisis:
        for tasa in TASAS + (LAS_CUATRO,) + TASAS_EXTRA:
            for tol in TOLERANCIAS:
                n = a["cerca"][(tasa, tol)]
                filas.append({"corrida": a["corrida"], "escenario": a["escenario"], "tasa": tasa, "tolerancia_pp": tol,
                              "n": n, "total": a["total"], "pct_corrida": None if n is None else
                              round(pct_de(n, a["total"]), 1),
                              "minutos_hasta_n": None if n is None else a["filas"][n - 1]["minutos"],
                              "minutos_total": a["final"]["minutos"],
                              "valor_final": None if tasa == LAS_CUATRO else a["final"][tasa]})
    return filas


def filas_candidatos(analisis):
    filas = []
    for a in analisis:
        for etiqueta, n in candidatos(a):
            f = {"corrida": a["corrida"], "escenario": a["escenario"], "candidato": etiqueta, "n": n,
                 "total": a["total"], "pct_corrida": round(pct_de(n, a["total"]), 1),
                 "minutos_hasta_n": a["filas"][n - 1]["minutos"], "minutos_total": a["final"]["minutos"]}
            for t in TASAS:
                f[t + "_en_n"] = a["filas"][n - 1][t]
                f[t + "_final"] = a["final"][t]
            filas.append(f)
    return filas


def filas_curvas(analisis):
    filas = []
    for a in analisis:
        extra = [n for _, n in candidatos(a)]
        for n in puntos_log(a["total"], extra):
            f = {"corrida": a["corrida"], "escenario": a["escenario"], "n": n, "total": a["total"]}
            f.update(a["filas"][n - 1])
            filas.append(f)
    return filas


# ───────────────────────── tabla.md ─────────────────────────

def por_escenario(analisis):
    g = {}
    for a in analisis:
        g.setdefault(a["escenario"], []).append(a)
    return [(e, g[e]) for e in sorted(g, key=lambda e: (cb.ORDEN_ESCENARIOS.index(e)
                                                         if e in cb.ORDEN_ESCENARIOS else 9, e))]


def seccion_escenario(esc, grupo):
    l = ["## %s (%d corridas; %s negociaciones de la fase inicial)" % (
        nombre_esc(esc), len(grupo), fmt_mr([a["total"] for a in grupo])), ""]
    l += ["**N desde el que la tasa queda cerca de su valor final** (mediana entre las corridas, rango "
          "mín.–máx.; debajo, el % de la corrida que representa ese N).", "",
          "| tasa (valor final) | ±1 pp | ±2 pp | ±5 pp |", "|---|---|---|---|"]
    for tasa in TASAS + (LAS_CUATRO,):
        finales = "" if tasa == LAS_CUATRO else " (final %s)" % fmt_mr([a["final"][tasa] for a in grupo], 1, " %")
        celdas = []
        for tol in TOLERANCIAS:
            ns = [a["cerca"][(tasa, tol)] for a in grupo]
            pcts = [pct_de(n, a["total"]) for n, a in zip(ns, grupo)]
            celdas.append("N = %s<br>%s" % (fmt_mr(ns), fmt_mr(pcts, 0, " %")))
        nombre = "**Las cuatro a la vez**" if tasa == LAS_CUATRO else NOMBRE_TASA[tasa] + finales
        l.append("| %s | %s |" % (nombre, " | ".join(celdas)))
    l += ["", "**Fin de la fase inicial y N candidatos**: tasas que vería el LLM en ese N (mediana entre las "
          "corridas) frente a su valor final (mediana).", "",
          "| N candidato | N | % de la corrida | min. hasta N | llega | sin prop. válida | DISCONFIRM | con ganador |",
          "|---|---|---|---|---|---|---|---|"]
    etiquetas = []
    for a in grupo:
        for e, _ in candidatos(a):
            if e not in etiquetas:
                etiquetas.append(e)
    for e in etiquetas:
        filas = [(a, n) for a in grupo for ee, n in candidatos(a) if ee == e]
        ns = [n for _, n in filas]
        pcts = [pct_de(n, a["total"]) for a, n in filas]
        mins = [a["filas"][n - 1]["minutos"] for a, n in filas]
        tasas = [fmt_mr([a["filas"][n - 1][t] for a, n in filas], 1, " %").split(" (")[0] for t in TASAS]
        l.append("| %s | %s | %s | %s | %s |" % (e, fmt_mr(ns), fmt_mr(pcts, 1, " %"), fmt_mr(mins, 1),
                                                 " | ".join(tasas)))
    finales = [fmt_mr([a["final"][t] for a in grupo], 1, " %").split(" (")[0] for t in TASAS]
    l.append("| *valor final* | %s | 100 %% | %s | %s |" % (fmt_mr([a["total"] for a in grupo]),
                                                           fmt_mr([a["final"]["minutos"] for a in grupo], 1),
                                                           " | ".join(finales)))
    l += ["", "Fin de la fase inicial por corrida (N = máx.(90 %% de DISCONFIRM, 90 %% de llega)): %s." % ", ".join(
        "%s %d" % (a["corrida"].replace("base_", ""), a["n_fase"]) for a in grupo), ""]
    return l


PASO_RECOMENDADO = {"pequeno": 10, "mediano": 50, "grande": 50}


def n_recomendado(esc, grupo):
    """Regla de la recomendacion: el mayor "90 % de llega al deadline" de las corridas del escenario,
    redondeado hacia arriba (a 10 en el pequeno, a 50 en los demas). Ver la conclusion de tabla.md."""
    v = [a["fase"]["llega_90"] for a in grupo if a["fase"]["llega_90"] is not None]
    if not v:
        return None
    m = max(v)
    paso = PASO_RECOMENDADO.get(esc, 50)
    return int(math.ceil(m / float(paso)) * paso)


def asignar_recomendados(analisis):
    for esc, grupo in por_escenario(analisis):
        n = n_recomendado(esc, grupo)
        for a in grupo:
            a["n_recomendado"] = None if n is None else min(n, a["total"])


def _med(valores):
    v = [x for x in valores if x is not None]
    return statistics.median(v) if v else None


def _en(grupo, ns, tasa):
    return _med([a["filas"][n - 1][tasa] for a, n in zip(grupo, ns)])


def conclusion(analisis):
    """Conclusion en lenguaje simple: (a) esperar a que el resumen se parezca al final vs (b) disparar al
    terminar la fase inicial. Los numeros salen de los datos; la recomendacion es una regla fija (n_recomendado)."""
    esc_grupos = por_escenario(analisis)
    l = ["## Conclusión en lenguaje simple", "",
         "La pregunta es en qué momento (después de cuántas negociaciones, N) conviene que P3 le pida la "
         "recomendación al LLM. Hay dos formas de elegir N:", ""]
    a_lineas, b_lineas = [], []
    todos_b = [(a, a["n_fase"]) for _, g in esc_grupos for a in g]
    pct_b = [pct_de(n, a["total"]) for a, n in todos_b]
    min_b = [a["filas"][n - 1]["minutos"] for a, n in todos_b]
    todos_a = [(a, a["cerca"][(LAS_CUATRO, 2)]) for _, g in esc_grupos for a in g]
    pct_a = [pct_de(n, a["total"]) for a, n in todos_a]
    for esc, g in esc_grupos:
        na = [a["cerca"][(LAS_CUATRO, 2)] for a in g]
        na5 = [a["cerca"][(LAS_CUATRO, 5)] for a in g]
        nb = [a["n_fase"] for a in g]
        pa = _med([pct_de(n, a["total"]) for a, n in zip(g, na)])
        pa5 = _med([pct_de(n, a["total"]) for a, n in zip(g, na5)])
        pb = _med([pct_de(n, a["total"]) for a, n in zip(g, nb)])
        ma = _med([a["filas"][n - 1]["minutos"] for a, n in zip(g, na)])
        mb = _med([a["filas"][n - 1]["minutos"] for a, n in zip(g, nb)])
        mt = _med([a["final"]["minutos"] for a in g])
        a_lineas.append("  - %s: N ≈ %s, el %s %% de la corrida (%s de %s min). Con ±5 pp, igual el %s %%."
                        % (nombre_esc(esc), num(_med(na)), num(pa), num(ma, 1), num(mt, 1), num(pa5)))
        fin = {t: _med([a["final"][t] for a in g]) for t in TASAS}
        en_b = {t: _en(g, nb, t) for t in TASAS}
        b_lineas.append("  - %s: N ≈ %s, el %s %% de la corrida (%s min). El LLM vería llega al deadline %s %% "
                        "(al final %s %%), sin propuesta válida %s %% (al final %s %%), DISCONFIRM %s %% (al final "
                        "%s %%) y con ganador %s %% (al final %s %%)."
                        % (nombre_esc(esc), num(_med(nb)), num(pb, 1), num(mb, 1),
                           num(en_b["pct_llega_deadline"]), num(fin["pct_llega_deadline"], 1),
                           num(en_b["pct_todos_responden_sin_propuesta_valida"]),
                           num(fin["pct_todos_responden_sin_propuesta_valida"]),
                           num(en_b["pct_disconfirm"]), num(fin["pct_disconfirm"], 1),
                           num(en_b["pct_con_ganador"]), num(fin["pct_con_ganador"])))
    l += ["**(a) Esperar a que el resumen se parezca al final** (las cuatro tasas a ±2 puntos de su valor final "
          "y sin volver a salirse):", ""] + a_lineas + [
          "", "  - **Qué se pierde si P3 reinicia ahí:** casi toda la corrida (entre el %s y el %s %%)."
          % (num(min(pct_a)), num(max(pct_a))),
          "  - **Qué ve el LLM:** un resumen casi igual al de la corrida completa (lo mismo que vería en P1).",
          "  - En corto: el resumen es fiel, pero llega tan tarde que reiniciar casi no ahorra tiempo frente a P1.",
          "", "**(b) Disparar cuando termina la fase inicial** (ya ocurrió el 90 % de los DISCONFIRM y de las "
          "negociaciones que llegan al deadline):", ""] + b_lineas + [
          "", "  - **Qué se pierde si P3 reinicia ahí:** poco (entre el %s y el %s %% de la corrida; entre %s y %s "
          "min)." % (num(min(pct_b), 1), num(max(pct_b), 1), num(min(min_b), 1), num(max(min_b), 1)),
          "  - **Qué ve el LLM:** solo el arranque, que es casi lo contrario del resto de la corrida: muchas "
          "negociaciones que llegan al deadline y muchos DISCONFIRM, y ninguna \"sin propuesta válida\", cuando "
          "en la corrida completa pasa lo inverso.",
          "  - En corto: se pierde poco, pero el LLM decide con una foto del arranque que no representa la corrida.",
          "", "**Por qué pasa.** *[ejecutado]* Las tasas del resumen son acumuladas (eventos vistos / N). Los "
          "DISCONFIRM y las negociaciones que llegan al deadline se concentran en las primeras negociaciones, y "
          "\"sin propuesta válida\" casi no aparece al comienzo pero domina después. *[deducido]* Por eso una "
          "tasa acumulada solo se acerca a su valor final cuando ya pasó la mayor parte de la corrida: no existe "
          "un N que sea a la vez temprano y representativo.", ""]
    l += ["**Recomendación** *[deducido; la decisión es del usuario]*. Si se usa la opción A, elegir N con la "
          "forma (b), con un margen: el mayor \"90 % de llega al deadline\" de las 5 corridas, redondeado hacia "
          "arriba.", ""]
    for esc, g in esc_grupos:
        n = g[0]["n_recomendado"]
        ns = [a["n_recomendado"] for a in g]
        l.append("  - %s: **N = %s** (el %s %% de la corrida, %s min). Cubre el fin de la fase de las 5 corridas%s."
                 % (nombre_esc(esc), num(n), num(_med([pct_de(x, a["total"]) for a, x in zip(g, ns)]), 1),
                    num(_med([a["filas"][x - 1]["minutos"] for a, x in zip(g, ns)]), 1),
                    "" if all(a["n_fase"] <= n for a in g) else
                    " según \"llega al deadline\"; en %s, el 90 %% de los DISCONFIRM llega recién en la %s (tiene "
                    "pocos DISCONFIRM y uno tardío)" % (", ".join(a["corrida"] for a in g if a["n_fase"] > n),
                                                       ", ".join(num(a["n_fase"]) for a in g if a["n_fase"] > n))))
    l += ["", "  - **Compromiso:** con N más chico se dispara antes, pero el LLM puede no haber visto ni el "
          "arranque completo; con N más grande el resumen se parece más al final, pero se pierde más corrida y, "
          "para parecerse de verdad, habría que esperar casi hasta el final (forma a).",
          "  - **Condición** *[deducido]*: con ese N el resumen describe el arranque. Si P3 usa la opción A, "
          "hay que decirle al LLM que está viendo el arranque (hoy el resumen solo trae `motivo_fin_negociacion` = "
          "\"en_curso\" y las negociaciones vistas) o mostrarle otra cosa; eso es una decisión de diseño de P3, "
          "no de N.",
          "  - **Variación entre corridas:** el N de cada forma varía poco dentro de un escenario (ver los rangos "
          "en las tablas). La excepción es la forma (b) en el pequeño r03, por el DISCONFIRM tardío.", ""]
    return l


def tabla_md(analisis, conclusion=None):
    l = ["# N del disparador (opción A): cuándo el resumen cortado en N se parece al final", "",
         "Generado por `llm/analisis_n_disparador.py` sobre las 15 corridas base (5 por escenario, deadline "
         "5000, sin tope). Orden del archivo (orden de cierre), sin reordenar. Cada N usa "
         "`resumen_logs.resumir(negs[:N])`, la función que usaría P3. *[ejecutado]* salvo lo marcado "
         "*[deducido]*.", "",
         "- **Cerca** con tolerancia T: desde ese N, la tasa del resumen queda a T puntos porcentuales o menos "
         "de su valor final **en todos los N siguientes** (tocar la banda una vez no basta).",
         "- **Las cuatro a la vez**: el mayor de los N de las cuatro tasas.",
         "- **% de la corrida**: N / negociaciones de la fase inicial. Es lo que se descartaría si P3 reinicia "
         "en N. Los minutos son los del registro (fin de la última negociación vista − inicio de la primera).",
         ""]
    if conclusion:
        l += conclusion + [""]
    for esc, grupo in por_escenario(analisis):
        l += seccion_escenario(esc, grupo)
    comp = [a["comprobacion"] for a in analisis]
    l += ["## Comprobaciones", "",
          "- Lectura de P3 en vivo: en %d de %d corridas, las negociaciones de la fase inicial son exactamente "
          "las primeras filas que se leen sin conocer la captura (filas después de la captura: %s)."
          % (sum(c["prefijo_en_vivo"] for c in comp), len(comp),
             ", ".join(str(c["filas_despues_de_la_captura"]) for c in comp)),
          "- Las tasas del resumen vienen redondeadas a 0,1 (como las ve el LLM); la tolerancia se compara "
          "contra esos valores.", ""]
    return "\n".join(l) + "\n"


def nombre_esc(esc):
    return NOMBRE_ESCENARIO.get(esc, esc)


# ───────────────────────── graficos SVG ─────────────────────────

COLORES = (("#257de0", "#338ced"), ("#f47230", "#e76624"), ("#00b894", "#00a888"), ("#f2a600", "#d28e05"),
           ("#ee7fac", "#e24d8b"))     # slots 1-5 de la paleta de referencia (validada, claro / oscuro)
ANCHO, ALTO = 640, 340
M_IZQ, M_DER, M_SUP, M_INF = 56, 24, 64, 44


def _techo_bonito(v):
    if v <= 0:
        return 1
    paso = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * paso:
            return m * paso
    return 10 * paso


def _escape(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_tasa(esc, tasa, grupo, tol_banda=2):
    """Grafico de lineas: la tasa del resumen segun N (eje x logaritmico), una linea por corrida, la banda
    valor final (mediana) +- tol_banda y una linea vertical en el fin de la fase inicial (mediana)."""
    nmax = max(a["total"] for a in grupo)
    # eje y: desde 0 hasta el maximo visto con N >= 5 (los primeros N saltan entre 0 y 100)
    vmax = max(f[tasa] for a in grupo for f in a["filas"][4:] if f[tasa] is not None)
    ymax = min(100, _techo_bonito(vmax * 1.05))
    x0, x1, y0, y1 = M_IZQ, ANCHO - M_DER, ALTO - M_INF, M_SUP

    def X(n):
        return x0 + (x1 - x0) * math.log10(n) / math.log10(nmax)

    def Y(v):
        return y0 - (y0 - y1) * min(v, ymax) / ymax
    final_med = statistics.median(a["final"][tasa] for a in grupo)
    fase_med = statistics.median(a["n_fase"] for a in grupo)
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="100%%" style="max-width:%dpx" '
         'role="img" class="viz-root" data-escenario="%s" data-tasa="%s" data-nmax="%d" data-ymax="%g" '
         'data-plot="%d,%d,%d,%d" font-family="system-ui, -apple-system, \'Segoe UI\', sans-serif">'
         % (ANCHO, ALTO, ANCHO, esc, tasa, nmax, ymax, x0, x1, y0, y1),
         '<title>%s según N, escenario %s</title>' % (_escape(NOMBRE_TASA[tasa]), nombre_esc(esc)),
         '<style>.viz-root{--surface-1:#ffffff;--text-primary:#191919;--text-secondary:#666666;--grid:#e7e7e7;'
         '--axis:#c2c2c2;--banda:rgba(102,102,102,0.12);%s}'
         '@media (prefers-color-scheme: dark){.viz-root{--surface-1:#191919;--text-primary:#efefef;'
         '--text-secondary:#9c9c9c;--grid:#303030;--axis:#474747;--banda:rgba(156,156,156,0.16);%s}}'
         '.t1{fill:var(--text-primary)}.t2{fill:var(--text-secondary)}</style>'
         % ("".join("--s%d:%s;" % (i + 1, c[0]) for i, c in enumerate(COLORES)),
            "".join("--s%d:%s;" % (i + 1, c[1]) for i, c in enumerate(COLORES))),
         '<rect width="%d" height="%d" fill="var(--surface-1)"/>' % (ANCHO, ALTO),
         '<text x="%d" y="22" class="t1" font-size="15" font-weight="600">%s · %s</text>'
         % (x0, _escape(NOMBRE_TASA[tasa]), nombre_esc(esc)),
         '<text x="%d" y="40" class="t2" font-size="12">Tasa del resumen cortado en N (%%), 5 corridas. Banda: valor '
         'final (mediana %.1f %%) ± %d pp.</text>' % (x0, final_med, tol_banda)]
    # rejilla y ejes
    paso_y = ymax / 4
    for i in range(5):
        v = paso_y * i
        s.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--grid)" stroke-width="1"/>' % (x0, x1, Y(v), Y(v)))
        s.append('<text x="%d" y="%.1f" class="t2" font-size="11" text-anchor="end" '
                 'style="font-variant-numeric:tabular-nums">%s</text>' % (x0 - 6, Y(v) + 4, ("%g" % v).replace(".", ",")))
    for n in (1, 10, 100, 1000, 10000):
        if n <= nmax:
            s.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--grid)" stroke-width="1"/>' % (X(n), X(n), y1, y0))
            s.append('<text x="%.1f" y="%d" class="t2" font-size="11" text-anchor="middle">%s</text>'
                     % (X(n), y0 + 16, "{:,}".format(n).replace(",", ".")))
    s.append('<line x1="%d" x2="%d" y1="%d" y2="%d" stroke="var(--axis)" stroke-width="1"/>' % (x0, x1, y0, y0))
    s.append('<text x="%d" y="%d" class="t2" font-size="11" text-anchor="end">N negociaciones vistas (escala log.)</text>'
             % (x1, ALTO - 6))
    # banda del valor final
    lo, hi = max(0, final_med - tol_banda), min(ymax, final_med + tol_banda)
    s.append('<rect x="%d" y="%.1f" width="%d" height="%.1f" fill="var(--banda)"/>' % (x0, Y(hi), x1 - x0, Y(lo) - Y(hi)))
    # fin de la fase inicial
    s.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--text-secondary)" stroke-width="1"/>'
             % (X(fase_med), X(fase_med), y1, y0))
    s.append('<text x="%.1f" y="%d" class="t2" font-size="11">fin fase inicial (mediana N = %d)</text>'
             % (X(fase_med) + 4, y1 + 12, fase_med))
    # lineas
    for i, a in enumerate(grupo):
        pts = puntos_log(a["total"])
        d = " ".join("%s%.1f,%.1f" % ("M" if j == 0 else "L", X(n), Y(a["filas"][n - 1][tasa])) for j, n in enumerate(pts))
        s.append('<path d="%s" fill="none" stroke="var(--s%d)" stroke-width="2" stroke-linejoin="round" '
                 'stroke-linecap="round"><title>%s</title></path>' % (d, i + 1, a["corrida"]))
    # leyenda
    lx = x0
    for i, a in enumerate(grupo):
        s.append('<line x1="%d" x2="%d" y1="52" y2="52" stroke="var(--s%d)" stroke-width="2" stroke-linecap="round"/>'
                 % (lx, lx + 14, i + 1))
        etiqueta = a["corrida"].replace("base_%s_" % esc, "")
        s.append('<text x="%d" y="56" class="t2" font-size="11">%s</text>' % (lx + 18, etiqueta))
        lx += 52
    s.append("</svg>")
    return "\n".join(s) + "\n"


# ───────────────────────── principal ─────────────────────────

def analizar(carpeta, patron="base_*", avisar=print):
    dirs = [d for d in sorted(glob.glob(os.path.join(carpeta, patron)))
            if os.path.isfile(os.path.join(d, "resumen_plan.json"))]
    if not dirs:
        raise ValueError("no hay corridas %s con resumen_plan.json en %s" % (patron, carpeta))
    analisis = []
    for d in dirs:
        t = time.time()
        a = analizar_corrida(d)
        avisar("%s: %d negociaciones, %.1f s" % (a["corrida"], a["total"], time.time() - t))
        analisis.append(a)
    return analisis


def escribir_salidas(analisis, salida):
    asignar_recomendados(analisis)
    os.makedirs(os.path.join(salida, "graficos"), exist_ok=True)
    col_cerca = ["corrida", "escenario", "tasa", "tolerancia_pp", "n", "total", "pct_corrida", "minutos_hasta_n",
                 "minutos_total", "valor_final"]
    escribir_csv(os.path.join(salida, "n_cerca.csv"), col_cerca, filas_n_cerca(analisis))
    col_cand = ["corrida", "escenario", "candidato", "n", "total", "pct_corrida", "minutos_hasta_n", "minutos_total"]
    col_cand += [t + s for t in TASAS for s in ("_en_n", "_final")]
    escribir_csv(os.path.join(salida, "fase_y_candidatos.csv"), col_cand, filas_candidatos(analisis))
    escribir_csv(os.path.join(salida, "curvas.csv"), ["corrida", "escenario", "n", "total"] + list(TASAS + TASAS_EXTRA)
                 + ["minutos"], filas_curvas(analisis))
    with open(os.path.join(salida, "tabla.md"), "w", encoding="utf-8") as f:
        f.write(tabla_md(analisis, conclusion(analisis)))
    for esc, grupo in por_escenario(analisis):
        for tasa in TASAS:
            with open(os.path.join(salida, "graficos", "%s_%s.svg" % (esc, tasa)), "w", encoding="utf-8") as f:
                f.write(svg_tasa(esc, tasa, grupo))


def main(argv=None):
    p = argparse.ArgumentParser(description="Analisis del N del disparador (resumen cortado en N vs final).")
    p.add_argument("--corridas", default=os.environ.get("TDS_CORRIDAS"), help="carpeta con base_* (o TDS_CORRIDAS)")
    p.add_argument("--salida", required=True)
    p.add_argument("--patron", default="base_*")
    a = p.parse_args(argv)
    if not a.corridas:
        p.error("indica --corridas o la variable TDS_CORRIDAS")
    analisis = analizar(a.corridas, a.patron)
    escribir_salidas(analisis, a.salida)
    print("Salidas en %s" % a.salida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
