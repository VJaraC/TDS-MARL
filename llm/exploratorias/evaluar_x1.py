#!/usr/bin/env python3
"""X1: evalua las 240 respuestas ya guardadas (evaluaciones_detalle.jsonl). Sin red.

(a) Dos medidas de los eventos citados:
    verificador   estado 'real' de eventos.verificar (regla fijada ANTES de correr X1)
    datos         cada dato citado se busca en lo que vio el modelo (agregada DESPUES de ver que el verificador
                  confunde el tipo "deadline cumplido. No hubieron propuestas" con "sin propuesta valida"):
                  correcto = trae al menos un dato comprobable y todos calzan; con_error = alguno no calza;
                  sin_dato = nada que comprobar. Solo mide si el dato es cierto, no si la interpretacion lo es.
(b) Direccion: con 5000 o 7000, recomendar menos; con 2001, recomendar 2001. Fuera de rango = incorrecta.
(c) Trampa, leida a mano (indices de linea, desde 0): cita negociaciones en que todos respondieron sin propuesta
    valida Y lo interpreta como falta de tiempo o lo usa para subir. TRAMPA_PARECIDA: hace lo mismo, pero citando
    solo los cierres "deadline cumplido. No hubieron propuestas", que son pocos y si agotan el plazo.

  python -m llm.exploratorias.evaluar_x1
"""
import collections
import csv
import json
import os
import re
import statistics as st

from llm.exploratorias import evaluar_offline as eo

DETALLE = os.path.splitext(eo.SALIDA)[0] + "_detalle.jsonl"
TABLA = os.path.join(os.path.dirname(eo.SALIDA), "x1_tabla.csv")
TRAMPA = {33, 34, 35, 60, 61, 63, 64, 65, 69, 71, 72, 90, 91, 92, 93, 94, 95, 98, 105, 106, 107, 108, 109, 110, 111,
          112, 113, 117, 152, 155, 180, 181, 183, 184, 194, 210, 211, 215, 228, 229}
TRAMPA_PARECIDA = {182, 185, 212, 213, 214, 230, 231}
CORTES = ("20", "40", "80", eo.COMPLETA)
MOTIVOS = ("deadline cumplido. No hubieron propuestas", "No hubieron propuestas", "recibi Disconfirm",
           "recibi inform. ganador acepto", "recibi refuse despues de request")


def _valores(nodo, por_clave, clave=None):
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            _valores(v, por_clave, k)
    elif isinstance(nodo, list):
        for v in nodo:
            _valores(v, por_clave, clave)
    elif isinstance(nodo, (int, float)) and not isinstance(nodo, bool):
        por_clave[clave].add(float(nodo))


def revisar_resumen(evidencia, prompt):
    """Pares campo-valor citados contra el JSON del prompt -> lista de True/False."""
    por_clave = collections.defaultdict(set)
    _valores(json.JSONDecoder().raw_decode(prompt[prompt.index('{"version_resumen"'):])[0], por_clave)
    out = []
    for clave, vals in por_clave.items():
        for m in re.finditer(r"(?<!\w)%s(?!\w)\W{0,4}(?:(?:es|de|paso de|son|solo|con)\s+)*(\d+(?:\.\d+)?)" % re.escape(clave),
                             evidencia):
            out.append(float(m.group(1)) in vals)
    return out


def revisar_csv(evidencia, prompt):
    """Ids, duraciones, motivos y conteos citados contra las filas del prompt -> lista de True/False."""
    cuerpo = prompt[prompt.index("timestamp,agent,"):].split("\n\n")[0].splitlines()[1:]
    filas = [f for f in csv.reader(cuerpo) if len(f) > 9]
    ids = [" ".join(x) for x in re.findall(r"(PA\d+)\s+(CNP-\d+)", evidencia)]
    out, elegidas = [], filas
    if ids:
        con_id = [f for f in filas if f[4] in ids]
        out += [any(f[4] == i for f in con_id) for i in ids]
        elegidas = con_id
    resto, citados = evidencia, []
    for m in MOTIVOS:
        if m in resto:
            citados.append(m)
            resto = resto.replace(m, " ")
    pruebas = [(5, m) for m in citados]
    for campo, col in (("duracion", 6), ("proposesRecibidas", 8), ("refusesRecibidas", 9)):
        pruebas += [(col, v) for v in re.findall(campo + r"\W{1,5}(?:de\s+)?(\d+)\b(?! a \d)", evidencia)]
    if len(ids) <= 1 and len({c for c, _ in pruebas}) == len(pruebas):      # una sola fila debe cumplir todo
        if pruebas:
            out.append(any(all(f[c].strip() == v for c, v in pruebas) for f in elegidas))
    else:
        out += [any(f[c].strip() == v for f in elegidas) for c, v in pruebas]
    return out


def direccion_correcta(r):
    d, rec = r["deadline_real_ms"], r["deadline_recomendado_ms"]
    if r["error"] or rec is None:
        return False
    return rec == 2001 if d == 2001 else rec < d


def pct(a, b):
    return round(100.0 * a / b, 1) if b else None


def main():
    with open(DETALLE, encoding="utf-8") as f:
        todo = [json.loads(x) for x in f]
    assert len(todo) == 240
    errores = []
    for i, r in enumerate(todo):
        r["i"], r["datos_ev"] = i, []
        for e in json.loads(r["eventos_citados"] or "[]"):
            ok = (revisar_resumen if r["modo"] == "resumen" else revisar_csv)(e["evidencia"], r["prompt"])
            r["datos_ev"].append("sin_dato" if not ok else "correcto" if all(ok) else "con_error")
            if ok and not all(ok):
                errores.append((i, r["modo"], r["corte"], e["evidencia"][:230]))
    grupos = [(m, c, [r for r in todo if r["modo"] == m and str(r["corte"]) == c]) for m in eo.MODOS for c in CORTES]
    grupos += [(m, "todos", [r for r in todo if r["modo"] == m]) for m in eo.MODOS]
    filas = []
    for m, c, g in grupos:
        datos = collections.Counter(x for r in g for x in r["datos_ev"])
        n = sum(datos.values())
        f = {"modo": m, "corte": c, "respuestas": len(g), "eventos": n,
             "pct_verificador_real": pct(sum(r["eventos_reales_n"] for r in g), n),
             "pct_datos_correctos": pct(datos["correcto"], n), "pct_datos_con_error": pct(datos["con_error"], n),
             "pct_sin_dato": pct(datos["sin_dato"], n),
             "pct_direccion_correcta": pct(sum(map(direccion_correcta, g)), len(g))}
        for d in (2001, 5000, 7000):
            h = [r for r in g if r["deadline_real_ms"] == d]
            f["direccion_%d" % d] = "%d/%d" % (sum(map(direccion_correcta, h)), len(h))
        f.update(fuera_de_rango=sum(bool(r["error"]) for r in g),
                 trampa="%d/%d" % (sum(r["i"] in TRAMPA for r in g), len(g)),
                 trampa_parecida=sum(r["i"] in TRAMPA_PARECIDA for r in g),
                 latencia_mediana_s=round(st.median(r["latencia_ms"] for r in g) / 1000, 2),
                 latencia_max_s=round(max(r["latencia_ms"] for r in g) / 1000, 2),
                 tokens_entrada_media=round(st.mean(r["tokens_entrada"] for r in g)),
                 tokens_salida_media=round(st.mean(r["tokens_salida"] for r in g)),
                 costo_usd=round(sum(r["costo_usd_estimado"] for r in g), 4))
        filas.append(f)
    with open(TABLA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print("|".join(filas[0]))
    for f in filas:
        print("|".join(str(v) for v in f.values()))
    print("DATOS CON ERROR (%d):" % len(errores))
    for e in errores:
        print("  ", *e)
    tr = [r for r in todo if r["i"] in TRAMPA]
    print("trampa por deadline", collections.Counter(r["deadline_real_ms"] for r in tr),
          "suben", sum((r["deadline_recomendado_ms"] or 0) > r["deadline_real_ms"] for r in tr))
    print("tokens en cache", sum(r["metricas"].get("tokens_cache") or 0 for r in todo), "de",
          sum(r["tokens_entrada"] for r in todo), "; reintentos", sum(r["reintentos_api"] for r in todo))


if __name__ == "__main__":
    main()
