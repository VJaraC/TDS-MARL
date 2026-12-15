"""G1: valida las 5 corridas del piloto de linea base en la VM (gbase_*) y las compara con base_p2 (PC) por escenario.

Mann-Whitney U EXACTO, bilateral, con rangos promedio para empates (igual que E43: se enumeran todos los repartos).
Bonferroni sobre 5 metricas x 2 escenarios = 10 pruebas. Efecto: diferencia de medianas (VM - PC), en unidades de la
DE muestral de base_p2, y estimador de Hodges-Lehmann con su intervalo exacto (el de mayor confianza alcanzable con
estos n). Steal: vmstat (columna st, %) y mpstat (%steal) cada 30 s. Solo biblioteca estandar.

Uso: python llm/lotes/analisis_piloto_g1.py [--json salida.json]
  (lee los resultados del piloto de corridas/ y corridas/_piloto_g1/ de este arbol y base_p2 del repo normal)
"""
import itertools
import json
import statistics
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parents[2]
PC = Path(r"C:\Users\Vito\Documents\TDS-MARL")
LOTE = AQUI / "corridas" / "_piloto_g1"       # antes corridas/_lote_gemini (renombrada en G2)
PILOTO = {"pequeno": ["gbase_pequeno_piloto1_c01_r01", "gbase_pequeno_piloto3_c01_r01", "gbase_pequeno_piloto5_c01_r01"],
          "mediano": ["gbase_mediano_piloto2_c01_r01", "gbase_mediano_piloto4_c01_r01"]}
PASO = {"gbase_pequeno_piloto1_c01_r01": "piloto1-P", "gbase_mediano_piloto2_c01_r01": "piloto2-M",
        "gbase_pequeno_piloto3_c01_r01": "piloto3-P", "gbase_mediano_piloto4_c01_r01": "piloto4-M",
        "gbase_pequeno_piloto5_c01_r01": "piloto5-P"}
METRICAS = [("toneladas_descargadas_en_turno", "t descargadas en el turno"), ("mensajes_total", "mensajes"),
            ("negociaciones_con_ganador", "negociaciones con ganador"),
            ("duracion_min", "duración de la negociación (min)"), ("total_min", "duración total de la corrida (min)")]
N_PRUEBAS = len(METRICAS) * len(PILOTO)


def rangos(valores):
    orden = sorted(range(len(valores)), key=lambda i: valores[i])
    r = [0.0] * len(valores)
    i = 0
    while i < len(orden):
        j = i
        while j + 1 < len(orden) and valores[orden[j + 1]] == valores[orden[i]]:
            j += 1
        for k in range(i, j + 1):
            r[orden[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return r


def mann_whitney_exacto(a, b):
    x = list(a) + list(b)
    n1, n2 = len(a), len(b)
    r = rangos(x)
    centro = n1 * n2 / 2.0

    def u(idx):
        return sum(r[i] for i in idx) - n1 * (n1 + 1) / 2.0
    d_obs = abs(u(range(n1)) - centro)
    total = extremos = 0
    for idx in itertools.combinations(range(n1 + n2), n1):
        total += 1
        if abs(u(idx) - centro) >= d_obs - 1e-9:
            extremos += 1
    return u(range(n1)), extremos / total, 2.0 / total


def hodges_lehmann(a, b):
    """Estimador HL de (a - b) e intervalo exacto [min, max] de las diferencias por pares: su confianza es
    1 - 2 / C(n1+n2, n1) (el intervalo mas angosto con al menos esa confianza no existe con n tan chicos)."""
    d = sorted(x - y for x in a for y in b)
    conf = 1 - 2.0 / len(list(itertools.combinations(range(len(a) + len(b)), len(a))))
    return statistics.median(d), d[0], d[-1], conf


def leer(carpeta, corrida_json):
    d = json.loads((carpeta / "resumen_plan.json").read_text(encoding="utf-8"))
    cfg = json.loads((carpeta / "configuracion.json").read_text(encoding="utf-8"))
    cj = json.loads(Path(corrida_json).read_text(encoding="utf-8"))
    d["duracion_min"] = d["duracion_negociacion_inicial_ms"] / 60000.0
    d["total_min"] = cj["duracion_s"] / 60.0
    d["solapes_por_pala"] = {p["pala"]: p.get("solapes", 0) for p in d.get("palas", [])}
    d["_cfg"] = {k: cfg.get(k) for k in ("deadline_ms", "deadline_cambios", "usar_plan_inicial_fijo",
                                         "metodo_rescheduling", "git_commit", "git_sucio", "java_version")}
    d["_comando"] = cj.get("comando")
    d["_estado"] = cj.get("estado")
    return d


def validar(x):
    fallas = []
    if x["_estado"] != "OK":
        fallas.append("estado %s" % x["_estado"])
    if not x["corrida_valida"]:
        fallas.append("corrida_valida False")
    if x["motivo_fin_negociacion"] != "negociacion_completa":
        fallas.append("motivo %s" % x["motivo_fin_negociacion"])
    if x["solapes_total"] or any(x["solapes_por_pala"].values()):
        fallas.append("solapes %s" % x["solapes_por_pala"])
    c = x["_cfg"]
    if c["deadline_ms"] != 5000 or c["deadline_cambios"] or c["usar_plan_inicial_fijo"] is not False \
            or c["metodo_rescheduling"] != "NINGUNO" or c["git_sucio"]:
        fallas.append("configuracion %s" % c)
    if x["advertencias"] or x["conversationid_repetidos"] or x["control_cruzado_mensajes"]["diferencia"]:
        fallas.append("advertencias/control cruzado")
    if not any(a.startswith("-Dtds.archivoDeadline=") for a in (x["_comando"] or [])):
        fallas.append("sin -Dtds.archivoDeadline")
    return fallas


def cpu():
    st = []
    for linea in (LOTE / "cpu_vmstat.log").read_text(encoding="utf-8").splitlines()[2:]:
        c = linea.split()
        if len(c) >= 17 and c[0].isdigit():
            st.append((int(c[12]), int(c[14]), int(c[15])))   # us, id, st
    mp = []
    for linea in (LOTE / "cpu_mpstat.log").read_text(encoding="utf-8").splitlines():
        c = linea.split()
        if len(c) == 12 and c[1] == "all":
            mp.append((float(c[2]), float(c[8]), float(c[11])))  # %usr, %steal, %idle
    return {"vmstat_muestras": len(st), "vmstat_st_media": statistics.mean(s[2] for s in st),
            "vmstat_st_max": max(s[2] for s in st), "vmstat_us_media": statistics.mean(s[0] for s in st),
            "vmstat_id_media": statistics.mean(s[1] for s in st),
            "mpstat_muestras": len(mp), "mpstat_steal_media": statistics.mean(m[1] for m in mp),
            "mpstat_steal_max": max(m[1] for m in mp), "mpstat_usr_media": statistics.mean(m[0] for m in mp),
            "mpstat_usr_max": max(m[0] for m in mp), "mpstat_idle_media": statistics.mean(m[2] for m in mp)}


def f(v, dec=2):
    return ("%.*f" % (dec, v)).replace(".", ",")


def main():
    res = {"escenarios": {}, "validacion": {}, "cpu": cpu(), "n_pruebas_bonferroni": N_PRUEBAS}
    for esc, etiquetas in PILOTO.items():
        vm = [leer(AQUI / "corridas" / e, LOTE / PASO[e] / "c01" / "corrida.json") for e in etiquetas]
        pc = [leer(PC / "corridas" / ("base_p2_%s_r%02d" % (esc, r)),
                   PC / "corridas" / "_base_p2" / "lotes" / ("base_p2_%s_r%02d" % (esc, r)) / "corrida.json")
              for r in range(1, 6)]
        print("\n== %s: VM n = %d, base_p2 (PC) n = %d" % (esc, len(vm), len(pc)))
        for x in vm + pc:
            fa = validar(x)
            res["validacion"][x["etiqueta"]] = fa or "OK"
            print("  %-32s %s | t=%d gan=%d msgs=%d neg=%.2f min total=%.2f min java=%s commit=%s" % (
                x["etiqueta"], "OK" if not fa else fa, x["toneladas_descargadas_en_turno"],
                x["negociaciones_con_ganador"], x["mensajes_total"], x["duracion_min"], x["total_min"],
                x["_cfg"]["java_version"], (x["_cfg"]["git_commit"] or "")[:7]))
        e = {}
        for k, nombre in METRICAS:
            a, b = [x[k] for x in vm], [x[k] for x in pc]
            u, p, pmin = mann_whitney_exacto(a, b)
            hl, lo, hi, conf = hodges_lehmann(a, b)
            de = statistics.stdev(b)
            dif = statistics.median(a) - statistics.median(b)
            e[k] = {"vm": a, "pc": b, "mediana_vm": statistics.median(a), "mediana_pc": statistics.median(b),
                    "de_vm": statistics.stdev(a), "de_pc": de, "dif_medianas": dif,
                    "dif_en_de_pc": dif / de if de else None, "hl": hl, "ic_hl": [lo, hi], "conf_ic_hl": conf,
                    "U": u, "p": p, "p_bonferroni": min(1.0, p * N_PRUEBAS), "p_minimo_alcanzable": pmin}
            print("  %-34s VM %s [%s..%s] DE %s | PC %s [%s..%s] DE %s | dif %s (%s DE) HL %s IC%.1f%% [%s..%s]"
                  " | U %.1f p %.3f p_bonf %.3f (p min %.3f)" % (
                      nombre, f(statistics.median(a)), f(min(a)), f(max(a)), f(statistics.stdev(a)),
                      f(statistics.median(b)), f(min(b)), f(max(b)), f(de), f(dif),
                      f(dif / de) if de else "-", f(hl), conf * 100, f(lo), f(hi), u, p, min(1.0, p * N_PRUEBAS), pmin))
        res["escenarios"][esc] = e
    c = res["cpu"]
    print("\n== CPU: vmstat %d muestras: st media %.3f %% max %d %%; us media %.2f %%, id media %.2f %%" % (
        c["vmstat_muestras"], c["vmstat_st_media"], c["vmstat_st_max"], c["vmstat_us_media"], c["vmstat_id_media"]))
    print("        mpstat %d muestras: %%steal media %.3f max %.2f; %%usr media %.2f max %.2f; %%idle media %.2f" % (
        c["mpstat_muestras"], c["mpstat_steal_media"], c["mpstat_steal_max"], c["mpstat_usr_media"],
        c["mpstat_usr_max"], c["mpstat_idle_media"]))
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(res, indent=1, ensure_ascii=False),
                                                                encoding="utf-8")


if __name__ == "__main__":
    main()
