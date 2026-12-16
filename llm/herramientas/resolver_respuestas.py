"""Resuelve el merge de origin/llm-x8 (bdd8a5d, respuestas_camiones) en llm-fase2, en la carpeta dada.

Correr despues de `git merge --no-ff --no-commit origin/llm-x8`. Ensayado en un clon aparte."""
import re, sys
from pathlib import Path
R = Path(sys.argv[1])
PAT = re.compile(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)
def edita(p, reglas=(), pares=()):
    b = (R / p).read_bytes().decode("utf-8"); crlf = "\r\n" in b; s = b.replace("\r\n", "\n")
    n = len(PAT.findall(s)); assert n == len(reglas), (p, "conflictos", n, "esperados", len(reglas))
    it = iter(reglas); s = PAT.sub(lambda m: next(it)(m.group(1), m.group(2)), s)
    for x, y in pares:
        assert s.count(x) == 1, (p, s.count(x), x); s = s.replace(x, y)
    assert not re.search(r"^(<<<<<<<|=======$|>>>>>>>)", s, re.M), p
    salida[p] = (s.replace("\n", "\r\n") if crlf else s).encode("utf-8")
salida = {}
nuestro = lambda a, b: a
# P2 y P3 arman el resumen en miradas.py (Fase 2): ahi va lo que Dani agrego en cada pipeline
edita("llm/pipeline_p2.py", [nuestro])
edita("llm/pipeline_p3.py", [nuestro])
edita("llm/miradas.py", pares=[("                         cambios=cambios)\n    archivo = ",
      '                         cambios=cambios, respuestas=rl.respuestas_en_curso(ctx.get("ruta_mensajes"), negs))\n    archivo = ')])
edita("llm/pipelines.py", [lambda a, b: a.split("\n", 1)[0] + "\n" + b])
edita("llm/resumen_logs.py", [lambda a, b: "            plan=None, cambios=None, respuestas=None):\n", lambda a, b: a + b])
edita("llm/LEEME.md", pares=[("(hoy 3: 2 agregó `plan`, 3 renombró `pct_sin_propuestas`)",
      "(hoy 4: 2 agregó `plan`, 3 renombró `pct_sin_propuestas`, 4 agregó `respuestas_camiones`)")])
# pruebas: no son conflictos de git, pero suponen el resumen version 3 o una mirada a las 5 negociaciones (minimo hoy: 10)
edita("pruebas/test_pipelines.py", pares=[
    ('res["respuestas_camiones"]["tiempo_mediana_ms"]), (5, 2))', 'res["respuestas_camiones"]["tiempo_mediana_ms"]), (10, 2))'),
    ('(res["respuestas"], res["tiempo_mediana_ms"]), (5, 2))', '(res["respuestas"], res["tiempo_mediana_ms"]), (10, 2))')])
edita("pruebas/test_regresion_resumen.py", pares=[
    ("fase 1 (commit 20d6a13). Lo usan", "fase 1 (commit 20d6a13), salvo lo que agrego la version 4: el numero de version y el bloque\n"
     "respuestas_camiones (ver sin_version_4). Lo usan"),
    ("def resumenes(corrida, corte):", 'def sin_version_4(texto):\n'
     '    """El resumen sin el bloque respuestas_camiones y con version 3: lo demas no puede cambiar ni un byte."""\n'
     '    r = json.loads(texto)\n    r.pop("respuestas_camiones", None)\n'
     '    if r["version_resumen"] == 4:\n        r["version_resumen"] = 3\n    return rl.serializar(r)\n\n\n'
     'def resumenes(corrida, corte):'),
    ("                    self.assertEqual(texto, esperados[nombre])",
     '                    self.assertEqual(json.loads(texto)["version_resumen"], 4)\n'
     '                    self.assertIn("respuestas_camiones", json.loads(texto))\n'
     '                    self.assertEqual(sin_version_4(texto), esperados[nombre])'),
    ("self.assertEqual(par[1], par[0])", "self.assertEqual(sin_version_4(par[1]), sin_version_4(par[0]))")])
NOTA = """
## 2026-12-16 · llm-x8 reescrita y tiempo de respuesta de los camiones en P2 y P3

Sin corridas, sin tocar Java ni las VMs.

- **[ejecutado]** Dani reescribió `llm-x8` para quitar la línea de coautor: `de5a79e` pasó a ser `8a5ef70`, con el mismo contenido. El merge anterior se rehízo sobre `8a5ef70`, sin cambiar ningún archivo, antes de subirlo.
- **[ejecutado]** Merge de `bdd8a5d`: el resumen pasa a la versión 4, con el bloque `respuestas_camiones` (ver `BITACORA_DANI.md`). Chocaron `pipeline_p2.py`, `pipeline_p3.py`, `pipelines.py` y `resumen_logs.py`. Resolución: `llm/herramientas/resolver_respuestas.py`.
- **[ejecutado]** En la Fase 2 el resumen de P2 y P3 se arma en `miradas.py`, así que el bloque se agregó ahí: va en cada mirada, no solo en la primera.
- **[ejecutado]** La prueba de regresión exige que, sin ese bloque y sin el número de versión, el resumen siga idéntico byte por byte al de la fase 1.
- **[ejecutado]** Pruebas sin red: 320, todas pasan (8 saltadas). `verificar_codigo_original.py`: OK.
- **[pendiente]** Con `entrada_miradas` = `csv` (provisoria) el LLM no recibe `respuestas_camiones`: el CSV de negociaciones no trae ese dato.
"""
if NOTA.strip():
    p = R / "llm/BITACORA_VITO.md"; b = p.read_bytes().decode("utf-8"); crlf = "\r\n" in b
    s = b.replace("\r\n", "\n").rstrip("\n") + "\n\n" + NOTA.strip("\n") + "\n"
    salida["llm/BITACORA_VITO.md"] = (s.replace("\n", "\r\n") if crlf else s).encode("utf-8")
for p, datos in salida.items():          # se escribe solo si todo calzo
    (R / p).write_bytes(datos)
print("OK:", ", ".join(salida))
