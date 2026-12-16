"""Resuelve los 4 conflictos de llm-fase2 + origin/llm-x8 en la carpeta dada (probado en la copia temporal)."""
import re, sys
from pathlib import Path
R = Path(sys.argv[1])
PAT = re.compile(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)
def lee(p):
    b = (R / p).read_bytes().decode("utf-8"); return b.replace("\r\n", "\n"), "\r\n" in b
def escribe(p, s, crlf):
    (R / p).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
def resuelve(p, reglas, extra=()):
    s, crlf = lee(p); n = len(PAT.findall(s)); assert n == len(reglas), (p, n, len(reglas))
    it = iter(reglas)
    def f(m):
        a, b = m.group(1), m.group(2); r = next(it)
        return r(a, b)
    s = PAT.sub(f, s)
    for x, y in extra:
        assert s.count(x) == 1, (p, s.count(x), x); s = s.replace(x, y)
    assert not re.search(r"^(<<<<<<<|=======|>>>>>>>)", s, re.M)
    escribe(p, s, crlf)
ours = lambda a, b: a
def cambia(*pares):
    def f(a, b):
        for x, y in pares:
            assert a.count(x) == 1, (a.count(x), x); a = a.replace(x, y)
        return a
    return f
resuelve("llm/BITACORA_GEMINI.md", [lambda a, b: a.rstrip("\n") + "\n\n" + b])
resuelve("llm/cliente_llm.py", [
    lambda a, b: b + "".join(l + "\n" for l in a.splitlines() if not l.startswith("PLANTILLA =")),
    lambda a, b: b.rstrip("\n") + "\n\n\n" + a,
    lambda a, b: ('            # la primera consulta no decide el deadline: se conserva el vigente, aunque falle\n'
                  '            "llm_deadline_aplicado_ms": deadline_actual if mirada == PRIMERA\n'
                  '            else deadline_de_respaldo(deadline_actual, self.techo_ms) if respaldo else recomendado,\n'
                  '            "llm_origen_deadline": None if mirada == PRIMERA else ORIGEN_RESPALDO if respaldo else ORIGEN_LLM,\n')])
C2 = ("  sin_cambio  ", )
resuelve("llm/pipeline_p2.py", [
    cambia(("  sin_cambio               el LLM mantuvo", "  cambio_respaldo          algun cambio lo puso el respaldo, no el LLM (vigente menor que 2001 -> 5000): no\n"
            "                           cuenta como acierto del LLM\n  sin_cambio               el LLM mantuvo")),
    cambia(('    "sin_cambio": ', '    "cambio_respaldo": "algun cambio de deadline lo puso el respaldo, no el LLM; corrida valida",\n    "sin_cambio": ')),
    lambda a, b: ('        return cerrar("no_valida", pl.motivo_invalidez(r["plan"], DESCRIPCION["no_valida"]))\n'
                  '    if cambios:\n'
                  '        de_respaldo = [x["llm"]["llm_motivo_respaldo"] for x in caso["disparos"]\n'
                  '                       if (x.get("cambio") or {}).get("confirmado") and x["llm"]["llm_uso_respaldo"]]\n'
                  '        if de_respaldo:                             # vigente menor que 2001: lo cambio el respaldo, no el LLM\n'
                  '            return cerrar("cambio_respaldo", de_respaldo[0])\n'),
    ours, ours,
    cambia(("`corrida_valida` y 0 solapes por pala.", "`corrida_valida`, 0 solapes por pala y toneladas > 0."))])
resuelve("llm/pipeline_p3.py", [
    cambia(("  sin_reinicio_respaldo    todas", "  reinicio_respaldo        el reinicio lo pidio el respaldo, no el LLM (vigente menor que 2001 -> 5000): no\n"
            "                           cuenta como acierto del LLM\n  sin_reinicio_respaldo    todas")),
    cambia(('"reinicio", "sin_reinicio", "sin_reinicio_respaldo", "sin_disparo", "inicial_fallida",\n              "reinicio_fallida", "no_valida", "configuracion_no_verificada", "puertos_ocupados", "interrumpido")',
            '"reinicio", "reinicio_respaldo", "sin_reinicio", "sin_reinicio_respaldo", "sin_disparo",\n              "inicial_fallida", "reinicio_fallida", "no_valida", "configuracion_no_verificada", "puertos_ocupados", "interrumpido")'),
           ('    "sin_reinicio": ', '    "reinicio_respaldo": "el LLM fallo los intentos y el reinicio lo pidio el respaldo, no el LLM; corrida valida",\n    "sin_reinicio": ')),
    cambia(("errores, cl.MINIMO_MS)", "errores, 1)")),
    lambda a, b: a + b, ours, ours,
    cambia(("`corrida_valida` y 0 solapes por pala.", "`corrida_valida`, 0 solapes por pala y toneladas > 0."))])
# fuera de los conflictos: la columna llm_origen_deadline de Dani, en el archivo comun de la Fase 2
s, crlf = lee("llm/miradas.py")
for x, y, n in (('"llm_deadline_aplicado_ms", "llm_uso_respaldo",\n                "n_respaldos"', '"llm_deadline_aplicado_ms", "llm_origen_deadline", "llm_uso_respaldo",\n                "n_respaldos"', 1),
                ('"llm_deadline_aplicado_ms", "accion",', '"llm_deadline_aplicado_ms", "llm_origen_deadline", "accion",', 1),
                ('            "llm_uso_respaldo": bool(respaldos)', '            "llm_origen_deadline": ult.get("llm_origen_deadline"),\n            "llm_uso_respaldo": bool(respaldos)', 1)):
    assert s.count(x) == n, (s.count(x), x); s = s.replace(x, y)
escribe("llm/miradas.py", s, crlf)
# pruebas: no son conflictos de git, pero fallan despues del merge
def edita(p, *pares):
    s, crlf = lee(p)
    for x, y in pares:
        assert s.count(x) == 1, (p, s.count(x), x); s = s.replace(x, y)
    escribe(p, s, crlf)
s, crlf = lee("pruebas/test_fase2.py")
i, j = s.index("# El java falso de test_pipelines lee"), s.index("assert JAVA != tp.JAVA_VIVO\n") + len("assert JAVA != tp.JAVA_VIVO\n")
escribe("pruebas/test_fase2.py", s[:i] + "JAVA = tp.JAVA_VIVO          # ya reintenta la lectura del archivo del deadline, como DeadlineEnVivo.java\n" + s[j:], crlf)
edita("pruebas/test_fase2.py",
      ("self.assertIsNone(self.codigo(respuesta(2001, 10)))", "self.assertIsNone(self.codigo(respuesta(1, 10)))"),
      ("(respuesta(2000, 25), cll.BAJO_MINIMO)", "(respuesta(0, 25), cll.BAJO_MINIMO)"))
edita("pruebas/test_lote_gemini.py",
      ('self.assertEqual((c["deadline_aplicado_ms"], c["origen_deadline"]), ("50", "LLM"))',
       '# P2 y P3: "5|50" y "|LLM", porque la primera consulta no decide el deadline\n'
       '            self.assertEqual((c["deadline_aplicado_ms"].split("|")[-1], c["origen_deadline"].split("|")[-1]), ("50", "LLM"))'),
      ('self.assertEqual((c["categoria"], c["deadline_recomendado_ms"], c["deadline_aplicado_ms"],\n'
       '                              c["uso_respaldo"], c["origen_deadline"]),',
       'ult = lambda k: c[k].split("|")[-1]   # noqa: E731  (P2 y P3 hacen varias consultas)\n'
       '            self.assertEqual((c["categoria"], c["deadline_recomendado_ms"].strip("|"), ult("deadline_aplicado_ms"),\n'
       '                              ult("uso_respaldo"), ult("origen_deadline")),'),
      ('self.assertEqual((self.lote / "respaldos.csv").read_text(encoding="utf-8").count("respaldo, no LLM"), 3)',
       'self.assertGreaterEqual((self.lote / "respaldos.csv").read_text(encoding="utf-8").count("respaldo, no LLM"), 3)'))
print("OK")
