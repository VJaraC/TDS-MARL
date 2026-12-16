#!/usr/bin/env python3
"""X1: le pide al LLM un DIAGNOSTICO de la negociacion de una corrida ya registrada. No simula nada.

El LLM ve solo lo que tendria en el caso real: los registros de la negociacion y el DEADLINE_MS vigente.
  --modo resumen   el resumen de P1-P3 (llm.resumen_logs.resumir). El bloque "plan" va en null, como en vivo
                   (P2/P3), porque trae las toneladas; con la corrida completa tambien van en null los minutos
                   transcurridos, que ahi son la duracion real.
  --modo csv       registros_negociacion/*negotiations.csv tal cual, mas el deadline vigente (no viene en el CSV).
  --cortes         "completa" o las primeras N negociaciones en el orden del archivo (p. ej. 20 40 80), como si la
                   corrida siguiera en curso. El resumen se calcula solo con esas N.
Las toneladas y la duracion reales y los conteos propios de eventos (eventos.py) NO van en el prompt: solo se
guardan para evaluar despues.

Prompt: por defecto el mismo archivo que P1 (cliente_llm.PLANTILLA_P1). Respuesta: {"deadline_ms", "justificacion"};
no pide eventos (esas columnas quedan vacias) y solo admite --modo resumen.
Las plantillas de diagnostico de X1-X5b (plantillas/historico/diag_*.txt) siguen sirviendo con --plantilla. Respuesta:
{"eventos": [{"tipo", "evidencia", "efecto"}], "diagnostico", "deadline_recomendado", "justificacion"}.
Reutiliza ClienteGemini (llm/cliente_llm.py): Vertex AI con ADC, thinking minimal, reintentos ante errores
pasajeros (5, 30 y 120 s) y costo estimado. Diferencias con los pipelines:
  - una respuesta invalida NO se vuelve a preguntar: queda su fila con 'error' (cada fila es una sola respuesta);
  - la semilla es --semilla + repeticion - 1 (la repeticion 1 usa 42, la del lote Gemini).

En modo csv se cuentan los tokens antes de enviar (count_tokens, no genera respuesta). Si superan el limite de
entrada del modelo, avisa y NO envia. Si el limite no se conoce, tampoco envia: hay que dar --limite-tokens.

Salidas: --salida (defecto: X1 para diag_*; si no, resultados_gemini/offline/<plantilla>.csv) (una fila por llamada; se agrega al final); al lado, <salida>_detalle.jsonl (prompt, respuesta
cruda y verificacion de cada evento) y eventos_reales.csv (conteos propios, una fila por corrida y corte).

  python -m llm.exploratorias.evaluar_offline --corrida <carpeta> [--modo resumen|csv] [--cortes 20 40 completa]
  opciones: --modelo, --repeticiones 5, --solo-contar (tokens y costo, sin llamar), --mostrar-prompt (sin red),
            --solo-eventos (solo los conteos propios, sin red)

Codigos de salida: 0 bien; 1 datos o argumentos; 2 falla de la API; 3 supera el limite de tokens (o se desconoce);
4 hubo respuestas invalidas.
"""
import argparse
import csv
import json
import os
import string
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO not in sys.path:
    sys.path.insert(0, REPO)
from llm import cliente_llm as cl  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402
from llm.exploratorias import eventos as ev  # noqa: E402

PLANTILLA = cl.PLANTILLA_P1                    # el mismo archivo que usa P1
HISTORICO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plantillas", "historico")
PLANTILLA_X1 = os.path.join(HISTORICO, "diag_1_original.txt")     # x1_v1: X1
SALIDA = os.path.join(REPO, "resultados_gemini", "x1", "evaluaciones.csv")
MODOS = ("resumen", "csv")
COMPLETA = "completa"
TOKENS_SALIDA_SUPUESTOS = 600          # solo para estimar el costo de una llamada que no se hace
_TEXTO = {"type": "string"}
ESQUEMA = {
    "type": "object",
    "properties": {
        "eventos": {"type": "array", "items": {
            "type": "object", "properties": {"tipo": _TEXTO, "evidencia": _TEXTO, "efecto": _TEXTO},
            "required": ["tipo", "evidencia", "efecto"]}},
        "diagnostico": _TEXTO, "deadline_recomendado": {"type": "integer"}, "justificacion": _TEXTO},
    "required": ["eventos", "diagnostico", "deadline_recomendado", "justificacion"],
}
COLUMNAS = ["fecha_utc", "corrida", "deadline_real_ms", "toneladas_reales", "duracion_real_min", "corte",
            "negociaciones_vistas", "modelo", "modo", "plantilla", "repeticion", "semilla", "eventos_citados",
            "eventos_n", "eventos_reales_n", "eventos_parciales_n", "eventos_refutados_n",
            "eventos_no_verificables_n", "diagnostico", "deadline_recomendado_ms", "direccion",
            "coherencia_direccion", "justificacion", "tokens_entrada", "tokens_salida", "tokens_thinking",
            "latencia_ms", "costo_usd_estimado", "reintentos_api", "error"]


class ClienteEvaluador(cl.ClienteGemini):
    """ClienteGemini con el esquema de respuesta de X1; la conexion, los reintentos y el costo son los mismos.
    de_pipeline = True: el esquema y la validacion de P1 ({"deadline_ms", "justificacion"})."""
    de_pipeline = False

    def configuracion(self):
        c = super().configuracion()
        c.response_json_schema = cl.ESQUEMA_RESPUESTA if self.de_pipeline else ESQUEMA
        return c

    def contar_tokens(self, prompt):
        """Tokens de entrada del prompt (count_tokens: no genera respuesta)."""
        cliente = self._sdk()

        def contar():
            try:
                return cliente.models.count_tokens(model=self.modelo, contents=prompt).total_tokens
            except Exception as e:                       # noqa: BLE001
                raise self._error_api(e)
        return self._con_reintentos_api(contar, etapa="count_tokens")[0]

    def limite_entrada(self):
        """input_token_limit que informa la API para el modelo, o None si no lo informa."""
        cliente = self._sdk()

        def obtener():
            try:
                return cliente.models.get(model=self.modelo).input_token_limit
            except Exception as e:                       # noqa: BLE001
                raise self._error_api(e)
        return self._con_reintentos_api(obtener, etapa="limite_entrada")[0]

    def evaluar(self, prompt):
        """Una respuesta del modelo -> {"datos" (validar), columnas de la llamada, "respuesta_cruda", ...}."""
        t0 = time.perf_counter()
        (texto, completa), reintentos = self._con_reintentos_api(
            lambda: self._llamar(prompt, self.timeout_s, None, None))
        latencia = round((time.perf_counter() - t0) * 1000, 3)
        m = self._metricas(completa) or {}
        datos, error = validar_pipeline(texto) if self.de_pipeline else validar(texto)
        return {"datos": datos,
                "tokens_entrada": m.get("tokens_prompt"), "tokens_salida": m.get("tokens_generados"),
                "tokens_thinking": m.get("tokens_thinking"), "latencia_ms": latencia,
                "costo_usd_estimado": m.get("costo_usd_estimado"), "reintentos_api": len(reintentos),
                "error": error, "de_pipeline": self.de_pipeline, "respuesta_cruda": texto, "metricas": m, "reintentos_detalle": reintentos}


def es_de_pipeline(plantilla):
    """True si la plantilla es de los pipelines ($resumen_json); False si es de diagnostico (bloques '@@')."""
    return "$resumen_json" in cl.leer_plantilla(plantilla)


def validar_pipeline(texto):
    """Como validar(), para la respuesta de los pipelines: usa la misma validacion que P1."""
    valor, just, _, motivo = cl.validar(texto)
    return {"eventos": None, "diagnostico": None, "deadline_recomendado": valor, "justificacion": just}, motivo


def validar(texto):
    """Respuesta cruda -> (datos con las cuatro claves, error o None). Una lista o un entero invalido queda en None."""
    vacio = {"eventos": None, "diagnostico": None, "deadline_recomendado": None, "justificacion": None}
    try:
        d = json.loads(texto)
    except (ValueError, TypeError) as e:
        return vacio, "la respuesta no es JSON valido (%s)" % e
    if not isinstance(d, dict):
        return vacio, "la respuesta no es un objeto JSON"
    datos, errores = {k: d.get(k) for k in vacio}, []
    lista = datos["eventos"]
    if not isinstance(lista, list) or not all(
            isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k].strip()
                                        for k in ("tipo", "evidencia", "efecto")) for x in lista):
        errores.append("eventos debe ser una lista de {tipo, evidencia, efecto} con texto")
        datos["eventos"] = None
    n = datos["deadline_recomendado"]
    if isinstance(n, bool) or not isinstance(n, int):
        errores.append("deadline_recomendado %r no es entero" % (n,))
        datos["deadline_recomendado"] = None
    elif not cl.MINIMO_MS <= n <= cl.TECHO_MS:
        errores.append("deadline_recomendado %d fuera de [%d, %d]" % (n, cl.MINIMO_MS, cl.TECHO_MS))
    for k in ("diagnostico", "justificacion"):
        if not isinstance(datos[k], str) or not datos[k].strip():
            errores.append("falta %s" % k)
    return datos, "; ".join(errores) or None


def leer_reales(carpeta):
    """Datos reales de la corrida, solo para el registro. ValueError si no tiene UN deadline."""
    with open(os.path.join(carpeta, "configuracion.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    with open(os.path.join(carpeta, "resumen_plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    if cfg.get("deadline_cambios"):
        raise ValueError("la corrida cambio de deadline en vivo (%s): no tiene un unico deadline real"
                         % cfg["deadline_cambios"])
    toneladas, ms = plan.get("toneladas_descargadas_en_turno"), plan.get("duracion_negociacion_inicial_ms")
    if cfg.get("deadline_ms") is None or toneladas is None or ms is None:
        raise ValueError("faltan deadline, toneladas o duracion en %s" % carpeta)
    return {"corrida": cfg.get("etiqueta") or os.path.basename(os.path.normpath(carpeta)),
            "deadline_real_ms": cfg["deadline_ms"], "toneladas_reales": toneladas,
            "duracion_real_min": round(ms / 60000.0, 2)}


def cortar(negs, corte):
    """Las primeras N negociaciones en el orden del archivo (el que ve el lector en vivo), o todas."""
    if corte == COMPLETA:
        return negs
    if corte >= len(negs):
        raise ValueError("el corte %d no es menor que las %d negociaciones de la corrida" % (corte, len(negs)))
    return negs[:corte]


def datos_de(carpeta, modo, leida, negs, corte):
    """Texto de los datos que ve el LLM. leida = rl.leer_corrida(carpeta); negs = cortar(...)."""
    if modo == "resumen":
        cfg, en_curso = leida["configuracion"], corte != COMPLETA
        ruta = rl._archivo_registro(carpeta, "messages.csv")
        if en_curso:
            respuestas = rl.respuestas_en_curso(ruta, negs)
        else:
            respuestas = rl.leer_respuestas(ruta, negs, leida["resumen_plan"].get("captura_plan")) if ruta else None
        r = rl.resumir(negs, cfg["deadline_ms"], escenario=cfg["escenario"], parametros=cfg["parametros"],
                       motivo_fin="en_curso" if en_curso else leida["resumen_plan"].get("motivo_fin_negociacion"),
                       fuente=rl.FORMATO_CRUDO, plan=None, respuestas=respuestas)
        if not en_curso:
            r["cobertura"]["minutos_transcurridos"] = None       # seria la duracion real de la corrida
        return rl.serializar(r)
    with open(rl._archivo_registro(carpeta, "negotiations.csv"), encoding="utf-8") as f:
        lineas = f.read().splitlines()
    return "\n".join([lineas[0]] + [lineas[x.fila] for x in negs])


def armar_prompt(plantilla, modo, deadline, datos):
    """Texto comun de la plantilla mas el bloque '@@ datos <modo>' del modo elegido. Las de los pipelines no tienen
    bloques y describen solo el resumen: con otro modo, ValueError."""
    if es_de_pipeline(plantilla) and modo != "resumen":
        raise ValueError("%s solo admite --modo resumen" % os.path.basename(plantilla))
    partes, actual = [], "comun"
    for linea in cl.leer_plantilla(plantilla).splitlines():
        if linea.startswith("@@ "):
            actual = linea[3:].strip()
        elif actual in ("comun", "datos " + modo):
            partes.append(linea)
    return string.Template("\n".join(partes).strip("\n") + "\n").substitute(
        deadline=deadline, minimo=cl.MINIMO_MS, techo=cl.TECHO_MS, tolerancia_ms=rl.TOLERANCIA_MS, datos=datos,
        deadline_actual=deadline, resumen_json=datos)


def guardar(salida, fila, detalle):
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    nuevo = not os.path.exists(salida)
    with open(salida, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            w.writeheader()
        w.writerow({k: "" if fila.get(k) is None else fila[k] for k in COLUMNAS})
    with open(os.path.splitext(salida)[0] + "_detalle.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(fila, **detalle), ensure_ascii=False) + "\n")


def comprobar_salida(salida):
    """ValueError si el CSV de salida ya existe con otras columnas (antes de gastar una llamada)."""
    if os.path.exists(salida):
        with open(salida, encoding="utf-8", newline="") as f:
            if next(csv.reader(f), None) != COLUMNAS:
                raise ValueError("%s tiene otras columnas: usa otra --salida" % salida)


def revisar_tokens(cliente, prompt, limite_manual=None):
    """Cuenta los tokens, informa y devuelve True si el prompt cabe en el limite de entrada del modelo."""
    tokens = cliente.contar_tokens(prompt)
    limite = limite_manual or cliente.limite_entrada()
    costo = cl.costo_gemini_usd(cliente.modelo, tokens, TOKENS_SALIDA_SUPUESTOS, 0)
    print("TOKENS de entrada: %d; limite del modelo: %s%s" % (
        tokens, limite or "desconocido", " (%.1f %% usado)" % (100.0 * tokens / limite) if limite else ""))
    print("COSTO estimado por llamada: %s (con %d tokens de salida supuestos)" % (
        "sin tarifa para %s" % cliente.modelo if costo is None else "USD %.6f" % costo, TOKENS_SALIDA_SUPUESTOS))
    if not limite:
        print("AVISO: la API no informa el limite de %s; indicalo con --limite-tokens" % cliente.modelo)
        return False
    if tokens > limite:
        print("AVISO: el prompt SUPERA el limite del modelo por %d tokens; no se envia" % (tokens - limite))
        return False
    return True


def tipo_corte(texto):
    if texto == COMPLETA:
        return texto
    n = int(texto)
    if n < 1:
        raise ValueError(texto)
    return n


def armar_fila(reales, corte, hechos, r):
    """(columnas que dependen de la respuesta, verificacion de cada evento citado)."""
    d = r["datos"]
    revisados = [ev.verificar(x, hechos) for x in d["eventos"] or []]
    estados = [x["estado"] for x in revisados]
    direccion, coherente = ev.coherencia(revisados, reales["deadline_real_ms"], d["deadline_recomendado"])
    fila = dict(reales, corte=corte, negociaciones_vistas=len(hechos.negs),
                eventos_citados=None if d["eventos"] is None else json.dumps(d["eventos"], ensure_ascii=False),
                eventos_n=len(revisados), eventos_reales_n=estados.count("real"),
                eventos_parciales_n=estados.count("parcial"), eventos_refutados_n=estados.count("refutado"),
                eventos_no_verificables_n=estados.count("no_verificable"), diagnostico=d["diagnostico"],
                deadline_recomendado_ms=d["deadline_recomendado"], direccion=direccion,
                coherencia_direccion=coherente, justificacion=d["justificacion"],
                **{k: v for k, v in r.items() if k in COLUMNAS})
    if r.get("de_pipeline"):                    # no se le piden eventos: no hay nada que contar ni contrastar
        fila.update({k: None for k in COLUMNAS if k.startswith("eventos_")}, coherencia_direccion=None)
    return fila, revisados


def main(argv=None, fabrica=ClienteEvaluador):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--corrida", required=True, help="carpeta de una corrida terminada")
    p.add_argument("--modo", choices=MODOS, default="resumen")
    p.add_argument("--cortes", nargs="+", type=tipo_corte, default=[COMPLETA], metavar="N",
                   help="primeras N negociaciones y/o 'completa' (defecto)")
    p.add_argument("--modelo", default="gemini-3.5-flash-lite")
    p.add_argument("--repeticiones", type=int, default=5)
    p.add_argument("--semilla", type=int, default=42, help="semilla de la repeticion 1 (despues +1 cada una)")
    p.add_argument("--proyecto", help="proyecto de GCP (defecto: GOOGLE_CLOUD_PROJECT)")
    p.add_argument("--plantilla", default=PLANTILLA)
    p.add_argument("--salida", help="defecto: ver Salidas")
    p.add_argument("--limite-tokens", type=int, help="limite de entrada del modelo, si la API no lo informa")
    p.add_argument("--solo-contar", action="store_true", help="cuenta tokens y estima el costo, sin llamar")
    p.add_argument("--mostrar-prompt", action="store_true", help="imprime el prompt y termina, sin red")
    p.add_argument("--solo-eventos", action="store_true", help="guarda solo los conteos propios, sin red")
    a = p.parse_args(argv)
    if a.repeticiones < 1:
        p.error("--repeticiones debe ser >= 1")
    if a.salida is None:                        # el CSV de X1 queda solo para las plantillas de diagnostico
        a.salida = SALIDA if not es_de_pipeline(a.plantilla) else os.path.join(
            REPO, "resultados_gemini", "offline", os.path.splitext(os.path.basename(a.plantilla))[0] + ".csv")
    ruta_eventos = os.path.join(os.path.dirname(os.path.abspath(a.salida)), "eventos_reales.csv")
    try:
        reales, leida = leer_reales(a.corrida), rl.leer_corrida(a.corrida)
        deadline = reales["deadline_real_ms"]
        cortes = [(c, cortar(leida["negociaciones"], c)) for c in a.cortes]
        prompts = {c: armar_prompt(a.plantilla, a.modo, deadline, datos_de(a.corrida, a.modo, leida, negs, c))
                   for c, negs in cortes}
        if a.mostrar_prompt:
            print("\n".join(prompts.values()))
            return 0
        comprobar_salida(a.salida)
        hechos = {}
        for c, negs in cortes:
            hechos[c] = ev.Hechos(negs, deadline, leida["configuracion"]["escenario"]["camiones"])
            fila = hechos[c].fila(reales["corrida"], c)
            ev.guardar(ruta_eventos, fila)
            if a.solo_eventos:
                print(json.dumps(fila, ensure_ascii=False))
        if a.solo_eventos:
            return 0
        cliente = fabrica(a.modelo, proyecto=a.proyecto, semilla=a.semilla, medir_costo=False)
        cliente.de_pipeline = es_de_pipeline(a.plantilla)
    except (OSError, ValueError, KeyError) as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 1
    version = os.path.splitext(os.path.basename(a.plantilla))[0]
    invalidas = no_caben = 0
    try:
        for corte, prompt in prompts.items():
            print("CORRIDA %s, modo %s, corte %s (%d negociaciones), deadline %s ms"
                  % (reales["corrida"], a.modo, corte, len(hechos[corte].negs), deadline))
            if (a.solo_contar or a.modo == "csv") and not revisar_tokens(cliente, prompt, a.limite_tokens):
                no_caben += 1
                continue
            for n in range(1, 1 if a.solo_contar else a.repeticiones + 1):
                cliente.semilla = a.semilla + n - 1
                fecha = cl._fecha_utc()
                r = cliente.evaluar(prompt)
                fila, revisados = armar_fila(reales, corte, hechos[corte], r)
                fila.update(fecha_utc=fecha, modelo=a.modelo, modo=a.modo, plantilla=version, repeticion=n,
                            semilla=cliente.semilla)
                guardar(a.salida, fila, {"prompt": prompt, "respuesta_cruda": r["respuesta_cruda"],
                                         "verificacion": revisados, "metricas": r["metricas"],
                                         "reintentos_detalle": r["reintentos_detalle"]})
                invalidas += r["error"] is not None
                print("[%d/%d] RESPUESTA CRUDA:\n%s" % (n, a.repeticiones, r["respuesta_cruda"]))
                print("VERIFICACION (no la ve el LLM):")
                for x in revisados:
                    print("  " + json.dumps(x, ensure_ascii=False))
                print("RESULTADO: " + json.dumps({k: fila.get(k) for k in COLUMNAS if k not in (
                    "eventos_citados", "diagnostico", "justificacion")}, ensure_ascii=False), flush=True)
    except cl.ErrorAPILLM as e:
        print("DETENIDO: %s" % e, file=sys.stderr)
        return 2
    return 3 if no_caben else 4 if invalidas else 0


if __name__ == "__main__":
    sys.exit(main())
