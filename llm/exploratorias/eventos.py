#!/usr/bin/env python3
"""X1: conteo propio de los eventos de la negociacion y verificacion de los que cita el LLM.

NADA de este modulo se le pasa al LLM: evaluar_offline.py lo usa solo para registrar.

EVENTOS (sobre las negociaciones vistas, es decir, hasta el corte)
  llega_deadline          duracion >= deadline - tolerancia (la misma definicion del resumen de P1)
  cierre_deadline         motivo "deadline cumplido. No hubieron propuestas"
  respuestas_incompletas  propuestas + rechazos < camiones: no todos alcanzaron a responder
  sin_propuesta_valida    motivo "No hubieron propuestas": todos respondieron y ninguno sirvio
  disconfirm              motivo "recibi Disconfirm"
  refuse_tras_request     motivo "recibi refuse despues de request"
  sin_ganador             cualquier motivo distinto de "recibi inform. ganador acepto"
  reintento_pala          la negociacion anterior de la misma pala termino sin ganador
  espera                  tiempos: duracion de las negociaciones y pausa entre dos seguidas de la misma pala

VERIFICACION de un evento citado. El tipo es texto libre (no se le dan categorias al LLM), asi que se clasifica
por palabras clave. Es una regla automatica y puede equivocarse: el detalle queda guardado para revisarlo a mano.
  real            la categoria ocurre y la evidencia trae un conversationId que la cumple, o una cifra igual al
                  conteo, porcentaje o tiempo real de ESA categoria (total, tramo o pala), sin ids falsos. Las
                  cifras que no calzan quedan en cifras_sin_respaldo (pueden ser de otro campo)
  parcial         parte de los conversationId citados la cumple y parte no
  refutado        la categoria no ocurre, o los conversationId no existen o no la cumplen
  no_verificable  tipo no reconocido, o evidencia sin cifras ni conversationId que se puedan comprobar

COHERENCIA de la direccion del cambio, usando solo los eventos 'real'. SUPUESTO de analisis, no un hecho del codigo:
  piden subir  llega_deadline, cierre_deadline, respuestas_incompletas (falto tiempo para responder)
  piden bajar  espera (se pierde tiempo esperando)
  los demas no piden ninguna direccion.
  coherente / incoherente / ambigua (hay eventos en los dos sentidos) / sin_base (cambia sin un evento que lo pida).
"""
import collections
import csv
import os
import re
import statistics
import unicodedata

from llm import resumen_logs as rl

SUBIR = ("llega_deadline", "cierre_deadline", "respuestas_incompletas")
BAJAR = ("espera",)
CATEGORIAS = ("llega_deadline", "cierre_deadline", "respuestas_incompletas", "sin_propuesta_valida", "disconfirm",
              "refuse_tras_request", "sin_ganador", "reintento_pala")
COLUMNAS = (["corrida", "deadline_ms", "corte", "negociaciones_vistas", "con_ganador_n"]
            + [c + s for c in CATEGORIAS for s in ("_n", "_pct")]
            + ["racha_max_sin_ganador", "pala_racha_max", "duracion_mediana_ms", "duracion_maxima_ms",
               "pausa_mediana_ms", "pausa_maxima_ms", "min_pala_en_negociaciones_sin_ganador",
               "espera_maxima_entre_ganadas_s"])
# Orden = prioridad: la primera regla que calza decide. Texto en minusculas, sin tildes y con '_' como espacio.
REGLAS = (
    ("cierre_deadline", r"cierre (por |de )?deadline|deadline cumplido"),
    ("disconfirm", r"disconfirm|desconfirm"),
    ("refuse_tras_request", r"refuse (despues|tras)|(rechaz\w*|refus\w*) (despues|tras|posterior\w*)"),
    ("respuestas_incompletas", r"respuestas? incomplet|no (todos|responden|respondieron)|"
                               r"(falta|ausencia) de respuesta|sin respuesta"),
    ("sin_propuesta_valida", r"sin (ninguna )?(propuesta|oferta)|no hubieron propuestas|"
                             r"ningun[ao]? (propuesta|oferta)|"
                             r"(falta|ausencia|escasez|carencia) de (propuesta|oferta)|"
                             r"propuestas? (no valida|invalida)|rechazo (masivo|total|general)"),
    ("reintento_pala", r"reintent|repetid|consecutiv|reiterad|repeticion"),
    ("llega_deadline", r"(llega\w*|alcanza\w*|agota\w*|venc\w*|cumpl\w*|hasta).{0,25}"
                       r"(deadline|hora limite|tiempo limite|plazo)|timeout|tiempo agotado|"
                       r"deadline (alcanzado|agotado|vencido)"),
    ("espera", r"espera|latencia|demora|lentitud|lenta|duracion|tiempo (muerto|ocioso|perdido|excesivo)"),
    ("sin_ganador", r"sin (ganador|acuerdo|exito|adjudica)|fallid|fracas|baja (tasa de )?(exito|adjudica|asigna)"),
)


def _normal(texto):
    t = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").replace("_", " ")


def clasificar(tipo, evidencia=""):
    """Categoria del evento segun su tipo; si el tipo no dice nada, segun la evidencia. None = no reconocida."""
    for texto in (_normal(tipo), _normal(evidencia)):
        for categoria, patron in REGLAS:
            if re.search(patron, texto):
                return categoria
    return None


class Hechos:
    """Lo que realmente paso en las negociaciones vistas."""

    def __init__(self, negs, deadline_ms, camiones, tolerancia_ms=rl.TOLERANCIA_MS):
        self.negs, self.deadline = list(negs), deadline_ms
        por_pala = collections.defaultdict(list)
        for x in sorted(self.negs, key=lambda x: (x.inicio_ms, x.fin_ms)):
            por_pala[x.pala].append(x)
        reintentos, self.pausas, self.rachas, self.entre_ganadas = set(), [], {}, []
        for pala, lista in por_pala.items():
            racha, ultima_ganada = 0, None
            self.rachas[pala] = 0
            for previa, x in zip([None] + lista, lista):
                if previa is not None:
                    self.pausas.append(x.inicio_ms - previa.fin_ms)
                    if previa.motivo != rl.MOTIVO_GANADOR:
                        reintentos.add(x.fila)
                if x.motivo == rl.MOTIVO_GANADOR:
                    if ultima_ganada is not None:
                        self.entre_ganadas.append(x.fin_ms - ultima_ganada)
                    ultima_ganada, racha = x.fin_ms, 0
                else:
                    racha += 1
                    self.rachas[pala] = max(self.rachas[pala], racha)
        self.cumple = {
            "llega_deadline": lambda x: x.duracion_ms >= deadline_ms - tolerancia_ms,
            "cierre_deadline": lambda x: x.motivo == rl.MOTIVO_CIERRE_DEADLINE,
            "respuestas_incompletas": lambda x: x.propuestas + x.rechazos < camiones,
            "sin_propuesta_valida": lambda x: x.motivo == rl.MOTIVO_SIN_PROPUESTAS,
            "disconfirm": lambda x: x.motivo == rl.MOTIVO_DISCONFIRM,
            "refuse_tras_request": lambda x: x.motivo == rl.MOTIVO_REFUSE_TRAS_REQUEST,
            "sin_ganador": lambda x: x.motivo != rl.MOTIVO_GANADOR,
            "reintento_pala": lambda x: x.fila in reintentos,
            "espera": lambda x: True,
        }
        n, t = len(self.negs), rl.TRAMOS
        self.grupos = ([self.negs] + [self.negs[(i * n) // t:((i + 1) * n) // t] for i in range(t)]
                       + list(por_pala.values()))
        self.por_id = collections.defaultdict(list)
        for x in self.negs:
            self.por_id[x.conversacion.split("-")[-1]].append(x)
        self.horas = {str(v) for x in self.negs for v in (x.inicio_ms, x.fin_ms)}

    def contar(self, categoria, negs=None):
        return sum(1 for x in (self.negs if negs is None else negs) if self.cumple[categoria](x))

    def cifras(self, categoria):
        """Cifras verdaderas de la categoria: conteo y porcentaje (total, tramos y palas), o tiempos en 'espera'."""
        out = set()
        for g in self.grupos:
            if not g:
                continue
            if categoria == "espera":
                d = [x.duracion_ms for x in g]
                out |= {statistics.median(d), max(d), min(d)}
                continue
            k = self.contar(categoria, g)
            out |= {k, round(100.0 * k / len(g), 1)}
            if categoria in ("sin_ganador", "reintento_pala"):           # se suele citar por su complemento
                ganadas = len(g) - self.contar("sin_ganador", g)
                out |= {ganadas, round(100.0 * ganadas / len(g), 1)}
        if categoria == "espera" and self.pausas:
            out |= {statistics.median(self.pausas), max(self.pausas)}
        if categoria == "reintento_pala":
            out |= set(self.rachas.values())
        return out

    def fila(self, corrida, corte):
        """Fila de eventos_reales.csv."""
        n, d = len(self.negs), [x.duracion_ms for x in self.negs]
        f = {"corrida": corrida, "deadline_ms": self.deadline, "corte": corte, "negociaciones_vistas": n,
             "con_ganador_n": n - self.contar("sin_ganador")}
        for c in CATEGORIAS:
            f[c + "_n"] = self.contar(c)
            f[c + "_pct"] = round(100.0 * f[c + "_n"] / n, 1)
        peor = max(sorted(self.rachas), key=self.rachas.get)
        perdido = sum(x.duracion_ms for x in self.negs if x.motivo != rl.MOTIVO_GANADOR)
        f.update(racha_max_sin_ganador=self.rachas[peor], pala_racha_max=peor,
                 duracion_mediana_ms=statistics.median(d), duracion_maxima_ms=max(d),
                 pausa_mediana_ms=statistics.median(self.pausas) if self.pausas else None,
                 pausa_maxima_ms=max(self.pausas) if self.pausas else None,
                 min_pala_en_negociaciones_sin_ganador=round(perdido / 60000.0, 2),
                 espera_maxima_entre_ganadas_s=round(max(self.entre_ganadas) / 1000.0, 1)
                 if self.entre_ganadas else None)
        return f


def _numeros(texto):
    """Cifras de la evidencia sin identificadores, horas ni numeros de tramo, con sus lecturas posibles."""
    t = re.sub(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(\.\d+)?|\bPA\d+|\bTruck\d+|\bCNP-\d+|\b\d{10,}\b", " ", texto)
    t = re.sub(r"(?i)\btramos?\W{0,4}\d+", " ", t)
    out = []
    for m in re.findall(r"\d+(?:[.,]\d+)?", t):
        lecturas = {float(m.replace(",", "."))}
        if re.fullmatch(r"\d{1,3}[.,]\d{3}", m):            # 1.397 o 1,397 = mil trescientos noventa y siete
            lecturas.add(float(re.sub(r"[.,]", "", m)))
        out.append((m, lecturas))
    return out


def verificar(evento, hechos):
    """Evento citado {"tipo", "evidencia", "efecto"} -> categoria, estado, motivo y lo que se comprobo."""
    evidencia = str(evento.get("evidencia", ""))
    cat = clasificar(evento.get("tipo", ""), evidencia)
    r = {"tipo": evento.get("tipo"), "categoria": cat, "estado": "no_verificable", "motivo": None,
         "ocurrencias_reales": None, "ids_ok": [], "ids_no_cumplen": [], "ids_inexistentes": [], "cifras_ok": [],
         "cifras_sin_respaldo": []}
    if cat is None:
        r["motivo"] = "tipo de evento no reconocido por las reglas"
        return r
    for pala, con_cnp, i in re.findall(r"(?:(PA\d+)\s+)?(CNP-)?\b(\d{13})\b", evidencia):
        filas = [x for x in hechos.por_id.get(i, []) if not pala or x.pala == pala]
        if not filas:
            if con_cnp or i not in hechos.horas:             # sin CNP- puede ser una hora copiada del CSV
                r["ids_inexistentes"].append(i)
        elif any(hechos.cumple[cat](x) for x in filas):
            r["ids_ok"].append(i)
        else:
            r["ids_no_cumplen"].append(i)
    ciertas = hechos.cifras(cat)
    for texto, lecturas in _numeros(evidencia):
        ok = any(abs(a - b) < 1e-6 for a in lecturas for b in ciertas)
        r["cifras_ok" if ok else "cifras_sin_respaldo"].append(texto)
    if cat != "espera":
        r["ocurrencias_reales"] = hechos.contar(cat)
    if r["ocurrencias_reales"] == 0:
        r.update(estado="refutado", motivo="no hay ninguna negociacion de esta categoria")
    elif r["ids_inexistentes"]:
        r.update(estado="refutado", motivo="cita conversationId que no estan en los datos")
    elif r["ids_no_cumplen"]:
        r.update(estado="parcial" if r["ids_ok"] else "refutado", motivo="cita filas que no cumplen la categoria")
    elif (r["ids_ok"] and cat != "espera") or any(float(c.replace(",", ".")) != 0 for c in r["cifras_ok"]):
        r.update(estado="real", motivo="evidencia comprobada")
    else:
        r["motivo"] = "la evidencia no trae cifras ni conversationId comprobables de esta categoria"
    return r


def coherencia(verificados, deadline_actual, recomendado):
    """(direccion, coherencia) del cambio segun los eventos con estado 'real'. (None, None) sin recomendacion."""
    if recomendado is None:
        return None, None
    direccion = "subir" if recomendado > deadline_actual else "bajar" if recomendado < deadline_actual else "mantener"
    reales = {v["categoria"] for v in verificados if v["estado"] == "real"}
    sube, baja = bool(reales & set(SUBIR)), bool(reales & set(BAJAR))
    if sube and baja:
        return direccion, "ambigua"
    if not sube and not baja:
        return direccion, "coherente" if direccion == "mantener" else "sin_base"
    return direccion, "coherente" if direccion == ("subir" if sube else "bajar") else "incoherente"


def guardar(ruta, fila):
    """Agrega o reemplaza la fila de (corrida, corte) en el CSV de eventos reales."""
    filas = []
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8", newline="") as f:
            filas = [x for x in csv.DictReader(f)
                     if (x["corrida"], x["corte"]) != (str(fila["corrida"]), str(fila["corte"]))]
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    with open(ruta + ".tmp", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas + [{k: "" if v is None else v for k, v in fila.items()}])
    os.replace(ruta + ".tmp", ruta)
