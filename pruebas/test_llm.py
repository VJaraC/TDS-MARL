"""Pruebas de las piezas comunes del componente LLM (carpeta llm/).

Datos sinteticos de resultado conocido; no levantan JADE ni necesitan Ollama.
Las pruebas con corridas reales se saltan si la variable de entorno
TDS_CORRIDAS no apunta a la carpeta con las corridas base (base_*/).

Uso (desde la raiz del repo):  python3 -m unittest pruebas.test_llm   (en Windows: python)
"""
import contextlib
import copy
import csv
import glob
import http.server
import io
import json
import math
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from llm import analisis_n_disparador as an  # noqa: E402
from llm import calibrar_disparador as cb  # noqa: E402
from llm import cliente_llm as cl  # noqa: E402
from llm import comparar_modelos as cm  # noqa: E402
from llm import disparador as dp  # noqa: E402
from llm import medicion_costo as mc  # noqa: E402
from llm import prueba_aviso_arranque as pa  # noqa: E402
from llm import resumen_logs as rl  # noqa: E402

ENCABEZADO_CRUDO = ("timestamp,agent,inicioNegociacion,finNegociacion,conversationId,content, duracion, "
                    "ganador, proposesRecibidas, refusesRecibidas, informRecibidos, cancelRecibidos, t_sim_ms")
ENCABEZADO_INICIAL = "pala,inicio,fin,duracion_ms,propuestas,rechazos,ganador,acepto,motivo_cierre,id_conversacion"
ENCABEZADO_MENSAJES = "timestamp,agent,agentAction,sender,receivers,performative,conversationId,content,t_sim_ms"

T0 = 1796061156796          # 2026-11-30 14:52:36.796 en Chile (fuera de cambios de hora)
G = rl.MOTIVO_GANADOR
SP = rl.MOTIVO_SIN_PROPUESTAS
CD = rl.MOTIVO_CIERRE_DEADLINE
DC = rl.MOTIVO_DISCONFIRM
RF = rl.MOTIVO_REFUSE_TRAS_REQUEST
SC = rl.MOTIVO_SIN_COMPATIBLES


def fecha_local(ms):
    """Mismo formato que EstadisticasPlanInicial.fecha (zona horaria de este PC)."""
    return datetime.fromtimestamp(ms // 1000).strftime("%Y-%m-%d %H:%M:%S.") + "%03d" % (ms % 1000)


def neg(pala, inicio, dur, motivo, ganador=None, propuestas=0, rechazos=0, t_sim=-1, i=0):
    """Negociacion sintetica; inicio relativo a T0 (ms)."""
    ini = T0 + inicio
    return rl.Negociacion(pala=pala, inicio_ms=ini, fin_ms=ini + dur, duracion_ms=dur,
                          conversacion="%s CNP-%d" % (pala, i), motivo=motivo, ganador=ganador,
                          propuestas=propuestas, rechazos=rechazos, t_sim_ms=t_sim,
                          marca=fecha_local(ini + dur), fila=i + 1)


def linea_cruda(n):
    return ",".join([n.marca, n.pala, str(n.inicio_ms), str(n.fin_ms), n.conversacion, n.motivo,
                     str(n.duracion_ms), n.ganador or "null", str(n.propuestas), str(n.rechazos),
                     "1" if n.motivo == G else "0", "0", str(n.t_sim_ms)])


def linea_inicial(n):
    return ",".join([n.pala, fecha_local(n.inicio_ms), fecha_local(n.fin_ms), str(n.duracion_ms),
                     str(n.propuestas), str(n.rechazos), n.ganador or "",
                     "true" if n.motivo == G else "false", n.motivo, n.conversacion])


def leer_json(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def escribir(ruta, encabezado, lineas, salto_final=True):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        f.write(encabezado + "\n" + "\n".join(lineas) + ("\n" if salto_final and lineas else ""))


def negociaciones_ejemplo():
    """12 negociaciones de 3 palas, con todos los motivos, en orden de cierre."""
    datos = [
        ("PA01", 0, 3000, G, "Truck1", 3, 1), ("PA02", 0, 5000, DC, "Truck2", 2, 1),
        ("PA03", 0, 3500, SP, None, 0, 15), ("PA01", 4000, 4990, CD, None, 0, 15),
        ("PA02", 6000, 4989, RF, "Truck0", 1, 2), ("PA03", 6000, 3600, SP, None, 0, 15),
        ("PA01", 10000, 3700, SC, None, 1, 0), ("PA02", 12000, 5010, G, "Truck4", 2, 0),
        ("PA03", 12000, 3800, SP, None, 0, 15), ("PA01", 15000, 3900, SP, None, 0, 15),
        ("PA02", 18000, 4000, SP, None, 0, 15), ("PA03", 18000, 5000, DC, "Truck5", 1, 1),
    ]
    return [neg(p, i, d, m, g, pr, re, i=k) for k, (p, i, d, m, g, pr, re) in enumerate(datos)]


class Temporal(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="test_llm_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def ruta(self, *partes):
        return os.path.join(self.dir, *partes)


# ── Pieza 1: resumen de logs ────────────────────────────────────────────────

class FormatosYLectura(Temporal):

    def test_detecta_formatos_y_recorta_espacios_del_encabezado(self):
        self.assertEqual(rl.detectar_formato(ENCABEZADO_CRUDO), rl.FORMATO_CRUDO)
        self.assertEqual(rl.detectar_formato(ENCABEZADO_INICIAL + "\r\n"), rl.FORMATO_INICIAL)
        with self.assertRaises(ValueError):
            rl.detectar_formato("a,b,c")

    def test_los_dos_formatos_dan_el_mismo_resumen(self):
        negs = negociaciones_ejemplo()
        escribir(self.ruta("crudo.csv"), ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs])
        escribir(self.ruta("inicial.csv"), ENCABEZADO_INICIAL, [linea_inicial(n) for n in negs])
        a = rl.leer_negociaciones(self.ruta("crudo.csv"))
        b = rl.leer_negociaciones(self.ruta("inicial.csv"))
        self.assertEqual(len(a), 12)
        campos = ("pala", "inicio_ms", "fin_ms", "duracion_ms", "conversacion", "motivo", "ganador",
                  "propuestas", "rechazos")
        for x, y in zip(a, b):
            self.assertEqual([getattr(x, c) for c in campos], [getattr(y, c) for c in campos])
        ra = rl.resumir(a, 5000, tramos=3, ultimas_k=2)
        rb = rl.resumir(b, 5000, tramos=3, ultimas_k=2)
        ra.pop("fuente"), rb.pop("fuente")
        self.assertEqual(ra, rb)

    def test_ganador_null_y_vacio_son_none(self):
        negs = negociaciones_ejemplo()
        escribir(self.ruta("c.csv"), ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs])
        self.assertIsNone(rl.leer_negociaciones(self.ruta("c.csv"))[2].ganador)

    def test_motivo_con_coma_no_rompe_las_columnas(self):
        n = neg("PA01", 0, 3000, "motivo, con coma", propuestas=4)
        escribir(self.ruta("c.csv"), ENCABEZADO_CRUDO, [linea_cruda(n)])
        x = rl.leer_negociaciones(self.ruta("c.csv"))[0]
        self.assertEqual((x.motivo, x.propuestas, x.duracion_ms, x.t_sim_ms), ("motivo, con coma", 4, 3000, -1))

    def test_filtro_de_fase_inicial(self):
        negs = negociaciones_ejemplo()
        lineas = [linea_cruda(n) for n in negs]
        lineas.insert(3, linea_cruda(neg("PA09", 1000, 3000, G, "Truck9", t_sim=125000, i=99)))   # turno en curso
        lineas.append("fila,rota")
        escribir(self.ruta("c.csv"), ENCABEZADO_CRUDO, lineas)
        captura = negs[9].fin_ms                     # las dos ultimas terminan despues
        lector = rl.LectorIncremental(self.ruta("c.csv"), captura_ms=captura)
        vistas = lector.leer_nuevas()
        self.assertEqual([n.conversacion for n in vistas], [n.conversacion for n in negs[:10]])
        self.assertEqual((lector.filas_leidas, lector.filas_filtradas, lector.filas_malas), (14, 3, 1))
        todas = rl.leer_negociaciones(self.ruta("c.csv"), solo_fase_inicial=False)
        self.assertEqual(len(todas), 13)

    def test_lectura_incremental_con_linea_cortada(self):
        negs = negociaciones_ejemplo()
        lineas = [linea_cruda(n) for n in negs]
        ruta = self.ruta("vivo.csv")
        lector = rl.LectorIncremental(ruta)
        self.assertEqual(lector.leer_nuevas(), [])                 # todavia no existe
        with open(ruta, "w", encoding="utf-8", newline="") as f:
            f.write(ENCABEZADO_CRUDO[:20])                          # encabezado a medias
        self.assertEqual(lector.leer_nuevas(), [])
        with open(ruta, "a", encoding="utf-8", newline="") as f:
            f.write(ENCABEZADO_CRUDO[20:] + "\n" + lineas[0] + "\n" + lineas[1] + "\n" + lineas[2][:37])
        self.assertEqual([n.conversacion for n in lector.leer_nuevas()], [negs[0].conversacion, negs[1].conversacion])
        self.assertEqual(lector.leer_nuevas(), [])                 # la linea cortada no se entrega
        with open(ruta, "a", encoding="utf-8", newline="") as f:
            f.write(lineas[2][37:] + "\r\n" + lineas[3] + "\n")
        nuevas = lector.leer_nuevas()
        self.assertEqual([n.conversacion for n in nuevas], [negs[2].conversacion, negs[3].conversacion])
        self.assertEqual(nuevas[0], rl.parsear_linea(lineas[2], rl.FORMATO_CRUDO, 3))
        self.assertEqual((lector.filas_leidas, lector.filas_malas), (4, 0))
        self.assertEqual(lector.posicion, os.path.getsize(ruta))

    def test_archivo_que_se_achica_se_lee_de_nuevo(self):
        negs = negociaciones_ejemplo()
        ruta = self.ruta("vivo.csv")
        escribir(ruta, ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs])
        lector = rl.LectorIncremental(ruta)
        self.assertEqual(len(lector.leer_nuevas()), 12)
        escribir(ruta, ENCABEZADO_CRUDO, [linea_cruda(negs[0])])     # corrida nueva
        self.assertEqual(len(lector.leer_nuevas()), 1)
        self.assertEqual(lector.reinicios, 1)
        self.assertTrue(lector.avisos)


class Resumen(unittest.TestCase):

    def setUp(self):
        self.negs = negociaciones_ejemplo()
        self.r = rl.resumir(self.negs, 5000, escenario={"archivo": "x.owl", "palas": 3, "camiones": 15})

    def test_totales_conocidos(self):
        t = self.r["totales"]
        # 12 negociaciones: 2 ganador, 5 sin propuestas, 1 cierre deadline, 2 disconfirm, 1 refuse, 1 sin compatibles.
        self.assertEqual(t["pct_con_ganador"], round(100 * 2 / 12, 1))
        self.assertEqual(t["pct_todos_responden_sin_propuesta_valida"], round(100 * 5 / 12, 1))
        self.assertEqual(t["pct_cierre_deadline"], round(100 * 1 / 12, 1))
        self.assertEqual(t["pct_disconfirm"], round(100 * 2 / 12, 1))
        self.assertEqual(t["pct_refuse_tras_request"], round(100 * 1 / 12, 1))
        self.assertEqual(t["pct_sin_compatibles"], round(100 * 1 / 12, 1))
        # Llegan al deadline (>= 4990): 5000, 4990, 5010, 5000 (4989 no).
        self.assertEqual(t["pct_llega_deadline"], round(100 * 4 / 12, 1))
        self.assertEqual(t["duracion_mediana_ms"], 3950)      # (3900 + 4000) / 2
        self.assertEqual(t["duracion_maxima_ms"], 5010)
        self.assertEqual(t["propuestas_promedio"], round(10 / 12, 2))
        self.assertEqual(t["por_motivo"], {CD: 1, SP: 5, SC: 1, DC: 2, G: 2, RF: 1})
        self.assertEqual(sum(t["por_motivo"].values()), 12)

    def test_tolerancia_configurable(self):
        r = rl.resumir(self.negs, 5000, tolerancia_ms=11)     # ahora tambien 4989
        self.assertEqual(r["totales"]["pct_llega_deadline"], round(100 * 5 / 12, 1))
        r = rl.resumir(self.negs, 5000, tolerancia_ms=0)      # solo 5000, 5010, 5000
        self.assertEqual(r["totales"]["pct_llega_deadline"], round(100 * 3 / 12, 1))

    def test_tramos_por_orden_del_archivo(self):
        tr = self.r["tramos"]
        self.assertEqual([x["negociaciones"] for x in tr], [4, 4, 4])
        self.assertEqual(tr[0]["pct_con_ganador"], 25.0)       # G, DC, SP, CD
        self.assertEqual(tr[0]["pct_llega_deadline"], 50.0)    # 5000 y 4990
        self.assertEqual(tr[0]["pct_cierre_deadline"], 25.0)
        self.assertEqual(tr[1]["pct_todos_responden_sin_propuesta_valida"], 25.0)    # RF, SP, SC, G
        self.assertEqual(tr[1]["duracion_mediana_ms"], 4344.5)  # ordenadas 3600 3700 4989 5010
        self.assertEqual(tr[2]["pct_disconfirm"], 25.0)
        self.assertEqual(set(tr[0]), {"tramo", "negociaciones", "pct_con_ganador", "pct_todos_responden_sin_propuesta_valida",
                                      "pct_llega_deadline", "pct_cierre_deadline", "pct_disconfirm",
                                      "duracion_mediana_ms"})
        r5 = rl.resumir(self.negs, 5000, tramos=5)               # 12 / 5: 2, 2, 3, 2, 3
        self.assertEqual([x["negociaciones"] for x in r5["tramos"]], [2, 2, 3, 2, 3])

    def test_tramos_vacios_quedan_en_null(self):
        r = rl.resumir(self.negs[:2], 5000, tramos=3)
        self.assertEqual([x["negociaciones"] for x in r["tramos"]], [0, 1, 1])
        self.assertIsNone(r["tramos"][0]["pct_con_ganador"])
        self.assertIsNone(r["tramos"][0]["duracion_mediana_ms"])
        vacio = rl.resumir([], 5000)
        self.assertEqual(vacio["cobertura"], {"negociaciones_vistas": 0, "minutos_transcurridos": None})
        self.assertIsNone(vacio["totales"]["pct_con_ganador"])
        json.dumps(vacio)

    def test_desglose_por_pala(self):
        pp = self.r["por_pala"]
        self.assertEqual(list(pp), ["PA01", "PA02", "PA03"])
        self.assertEqual(pp["PA01"], {"negociaciones": 4, "pct_con_ganador": 25.0, "pct_llega_deadline": 25.0})
        self.assertEqual(pp["PA02"], {"negociaciones": 4, "pct_con_ganador": 25.0, "pct_llega_deadline": 50.0})

    def test_cobertura_y_fin_de_la_ultima_fila(self):
        # Inversion de 3 ms: la ultima fila termina antes que la penultima.
        negs = self.negs[:-1] + [neg("PA03", 18000, 3000, SP, i=50)]
        negs[-2] = neg("PA02", 18000, 3003, SP, i=51)
        r = rl.resumir(negs, 5000)
        self.assertEqual(rl.fin_ultima_ms(negs), T0 + 21000)
        self.assertEqual(r["cobertura"]["minutos_transcurridos"], round(21003 / 60000.0, 1))
        self.assertEqual(r["cobertura"]["negociaciones_vistas"], 12)

    def test_ultimas_k(self):
        self.assertEqual(self.r["ultimas_filas"], [])
        r = rl.resumir(self.negs, 5000, ultimas_k=2)
        self.assertEqual([x["motivo"] for x in r["ultimas_filas"]], [SP, DC])
        self.assertEqual(set(r["ultimas_filas"][0]), {"pala", "inicio_ms", "fin_ms", "duracion_ms", "motivo",
                                                       "ganador", "propuestas", "rechazos"})

    def test_formato_y_tamano(self):
        r = self.r
        self.assertEqual(list(r), ["version_resumen", "fuente", "deadline_ms", "escenario", "parametros_negociacion",
                                   "motivo_fin_negociacion", "plan", "cobertura", "totales", "respuestas_camiones",
                                   "tramos", "por_pala", "mensajes", "ultimas_filas"])
        self.assertEqual(r["version_resumen"], 4)
        self.assertEqual(r["motivo_fin_negociacion"], "en_curso")
        self.assertIsNone(r["plan"])                       # en vivo (sin plan) vale null
        self.assertIsNone(r["mensajes"])
        texto = rl.serializar(r)
        self.assertEqual(json.loads(texto), r)
        t = rl.tamano_resumen(r)
        self.assertEqual(t["caracteres"], len(texto))
        self.assertEqual(t["tokens_estimados"], math.ceil(len(texto) / 3.5))


class Mensajes(Temporal):

    def test_cuenta_filas_send_por_performative_con_corte(self):
        def fila(seg, accion, perf, tsim="-1"):
            return ",".join(["2026-11-30 14:52:%02d.000" % seg, "PA01", accion, "PA01", "Truck1 Truck2",
                             perf, "PA01 CNP-1", "contenido, con coma", tsim])
        filas = [fila(1, "SEND", "CFP"), fila(1, "RECEIVE", "CFP"), fila(2, "SEND", "REFUSE"),
                 fila(2, " Iniciando negociacion", "sin performative"), fila(3, "SEND", "PROPOSE", "500"),
                 fila(4, "SEND", "REQUEST"), fila(5, "SEND", "CFP")]
        ruta = self.ruta("m.csv")
        escribir(ruta, ENCABEZADO_MENSAJES, filas[:5] + [filas[5][:10]], salto_final=False)
        lm = rl.LectorMensajes(ruta)
        self.assertEqual(lm.contar("2026-11-30 14:52:01.999"),
                         {"envios_por_performative": {"CFP": 1}, "envios_total": 1})
        with open(ruta, "a", encoding="utf-8", newline="") as f:
            f.write(filas[5][10:] + "\n" + filas[6] + "\n")
        self.assertEqual(lm.contar("2026-11-30 14:52:04.000"),
                         {"envios_por_performative": {"CFP": 1, "REFUSE": 1, "REQUEST": 1}, "envios_total": 3})
        self.assertEqual(lm.contar(), {"envios_por_performative": {"CFP": 2, "REFUSE": 1, "REQUEST": 1},
                                       "envios_total": 4})


def armar_corrida(carpeta, negs, extra_crudo=(), escenario="datosShovelTrucksPequeno.owl", deadline_ms=5000):
    """Carpeta de corrida sintetica con la misma estructura que corridas/<etiqueta>/. Devuelve la captura (ms)."""
    os.makedirs(os.path.join(carpeta, "registros_negociacion"))
    cfg = {"escenario": escenario, "palas": 3, "camiones": 15, "deadline_ms": deadline_ms,
           "pesos_seleccion_pala": {"w_espera_pala": 2.0, "w_viaje_vacio": 1.0, "w_viaje_cargado": 1.0,
                                    "w_espera_descarga": 1.5, "w_capacidad": 1000.0},
           "paso_reoferta_ms": 60000, "umbral_confirmacion_ms": 60000, "prob_disconfirm": 0.5,
           "tope_negociacion_min": None, "origen_parametros": {"deadline_ms": "codigo"}, "git_commit": "abc"}
    captura = max(n.fin_ms for n in negs) + 1
    plan = {"motivo_fin_negociacion": "negociacion_completa", "corrida_valida": True,
            "captura_plan": fecha_local(captura),
            "inicio_primera_negociacion": fecha_local(min(n.inicio_ms for n in negs)),
            "negociaciones_total": len(negs), "toneladas_descargadas_en_turno": 25752,
            "toneladas_planificadas_en_turno": 27625, "ciclos_planificados_en_turno": 86, "solapes_total": 0}
    with open(os.path.join(carpeta, "configuracion.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    with open(os.path.join(carpeta, "resumen_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f)
    escribir(os.path.join(carpeta, "registros_negociacion", "PequenoSinRLnegotiations.csv"), ENCABEZADO_CRUDO,
             [linea_cruda(n) for n in negs] + list(extra_crudo))
    escribir(os.path.join(carpeta, "negociacion_inicial.csv"), ENCABEZADO_INICIAL, [linea_inicial(n) for n in negs])
    mensajes = [",".join([n.marca, n.pala, "SEND", n.pala, "", "CFP", n.conversacion, "x", "-1"]) for n in negs]
    escribir(os.path.join(carpeta, "registros_negociacion", "PequenoSinRLmessages.csv"), ENCABEZADO_MENSAJES,
             mensajes)
    return captura


class Corrida(Temporal):
    """Carpeta de corrida sintetica con la misma estructura que corridas/<etiqueta>/."""

    def armar(self, negs, extra_crudo=()):
        return armar_corrida(self.dir, negs, extra_crudo)

    def test_resumen_de_corrida_crudo_igual_a_inicial(self):
        negs = negociaciones_ejemplo()
        despues = neg("PA01", 30000, 3000, G, "Truck1", i=77)     # termina despues de la captura
        self.armar(negs, extra_crudo=[linea_cruda(despues)])
        a = rl.resumir_corrida(self.dir)
        b = rl.resumir_corrida(self.dir, formato=rl.FORMATO_INICIAL)
        self.assertEqual((a["fuente"], b["fuente"]), ("crudo", "inicial"))
        a.pop("fuente"), b.pop("fuente")
        self.assertEqual(a, b)
        self.assertEqual(a["cobertura"]["negociaciones_vistas"], 12)
        self.assertEqual(a["motivo_fin_negociacion"], "negociacion_completa")
        self.assertEqual(a["parametros_negociacion"]["peso_capacidad"], 1000.0)
        self.assertIsNone(a["parametros_negociacion"]["origen"]["prob_disconfirm"])
        self.assertEqual(a["escenario"], {"archivo": "datosShovelTrucksPequeno.owl", "palas": 3, "camiones": 15})

    def test_captura_sin_depender_de_la_zona_horaria(self):
        # resumen_plan.json escrito en distintas zonas horarias: la captura en epoch ms no cambia.
        negs = negociaciones_ejemplo()
        captura = negs[-1].fin_ms + 1
        for desfase_horas in (-3, 0, 9, 5.5):
            def texto(ms):
                d = datetime.fromtimestamp((ms + desfase_horas * 3600000) / 1000.0, timezone.utc)
                return d.replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S.") + "%03d" % (ms % 1000)
            plan = {"captura_plan": texto(captura), "inicio_primera_negociacion": texto(negs[0].inicio_ms)}
            self.assertEqual(rl.captura_ms_desde_resumen(plan, negs), captura)
        self.assertIsNone(rl.captura_ms_desde_resumen({}, negs))

    def test_corte_por_fraccion_de_filas_y_mensajes(self):
        negs = negociaciones_ejemplo()
        self.armar(negs)
        r = rl.resumir_corrida(self.dir, fraccion=0.25, mensajes=True)
        self.assertEqual(r["cobertura"]["negociaciones_vistas"], 3)
        self.assertEqual(r["motivo_fin_negociacion"], "en_curso")
        # Los mensajes se cortan por timestamp <= el de la ultima negociacion vista (la 3a,
        # que termina antes que la 2a): entran los de la 1a y la 3a.
        self.assertEqual(r["mensajes"], {"envios_por_performative": {"CFP": 2}, "envios_total": 2})
        completo = rl.resumir_corrida(self.dir, mensajes=True)
        self.assertEqual(completo["mensajes"]["envios_total"], 12)

    def test_bloque_plan_copiado_de_resumen_plan(self):
        self.armar(negociaciones_ejemplo())
        completo = rl.resumir_corrida(self.dir)
        # Solo los cuatro campos, copiados tal cual (toneladas_planificadas_en_turno no entra).
        self.assertEqual(completo["plan"], {"toneladas_descargadas_en_turno": 25752, "ciclos_planificados_en_turno": 86,
                                            "solapes_total": 0, "corrida_valida": True})
        self.assertEqual(list(completo)[6], "plan")             # despues de motivo_fin_negociacion
        self.assertIsNone(rl.resumir_corrida(self.dir, fraccion=0.25)["plan"])      # en curso: null
        self.assertIsNone(rl.resumir_corrida(self.dir, fraccion=0.05)["plan"])
        self.assertEqual(rl.resumir_corrida(self.dir, formato=rl.FORMATO_INICIAL)["plan"], completo["plan"])
        # Corrida antigua sin esos campos: quedan en null; nada se calcula.
        self.assertEqual(rl.bloque_plan({"corrida_valida": False}),
                         {"toneladas_descargadas_en_turno": None, "ciclos_planificados_en_turno": None,
                          "solapes_total": None, "corrida_valida": False})
        self.assertEqual(rl.resumir([], 5000, plan={"x": 1})["plan"], {"x": 1})

    def test_tiempo_de_respuesta_de_los_camiones(self):
        base = neg("PA01", 0, 5, CD, i=1)
        n = base._replace(fin_ms=base.inicio_ms + 5, duracion_ms=5)
        self.armar([n])
        ruta = os.path.join(self.dir, "registros_negociacion", "PequenoSinRLmessages.csv")

        def fila(ms, agente, accion, emisor, perf, horas=0, conv=n.conversacion):
            return ",".join([fecha_local(n.inicio_ms + ms + horas * 3600000), agente, accion, emisor, "", perf, conv,
                             "x", "-1"])
        for horas in (0, 3):                                  # messages.csv escrito en otra zona horaria
            filas = [fila(1, "PA01", "SEND", "PA01", "CFP", horas),
                     fila(4, "PA01", "RECEIVE", "Truck1", "PROPOSE", horas),        # a tiempo: 3 ms
                     fila(50, "Truck2", "SEND", "Truck2", "REFUSE", horas),         # no cuenta: es el envio
                     fila(101, "PA01", "RECEIVE", "Truck2", "REFUSE", horas),       # tarde: 100 ms
                     fila(201, "PA01", "RECEIVE", "Truck1", "REFUSE", horas),       # segunda respuesta: no cuenta
                     fila(301, "PA01", "RECEIVE", "Truck3", "PROPOSE", horas),      # tarde: 300 ms
                     fila(9, "PA01", "RECEIVE", "Truck4", "PROPOSE", horas, "otra")]
            escribir(ruta, ENCABEZADO_MENSAJES, filas)
            r = rl.leer_respuestas(ruta, [n])
            self.assertEqual(r, {"descripcion": rl.DESCRIPCION_RESPUESTAS, "respuestas": 3, "tiempo_mediana_ms": 100,
                                 "tiempo_p90_ms": 300, "tiempo_maximo_ms": 300, "pct_despues_del_cierre": 66.7})
            hasta = rl.leer_respuestas(ruta, [n], fecha_local(n.inicio_ms + 101 + horas * 3600000))
            self.assertEqual((hasta["respuestas"], hasta["tiempo_maximo_ms"]), (2, 100))
        self.assertIsNone(rl.leer_respuestas(ruta + ".no", [n]))
        self.assertIsNone(rl.respuestas_en_curso(None, [n]))
        self.assertIsNone(rl.respuestas_en_curso(ruta, []))
        self.assertEqual(rl.resumir_corrida(self.dir)["respuestas_camiones"]["respuestas"], 0)

    def test_linea_de_comandos(self):
        self.armar(negociaciones_ejemplo())
        salida, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            self.assertEqual(rl.main([self.dir, "--compacto", "--tamano", "--fraccion", "0.5"]), 0)
        r = json.loads(salida.getvalue())
        self.assertEqual(r["cobertura"]["negociaciones_vistas"], 6)
        self.assertIn("tokens", error.getvalue())
        crudo = glob.glob(self.ruta("registros_negociacion", "*negotiations.csv"))[0]
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            rl.main([crudo, "--deadline", "5000", "--tramos", "2"])
        self.assertEqual(len(json.loads(salida.getvalue())["tramos"]), 2)


# ── Pieza 2: disparador, monitor y calibracion ──────────────────────────────

def negs_con_eventos(banderas, tipo):
    """Una negociacion por bandera; 1 = evento del tipo pedido, 0 = otra cosa (ver hacer)."""
    hacer = {
        "llega": lambda e: dict(dur=4990 if e else 4989, motivo=SP),
        "cierre": lambda e: dict(dur=4995 if e else 3500, motivo=CD if e else SP),
        "sin_ganador": lambda e: dict(dur=3500, motivo=SP if e else G),
        "disconfirm": lambda e: dict(dur=3500, motivo=DC if e else SP),
    }[tipo]
    out = []
    for i, e in enumerate(banderas):
        h = hacer(e)
        out.append(neg("PA%02d" % (i % 3 + 1), i * 1000, h["dur"], h["motivo"],
                       "Truck1" if h["motivo"] == G else None, i=i))
    return out


BANDERAS = [1, 0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 1]
# ventana 4: eventos en la ventana al ver n = 4..16 -> 1 1 1 1 2 2 2 2 1 0 1 2 3


class Reglas(unittest.TestCase):

    def disparos(self, config, negs, deadline_ms=5000):
        return [d["n_vistas"] for d in dp.reproducir(dp.crear_regla(config, deadline_ms=deadline_ms), negs)]

    def test_cada_n(self):
        negs = negociaciones_ejemplo() * 3                          # 36
        self.assertEqual(self.disparos({"regla": "cada_n", "n": 10}, negs), [10])
        self.assertEqual(self.disparos({"regla": "cada_n", "n": 10, "max_disparos": None}, negs), [10, 20, 30])
        self.assertEqual(self.disparos({"regla": "cada_n", "n": 10, "max_disparos": None, "calentamiento": 15},
                                       negs), [20, 30])
        self.assertEqual(self.disparos({"regla": "cada_n", "n": 1, "max_disparos": 4, "espera": 5}, negs),
                         [1, 6, 11, 16])

    def test_cada_regla_de_tasa_se_dispara_exactamente_cuando_debe(self):
        for regla, tipo in (("tasa_llega_deadline", "llega"), ("tasa_cierre_deadline", "cierre"),
                            ("tasa_sin_ganador", "sin_ganador"), ("tasa_disconfirm", "disconfirm")):
            with self.subTest(regla=regla):
                negs = negs_con_eventos(BANDERAS, tipo)
                base = {"regla": regla, "ventana": 4}
                # > 0.25 estricto: 2 eventos de 4 -> la primera vez en n = 8.
                self.assertEqual(self.disparos(dict(base, umbral=0.25), negs), [8])
                self.assertEqual(self.disparos(dict(base, umbral=0.24), negs), [4])       # 1 de 4 ya basta
                self.assertEqual(self.disparos(dict(base, umbral=0.5), negs), [16])       # 3 de 4
                self.assertEqual(self.disparos(dict(base, umbral=0.75), negs), [])
                # calentamiento: no se evalua antes de ver K negociaciones.
                self.assertEqual(self.disparos(dict(base, umbral=0.25, calentamiento=10), negs), [10])
                self.assertEqual(self.disparos(dict(base, umbral=0.25, calentamiento=12), negs), [15])
                # maximo de disparos y espera.
                self.assertEqual(self.disparos(dict(base, umbral=0.25, max_disparos=None), negs),
                                 [8, 9, 10, 11, 15, 16])
                self.assertEqual(self.disparos(dict(base, umbral=0.25, max_disparos=3), negs), [8, 9, 10])
                self.assertEqual(self.disparos(dict(base, umbral=0.25, max_disparos=None, espera=3), negs),
                                 [8, 11, 15])

    def test_ventana_llena(self):
        negs = negs_con_eventos([1] * 10, "disconfirm")
        self.assertEqual(self.disparos({"regla": "tasa_disconfirm", "ventana": 6, "umbral": 0.0}, negs), [6])
        r = dp.crear_regla({"regla": "tasa_disconfirm", "ventana": 6, "umbral": 0.0})
        r.actualizar(negs[:5])
        self.assertIsNone(r.tasa())
        self.assertEqual(r.condicion()[:2], (False, "ventana incompleta"))

    def test_tolerancia_de_llega_deadline(self):
        negs = negs_con_eventos([0, 0, 0, 0], "llega")                    # 4989 ms
        c = {"regla": "tasa_llega_deadline", "ventana": 4, "umbral": 0.5}
        self.assertEqual(self.disparos(c, negs), [])
        self.assertEqual(self.disparos(dict(c, tolerancia_ms=11), negs), [4])
        self.assertEqual(self.disparos(dict(c, deadline_ms=4999), negs), [4])  # el de la config manda

    def test_combinacion_y_u_o(self):
        llega = negs_con_eventos([1, 1, 0, 0, 0, 0, 1, 1], "llega")
        # Mismas negociaciones, con DISCONFIRM en las posiciones 5 a 8.
        mezcla = [x._replace(motivo=DC) if i >= 4 else x for i, x in enumerate(llega)]
        reglas = [{"regla": "tasa_llega_deadline", "ventana": 2, "umbral": 0.5},
                  {"regla": "tasa_disconfirm", "ventana": 2, "umbral": 0.5}]
        # llega: 2 de 2 en n = 2, 8 | disconfirm: 2 de 2 en n = 6, 7, 8
        self.assertEqual(self.disparos({"regla": "combinacion", "operador": "o", "reglas": reglas}, mezcla), [2])
        self.assertEqual(self.disparos({"regla": "combinacion", "operador": "y", "reglas": reglas}, mezcla), [8])
        self.assertEqual(self.disparos({"regla": "combinacion", "operador": "o", "reglas": reglas,
                                        "max_disparos": None, "calentamiento": 3}, mezcla), [6, 7, 8])
        d = dp.reproducir(dp.crear_regla({"regla": "combinacion", "operador": "y", "reglas": reglas}, 5000),
                          mezcla)[0]
        self.assertEqual(d["valores"]["cumplen"], [True, True])
        self.assertIn(" Y ", d["motivo"])

    def test_disparo_trae_momento_y_motivo(self):
        negs = negs_con_eventos(BANDERAS, "disconfirm")
        d = dp.reproducir(dp.crear_regla({"regla": "tasa_disconfirm", "ventana": 4, "umbral": 0.25}), negs)[0]
        self.assertEqual((d["regla"], d["numero"], d["n_vistas"]), ("tasa_disconfirm", 1, 8))
        self.assertEqual(d["fin_ultima_ms"], negs[7].fin_ms)
        self.assertEqual(d["valores"], {"tasa": 0.5, "eventos": 2, "ventana": 4, "umbral": 0.25})
        self.assertIn("DISCONFIRM en las ultimas 4: 2", d["motivo"])

    def test_configuracion_desde_dict_o_json_y_errores(self):
        texto = ('{"regla": "tasa_llega_deadline", "ventana": 50, "umbral": 0.10, "calentamiento": 30, '
                 '"max_disparos": 1}')
        r = dp.crear_regla(texto, deadline_ms=5000)
        self.assertEqual(r.configuracion(), {"regla": "tasa_llega_deadline", "ventana": 50, "umbral": 0.1,
                                             "deadline_ms": 5000, "tolerancia_ms": 10, "calentamiento": 30,
                                             "max_disparos": 1, "espera": 0})
        # La configuracion devuelta reproduce la misma regla.
        negs = negs_con_eventos(BANDERAS * 10, "llega")
        self.assertEqual(self.disparos(r.configuracion(), negs), self.disparos(json.loads(texto), negs))
        comb = {"regla": "combinacion", "operador": "o", "reglas": [{"regla": "cada_n", "n": 3}]}
        self.assertEqual(dp.crear_regla(comb).configuracion()["reglas"], [{"regla": "cada_n", "n": 3}])
        malas = [{"ventana": 5}, {"regla": "no_existe"}, {"regla": "cada_n"}, {"regla": "cada_n", "n": 0},
                 {"regla": "cada_n", "n": 5, "otra": 1},
                 {"regla": "tasa_disconfirm", "ventana": 5, "umbral": 1.5},
                 {"regla": "tasa_disconfirm", "ventana": 0, "umbral": 0.1},
                 {"regla": "tasa_disconfirm", "ventana": 5, "umbral": 0.1, "calentamiento": -1},
                 {"regla": "tasa_disconfirm", "ventana": 5, "umbral": 0.1, "max_disparos": 0},
                 {"regla": "combinacion", "operador": "x", "reglas": [{"regla": "cada_n", "n": 3}]},
                 {"regla": "combinacion", "operador": "o", "reglas": []},
                 {"regla": "combinacion", "operador": "o",
                  "reglas": [{"regla": "cada_n", "n": 3, "calentamiento": 5}]}]
        for c in malas:
            with self.subTest(config=c):
                with self.assertRaises(ValueError):
                    dp.crear_regla(c, deadline_ms=5000)
        with self.assertRaises(ValueError):                         # falta el deadline
            dp.crear_regla({"regla": "tasa_llega_deadline", "ventana": 5, "umbral": 0.1})

    def test_reglas_nuevas_se_pueden_registrar(self):
        class TasaRechazos(dp.ReglaVentana):
            nombre = "tasa_muchos_rechazos"

            def es_evento(self, neg):
                return neg.rechazos >= 10
        dp.registrar_regla(TasaRechazos.nombre, TasaRechazos)
        try:
            negs = negociaciones_ejemplo()     # rechazos: 1 1 15 15 2 15 0 0 15 15 15 1
            self.assertEqual(self.disparos({"regla": "tasa_muchos_rechazos", "ventana": 3, "umbral": 0.5}, negs),
                             [4])
        finally:
            dp.REGLAS.pop(TasaRechazos.nombre)
        with self.assertRaises(TypeError):
            dp.registrar_regla("x", dict)

    def test_reproducir_reinicia(self):
        negs = negs_con_eventos(BANDERAS, "disconfirm")
        r = dp.crear_regla({"regla": "tasa_disconfirm", "ventana": 4, "umbral": 0.25})
        self.assertEqual(len(dp.reproducir(r, negs)), 1)
        self.assertEqual(len(dp.reproducir(r, negs)), 1)
        self.assertEqual(r.vistas, 16)


class Monitor(Temporal):

    def test_en_vivo_da_el_mismo_disparo_que_la_reproduccion(self):
        negs = negs_con_eventos(BANDERAS * 3, "llega")
        config = {"regla": "tasa_llega_deadline", "ventana": 4, "umbral": 0.25, "calentamiento": 10,
                  "max_disparos": None, "espera": 5}
        esperados = [d["n_vistas"] for d in dp.reproducir(dp.crear_regla(config, 5000), negs)]
        self.assertTrue(len(esperados) > 2)
        texto = (ENCABEZADO_CRUDO + "\n" + "\n".join(linea_cruda(n) for n in negs) + "\n").encode("utf-8")
        ruta = self.ruta("vivo.csv")
        avisados = []
        m = dp.MonitorEnVivo(ruta, dp.crear_regla(config, 5000), intervalo_s=1, al_disparar=avisados.append)
        self.assertEqual(m.revisar(), [])                                # el archivo todavia no existe
        for tam in (7, 150, 333, 61, 999, 2000, 5, 10 ** 6):               # trozos que cortan lineas
            with open(ruta, "ab") as f:
                f.write(texto[:tam])
            texto = texto[tam:]
            m.revisar()
        self.assertEqual([d["n_vistas"] for d in m.disparos], esperados)
        self.assertEqual(avisados, m.disparos)
        for d in m.disparos:
            self.assertEqual(d["negociaciones"], negs[:d["n_vistas"]])
            self.assertEqual(d["fin_ultima_ms"], negs[d["n_vistas"] - 1].fin_ms)
            self.assertGreaterEqual(d["negociaciones_leidas"], d["n_vistas"])
            self.assertGreaterEqual(d["filas_leidas"], d["negociaciones_leidas"])
            self.assertIsInstance(d["hora_deteccion_ms"], int)
        self.assertEqual(len(m.negociaciones), len(negs))

    def test_filas_leidas_y_filtro(self):
        negs = negs_con_eventos([1, 1, 1, 1], "disconfirm")
        lineas = [linea_cruda(n) for n in negs]
        lineas.insert(1, linea_cruda(neg("PA09", 500, 3000, DC, t_sim=99000, i=40)))   # fuera de la fase inicial
        escribir(self.ruta("v.csv"), ENCABEZADO_CRUDO, lineas)
        m = dp.MonitorEnVivo(self.ruta("v.csv"), dp.crear_regla({"regla": "cada_n", "n": 2}))
        d = m.revisar()[0]
        self.assertEqual((d["n_vistas"], d["negociaciones_leidas"], d["filas_leidas"]), (2, 4, 5))

    def test_archivo_nuevo_reinicia_la_regla(self):
        negs = negs_con_eventos(BANDERAS, "disconfirm")
        ruta = self.ruta("v.csv")
        escribir(ruta, ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs])
        m = dp.MonitorEnVivo(ruta, dp.crear_regla({"regla": "tasa_disconfirm", "ventana": 4, "umbral": 0.25}))
        self.assertEqual([d["n_vistas"] for d in m.revisar()], [8])
        escribir(ruta, ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs[:9]])    # otra corrida, mas corta
        self.assertEqual([d["n_vistas"] for d in m.revisar()], [8])
        self.assertEqual(len(m.negociaciones), 9)
        self.assertTrue(m.avisos)

    def test_error_en_el_aviso_no_detiene_el_monitor(self):
        def falla(d):
            raise RuntimeError("aviso roto")
        negs = negs_con_eventos([1] * 6, "disconfirm")
        escribir(self.ruta("v.csv"), ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs])
        m = dp.MonitorEnVivo(self.ruta("v.csv"),
                             dp.crear_regla({"regla": "cada_n", "n": 2, "max_disparos": None}), al_disparar=falla)
        self.assertEqual(len(m.revisar()), 3)
        self.assertEqual(len(m.avisos), 3)

    def test_en_un_hilo(self):
        negs = negs_con_eventos(BANDERAS, "disconfirm")
        ruta = self.ruta("v.csv")
        escribir(ruta, ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs[:5]])
        m = dp.MonitorEnVivo(ruta, dp.crear_regla({"regla": "tasa_disconfirm", "ventana": 4, "umbral": 0.25}),
                             intervalo_s=0.02)
        m.iniciar()
        try:
            with self.assertRaises(RuntimeError):
                m.iniciar()
            with open(ruta, "a", encoding="utf-8", newline="") as f:
                f.write("\n".join(linea_cruda(n) for n in negs[5:]) + "\n")
            limite = time.time() + 5
            while not m.disparos and time.time() < limite:
                time.sleep(0.01)
        finally:
            m.detener(2)
        self.assertFalse(m.corriendo())
        self.assertEqual([d["n_vistas"] for d in m.disparos], [8])

    def test_linea_de_comandos(self):
        negs = negs_con_eventos(BANDERAS, "llega")
        escribir(self.ruta("v.csv"), ENCABEZADO_CRUDO, [linea_cruda(n) for n in negs])
        salida, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            dp.main([self.ruta("v.csv"), "--regla", '{"regla": "tasa_llega_deadline", "ventana": 4, "umbral": 0.25}',
                     "--deadline", "5000", "--intervalo", "0.05", "--hasta", "0.3"])
        d = json.loads(salida.getvalue().splitlines()[0])
        self.assertEqual(d["n_vistas"], 8)
        self.assertNotIn("negociaciones", d)
        self.assertIn("1 disparos", error.getvalue())

    def test_intervalo_invalido(self):
        with self.assertRaises(ValueError):
            dp.MonitorEnVivo(self.ruta("v.csv"), dp.crear_regla({"regla": "cada_n", "n": 2}), intervalo_s=0)


class Calibracion(Temporal):

    def armar_corridas(self):
        a = negs_con_eventos(BANDERAS, "disconfirm")                         # 16 negociaciones
        b = negs_con_eventos([0] * 20, "disconfirm")                         # nunca
        c = negs_con_eventos([0] * 6 + [1, 1, 1, 1], "disconfirm")           # 10 negociaciones
        armar_corrida(self.ruta("base_pequeno_r01"), a)
        armar_corrida(self.ruta("base_pequeno_r02"), b)
        armar_corrida(self.ruta("base_mediano_r01"), c, escenario="datosShovelTrucksMediano.owl")
        os.makedirs(self.ruta("base_incompleta"))                             # sin resumen_plan.json: se ignora

    def test_calibrar(self):
        self.armar_corridas()
        corridas = cb.cargar_corridas(self.dir)
        self.assertEqual([(c[0], c[1], c[2], len(c[3])) for c in corridas],
                         [("base_mediano_r01", "mediano", 5000, 10), ("base_pequeno_r01", "pequeno", 5000, 16),
                          ("base_pequeno_r02", "pequeno", 5000, 20)])
        grilla = [{"regla": "tasa_disconfirm", "ventana": 4, "umbral": 0.25},
                  {"regla": "cada_n", "n": 5, "max_disparos": None}]
        detalle, agregadas = cb.calibrar(corridas, grilla)
        self.assertEqual(len(detalle), 6)
        self.assertEqual([(a["regla_id"], a["escenario"]) for a in agregadas],
                         [("R001", "pequeno"), ("R001", "mediano"), ("R002", "pequeno"), ("R002", "mediano")])
        p = agregadas[0]
        self.assertEqual((p["corridas"], p["corridas_con_disparo"]), (2, 1))
        self.assertEqual((p["n_vistas_mediana"], p["n_vistas_min"], p["n_vistas_max"]), (8, 8, 8))
        self.assertEqual(p["fraccion_vista_mediana"], 0.5)                   # 8 de 16
        # fin de la 8a negociacion (inicio 7000 + 3500 ms) - inicio de la primera (0).
        self.assertEqual(p["minutos_mediana"], round((7000 + 3500) / 60000.0, 2))
        m = agregadas[1]                                                     # 2 de 4 al ver la 8a de 10
        self.assertEqual((m["corridas_con_disparo"], m["n_vistas_mediana"], m["fraccion_vista_mediana"]),
                         (1, 8, 0.8))
        d = [x for x in detalle if x["regla_id"] == "R002" and x["corrida"] == "base_pequeno_r02"][0]
        self.assertEqual((d["disparos"], d["primer_n_vistas"], d["n_vistas_todos"]), (4, 5, "5;10;15;20"))
        self.assertEqual(agregadas[2]["disparos_promedio"], 3.5)
        sin = [x for x in detalle if x["regla_id"] == "R001" and x["corrida"] == "base_pequeno_r02"][0]
        self.assertEqual((sin["disparos"], sin["primer_n_vistas"]), (0, ""))

    def test_linea_de_comandos_y_salidas(self):
        self.armar_corridas()
        with open(self.ruta("grilla.json"), "w", encoding="utf-8") as f:
            json.dump([{"regla": "tasa_disconfirm", "ventana": 4, "umbral": 0.25, "calentamiento": 2}], f)
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            self.assertEqual(cb.main(["--corridas", self.dir, "--salida", self.ruta("out"),
                                      "--grilla", self.ruta("grilla.json")]), 0)
        self.assertEqual(sorted(os.listdir(self.ruta("out"))),
                         ["calibracion.csv", "calibracion_detalle.csv", "calibracion_tabla.md", "fase_inicial.csv",
                          "grilla.json"])
        with open(self.ruta("out", "calibracion.csv"), encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual([f["corridas_con_disparo"] for f in filas], ["1", "1"])
        with open(self.ruta("out", "calibracion_tabla.md"), encoding="utf-8") as f:
            tabla = f.read()
        pequeno, mediano = tabla.split("## pequeno")[1].split("## mediano")
        self.assertIn("| R001 | disconfirm v=4 u=0.25 cal=2 | 1/2 | 8 (8-8) | 50 % |", pequeno)
        self.assertIn("| R001 | disconfirm v=4 u=0.25 cal=2 | 1/1 | 8 (8-8) | 80 % |", mediano)
        # DISCONFIRM en las negociaciones 1, 5, 8, 9, 14, 15, 16: el 90 % (7 de 7) se alcanza en la 16.
        self.assertIn("| base_pequeno_r01 | 16 | 7 / 16 / 16 | 0 / - / - |", pequeno)
        self.assertIn("H19", tabla)
        self.assertIn("NO esta verificada", tabla)
        with open(self.ruta("out", "fase_inicial.csv"), encoding="utf-8") as f:
            fase = list(csv.DictReader(f))
        self.assertEqual([x["corrida"] for x in fase], ["base_pequeno_r01", "base_pequeno_r02", "base_mediano_r01"])
        self.assertEqual((fase[2]["disconfirm_total"], fase[2]["disconfirm_90"], fase[2]["disconfirm_ultimo"]),
                         ("4", "10", "10"))

    def test_clave_escenarios(self):
        self.armar_corridas()
        corridas = cb.cargar_corridas(self.dir)
        grilla = [{"regla": "cada_n", "n": 5, "escenarios": ["mediano"]},
                  {"regla": "cada_n", "n": 5, "escenarios": ["pequeno", "mediano"]},
                  {"regla": "cada_n", "n": 5}]
        detalle, agregadas = cb.calibrar(corridas, grilla)
        self.assertEqual([(a["regla_id"], a["escenario"], a["corridas"]) for a in agregadas],
                         [("R001", "mediano", 1), ("R002", "pequeno", 2), ("R002", "mediano", 1),
                          ("R003", "pequeno", 2), ("R003", "mediano", 1)])
        self.assertEqual({d["corrida"] for d in detalle if d["regla_id"] == "R001"}, {"base_mediano_r01"})
        self.assertEqual(cb.describir(grilla[0]), "cada_n n=5 cal=0")
        for malo in ([], "mediano", [1]):
            with self.assertRaises(ValueError):
                cb.separar_escenarios({"regla": "cada_n", "n": 5, "escenarios": malo})
        # La linea de comandos valida la grilla quitando la clave.
        with open(self.ruta("grilla.json"), "w", encoding="utf-8") as f:
            json.dump(grilla, f)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cb.main(["--corridas", self.dir, "--salida", self.ruta("out"),
                                      "--grilla", self.ruta("grilla.json")]), 0)

    def test_fase_inicial(self):
        negs = negs_con_eventos([1] * 10 + [0] * 5 + [1], "disconfirm")       # 11 eventos
        f = cb.fase_inicial(negs, 5000)
        # 90 % de 11 = 9,9 -> el evento numero 10, que esta en la negociacion 10; el ultimo en la 16.
        self.assertEqual((f["negociaciones"], f["disconfirm_total"], f["disconfirm_90"], f["disconfirm_ultimo"]),
                         (16, 11, 10, 16))
        self.assertEqual((f["llega_total"], f["llega_90"], f["llega_ultimo"]), (0, None, None))
        llega = negs_con_eventos([0, 1, 0, 0, 1, 1, 0, 1, 0, 0], "llega")   # 4990 ms = llega con tolerancia 10
        f = cb.fase_inicial(llega, 5000)
        self.assertEqual((f["llega_total"], f["llega_90"], f["llega_ultimo"]), (4, 8, 8))
        self.assertEqual(cb.fase_inicial(llega, 5000, tolerancia_ms=9)["llega_total"], 0)

    def test_grilla_por_defecto(self):
        g = cb.grilla_por_defecto()
        self.assertEqual(len(g), 379)
        self.assertEqual(len({json.dumps(c, sort_keys=True) for c in g}), len(g))
        por_esc = {}
        for c in g:
            regla, esc = cb.separar_escenarios(c)
            dp.crear_regla(regla, deadline_ms=5000)
            self.assertEqual(len(esc), 1)
            por_esc.setdefault(esc[0], []).append(regla)
        self.assertEqual({e: len(v) for e, v in por_esc.items()}, {"pequeno": 89, "mediano": 145, "grande": 145})
        limites = {"pequeno": 30, "mediano": 150, "grande": 300}
        for esc, reglas in por_esc.items():
            for r in reglas:
                self.assertEqual((r["max_disparos"], r["espera"]), (1, 0))
                if "ventana" in r:
                    self.assertGreaterEqual(r["calentamiento"], r["ventana"])
                    self.assertLessEqual(max(r["calentamiento"], r["ventana"]), limites[esc])
            umbrales = {(r["regla"], r["umbral"]) for r in reglas if "umbral" in r}
            self.assertIn(("tasa_llega_deadline", 0.7), umbrales)
            self.assertIn(("tasa_disconfirm", 0.7), umbrales)
            self.assertNotIn(("tasa_sin_ganador", 0.7), umbrales)
            pares = {(r["ventana"], r["calentamiento"]) for r in reglas if r["regla"] == "tasa_disconfirm"}
            self.assertEqual(len(pares), {"pequeno": 6, "mediano": 10, "grande": 10}[esc])
        self.assertEqual(sorted(r["n"] for r in por_esc["grande"] if r["regla"] == "cada_n"), [100, 200, 300])
        self.assertEqual(cb.describir(g[-1]), "(llega_deadline v=100 u=0.2) Y (disconfirm v=100 u=0.2) cal=100")


# ── Piezas 3 y 4: cliente LLM, LLM falso y costo ────────────────────────────

RESUMEN = rl.resumir(negociaciones_ejemplo(), 5000, escenario={"archivo": "x.owl", "palas": 3, "camiones": 15})
SIN_COSTO = dict(medir_costo=False, linea_base_s=0)


def respuesta_chat(contenido, **extra):
    r = {"model": "modelo:prueba", "created_at": "2026-12-01T00:00:00Z",
         "message": {"role": "assistant", "content": contenido}, "done": True, "done_reason": "stop",
         "total_duration": 2500000000, "load_duration": 1000000000, "prompt_eval_count": 700,
         "prompt_eval_duration": 500000000, "eval_count": 40, "eval_duration": 800000000,
         "prompt_eval_cached_count": 0}
    r.update(extra)
    return {"cuerpo": r}


def ok(valor, just="porque si"):
    return respuesta_chat(json.dumps({"deadline_ms": valor, "justificacion": just}))


class ServidorOllamaFalso:
    """Servidor HTTP local que imita /api/chat, /api/version, /api/tags y /api/ps de Ollama.

    respuestas: lista para /api/chat, en orden (la ultima se repite); cada una es
    {"cuerpo": dict o texto, "estado": 200, "demora": segundos}.
    """

    def __init__(self, respuestas, modelos=None, cargados=None, version="0.12.6"):
        self.respuestas = list(respuestas)
        self.pedidos = []
        self.descargas = []
        self.cargas = []                 # POST /api/generate con keep_alive != 0 (precalentar)
        self.demora_carga, self.estado_carga = 0, 200
        self.version = version
        self.modelos = modelos if modelos is not None else [
            {"name": "modelo:prueba", "model": "modelo:prueba", "digest": "sha256:abc123",
             "details": {"parameter_size": "3B", "quantization_level": "Q4_K_M"}}]
        self.cargados = cargados if cargados is not None else [
            {"name": "modelo:prueba", "model": "modelo:prueba", "digest": "sha256:abc123", "size_vram": 2147483648}]
        servidor = self

        class Manejador(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def responder(self, estado, cuerpo):
                datos = (cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo)).encode("utf-8")
                try:
                    self.send_response(estado)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(datos)))
                    self.end_headers()
                    self.wfile.write(datos)
                except OSError:                     # el cliente ya corto (tiempo agotado)
                    pass

            def do_GET(self):
                cuerpos = {"/api/version": {"version": servidor.version}, "/api/tags": {"models": servidor.modelos},
                           "/api/ps": {"models": servidor.cargados}}
                if self.path in cuerpos:
                    self.responder(200, cuerpos[self.path])
                else:
                    self.responder(404, {"error": "no existe"})

            def do_POST(self):
                largo = int(self.headers.get("Content-Length", 0))
                cuerpo = json.loads(self.rfile.read(largo).decode("utf-8"))
                if self.path == "/api/generate":            # sin prompt: keep_alive 0 descarga; si no, carga
                    if cuerpo.get("keep_alive") == 0:
                        servidor.descargas.append(cuerpo)
                        self.responder(200, {"model": cuerpo.get("model"), "done": True, "done_reason": "unload"})
                    else:
                        servidor.cargas.append(cuerpo)
                        time.sleep(servidor.demora_carga)
                        self.responder(servidor.estado_carga, {"model": cuerpo.get("model"), "done": True,
                                                               "done_reason": "load", "load_duration": 1500000000}
                                       if servidor.estado_carga == 200 else {"error": "modelo no encontrado"})
                    return
                servidor.pedidos.append(cuerpo)
                r = servidor.respuestas.pop(0) if len(servidor.respuestas) > 1 else servidor.respuestas[0]
                time.sleep(r.get("demora", 0))
                self.responder(r.get("estado", 200), r["cuerpo"])

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self.http.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.http.server_address[1]

    def __enter__(self):
        self.hilo = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.hilo.start()
        return self

    def __exit__(self, *exc):
        self.http.shutdown()
        self.http.server_close()


class Validacion(unittest.TestCase):

    def test_validar(self):
        casos = [('{"deadline_ms": 6500, "justificacion": "x"}', (6500, "x", None)),
                 ('{"deadline_ms": 2001}', (2001, None, None)),
                 ('{"deadline_ms": 15000, "justificacion": "x"}', (15000, "x", None)),
                 ('{"deadline_ms": 1, "justificacion": "x"}', (1, "x", None)),             # X8a: rango [1, 15000]
                 ('{"deadline_ms": 50, "justificacion": "x"}', (50, "x", None)),
                 ('{"deadline_ms": 2000, "justificacion": "x"}', (2000, "x", None)),
                 ('{"deadline_ms": 0, "justificacion": "x"}', (0, "x", cl.BAJO_MINIMO)),
                 ('{"deadline_ms": -5, "justificacion": "x"}', (-5, "x", cl.BAJO_MINIMO)),
                 ('{"deadline_ms": 20000, "justificacion": "x"}', (20000, "x", cl.SOBRE_TECHO)),
                 ('{"deadline_ms": 15001, "justificacion": "x"}', (15001, "x", cl.SOBRE_TECHO)),
                 ('{"deadline_ms": 6500.0}', (None, None, cl.NO_ENTERO)),
                 ('{"deadline_ms": "6500"}', (None, None, cl.NO_ENTERO)),
                 ('{"deadline_ms": true}', (None, None, cl.NO_ENTERO)),
                 ('{"otro": 1}', (None, None, cl.FORMATO_INVALIDO)),
                 ('[6500]', (None, None, cl.FORMATO_INVALIDO)),
                 ('deadline 6500', (None, None, cl.JSON_INVALIDO)),
                 ('{"deadline_ms": 6500, "justificacion": "sin cerrar', (None, None, cl.JSON_INVALIDO))]
        for texto, (valor, just, error) in casos:
            with self.subTest(texto=texto):
                v, j, e, motivo = cl.validar(texto, 15000)
                self.assertEqual((v, j, e), (valor, just, error))
                self.assertEqual(motivo is None, error is None)
        self.assertEqual(cl.validar('{"deadline_ms": 15001}', 20000)[2], None)       # techo configurable

    def test_plantilla_del_prompt(self):
        c = cl.LLMFalso(valor=6000, **SIN_COSTO)
        p = c.armar_prompt(RESUMEN, 5000)
        self.assertNotIn("$", p)
        self.assertFalse([l for l in p.splitlines() if l.startswith("#")])
        self.assertIn(rl.serializar(RESUMEN), p)
        self.assertIn("entre 1 y 15000", p)
        self.assertIn("5000 ms", p)
        self.assertIn('"deadline_ms"', p)
        with open(cl.PLANTILLA, encoding="utf-8") as f:
            self.assertIn("BORRADOR v4", f.read())
        c2 = cl.LLMFalso(valor=6000, techo_ms=12000, **SIN_COSTO)
        self.assertIn("entre 1 y 12000", c2.armar_prompt(RESUMEN, 5000))

    def test_plantilla_v4_objetivo_y_definiciones(self):
        p = cl.LLMFalso(valor=6000, **SIN_COSTO).armar_prompt(RESUMEN, 5000)
        parrafos = p.split("\n\n")
        # El objetivo es el segundo parrafo, propio, despues de todo el primero.
        self.assertTrue(parrafos[0].startswith("Debes recomendar"))
        self.assertTrue(parrafos[0].endswith("protocolo Contract Net."))
        self.assertEqual(parrafos[1], "Objetivo: un mejor plan es el que transporta mas toneladas a destino dentro "
                                      "del turno de 6 horas. Un plan en que una pala tiene dos cargas superpuestas "
                                      "no es valido.")
        self.assertEqual(p.count("Objetivo:"), 1)
        # v4: pct_todos_responden_sin_propuesta_valida (antes pct_sin_propuestas) va justo despues de
        # pct_llega_deadline y antes de "tramos", con la frase "No indica falta de tiempo".
        self.assertIn("pct_llega_deadline: porcentaje de negociaciones en que la pala espero hasta su hora limite "
                      "porque no recibio respuesta de todos los camiones antes (duracion >= deadline_ms - 10 ms). "
                      "pct_todos_responden_sin_propuesta_valida: porcentaje de negociaciones en que todos los camiones "
                      "respondieron antes "
                      "de la hora limite y ninguno envio una propuesta valida (con hora igual o posterior a la "
                      "ofrecida por la pala). No indica falta de tiempo: en esas negociaciones todos los camiones "
                      "alcanzaron a responder. \"tramos\" divide", p)
        self.assertEqual(p.count("pct_todos_responden_sin_propuesta_valida:"), 1)
        self.assertEqual(p.count("No indica falta de tiempo"), 1)
        self.assertIn('El bloque "plan" trae cifras del plan terminado, copiadas del sistema, y vale null mientras '
                      'la negociacion sigue en curso', p)
        self.assertNotIn("cuenta las negociaciones cuya duracion", p)              # definicion v1, ya no
        for marca in ("P1", "P2", "P3", "pipeline"):                                # igual para los tres pipelines
            self.assertNotIn(marca, p)
        with open(cl.PLANTILLA, encoding="utf-8") as f:
            texto = f.read()
        self.assertIn("OBJETIVO: definido por el usuario el 2026-12-07", texto)
        self.assertIn("v3 (2026-12-07): se agrega la definicion de pct_sin_propuestas", texto)
        self.assertIn("v4 (2026-12-07): pct_sin_propuestas se renombra pct_todos_responden_sin_propuesta_valida", texto)
        self.assertNotIn("NO le dice al modelo que es un buen plan", texto)

    def test_nombre_viejo_de_sin_propuestas_ya_no_aparece(self):
        # E24: el resumen v3 y la plantilla v4 usan solo el nombre nuevo (el calculo no cambia).
        texto_resumen = json.dumps(RESUMEN)
        self.assertNotIn("pct_sin_propuestas", texto_resumen)
        self.assertIn("pct_todos_responden_sin_propuesta_valida", RESUMEN["totales"])
        for tramo in RESUMEN["tramos"]:
            self.assertIn("pct_todos_responden_sin_propuesta_valida", tramo)
        p = cl.LLMFalso(valor=6000, **SIN_COSTO).armar_prompt(RESUMEN, 5000)
        self.assertNotIn("pct_sin_propuestas", p)
        # 1 en la definicion + 1 en totales + 1 por tramo
        self.assertEqual(p.count("pct_todos_responden_sin_propuesta_valida"), 2 + len(RESUMEN["tramos"]))

    def test_version_de_plantilla_en_el_registro(self):
        r = cl.LLMFalso(valor=6000, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual(r["llm_plantilla_version"], "v4")
        self.assertEqual(cl.leer_version_plantilla(cl.PLANTILLA), "v4")
        self.assertIsNone(cl.leer_version_plantilla(cl.PLANTILLA_REINTENTO))      # no declara version
        d = tempfile.mkdtemp(prefix="test_llm_")
        try:
            ruta = os.path.join(d, "p.txt")
            with open(ruta, "w", encoding="utf-8") as f:
                f.write("# plantilla propia sin version\nDeadline $deadline_actual, $minimo-$techo, "
                        "$tolerancia_ms: $resumen_json\n")
            otra = cl.LLMFalso(valor=6000, plantilla=ruta, **SIN_COSTO)
            self.assertIsNone(otra.recomendar(RESUMEN, 5000)["llm_plantilla_version"])
            with open(ruta, "w", encoding="utf-8") as f:
                f.write("# BORRADOR v13 (2027-01-01)\n# otra linea v99\n$resumen_json $deadline_actual\n")
            self.assertEqual(cl.leer_version_plantilla(ruta), "v13")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_tolerancia_en_el_prompt(self):
        self.assertIn("deadline_ms - 10 ms", cl.LLMFalso(valor=6000, **SIN_COSTO).armar_prompt(RESUMEN, 5000))
        c = cl.LLMFalso(valor=6000, tolerancia_ms=25, **SIN_COSTO)
        self.assertIn("deadline_ms - 25 ms", c.armar_prompt(RESUMEN, 5000))
        self.assertEqual(c.recomendar(RESUMEN, 5000)["llm_limites"]["tolerancia_ms"], 25)
        for malo in (-1, 2.5, True):
            with self.assertRaises(ValueError):
                cl.LLMFalso(valor=6000, tolerancia_ms=malo)

    def test_prompt_final_es_la_v4_sin_una_linea(self):
        v4 = cl.leer_plantilla(cl.PLANTILLA).splitlines()
        final = cl.leer_plantilla(cl.PLANTILLA_FINAL).splitlines()
        quitadas = [l for l in v4 if l not in final]
        self.assertEqual(len(quitadas), 1)
        self.assertTrue(quitadas[0].startswith("- Cada camion revisa sus convocatorias una vez por segundo"))
        self.assertEqual([l for l in v4 if l != quitadas[0]], final)
        self.assertEqual(cl.leer_version_plantilla(cl.PLANTILLA_FINAL), "final_sin_pista")

    def test_parametros_invalidos(self):
        with self.assertRaises(ValueError):
            cl.LLMFalso(valor=6000, techo_ms=0)
        with self.assertRaises(ValueError):
            cl.LLMFalso(valor=6000, intentos=0)
        with self.assertRaises(ValueError):
            cl.LLMFalso()
        with self.assertRaises(ValueError):
            cl.LLMFalso(valor=6000, funcion=lambda r, d: 6000)
        with self.assertRaises(ValueError):
            cl.LLMFalso(valor=6000, fallas=["otra"])
        with self.assertRaises(ValueError):
            cl.ClienteOllama("")


class LLMFalsoPruebas(Temporal):

    def test_valor_fijo_y_funcion(self):
        r = cl.LLMFalso(valor=6000, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_recomendacion"], r["llm_deadline_aplicado_ms"], r["llm_uso_respaldo"]),
                         (6000, 6000, False))
        self.assertEqual((r["llm_tipo"], r["llm_modelo"], r["llm_n_intentos"]), ("falso", "falso:valor=6000", 1))

        def regla(resumen, deadline):
            return deadline + 10 * resumen["cobertura"]["negociaciones_vistas"]
        r = cl.LLMFalso(funcion=regla, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_recomendacion"], r["llm_modelo"]), (5120, "falso:regla"))

    def test_json_invalido_y_reintento_con_el_motivo(self):
        c = cl.LLMFalso(valor=6000, fallas=["json_invalido"], **SIN_COSTO)
        r = c.recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_recomendacion"], r["llm_n_intentos"], r["llm_n_reintentos"]), (6000, 2, 1))
        i1, i2 = r["llm_intentos"]
        self.assertEqual((i1["error"], i2["error"]), (cl.JSON_INVALIDO, None))
        self.assertEqual(i1["prompt"], r["llm_prompt"])
        self.assertTrue(i2["prompt"].startswith(i1["prompt"]))
        self.assertIn("intento 1 fue rechazada", i2["prompt"])
        self.assertIn("no es JSON valido", i2["prompt"])
        self.assertEqual(r["llm_rechazos_por_motivo"], {cl.JSON_INVALIDO: 1})
        # Las fallas se reinician en cada llamada a recomendar.
        self.assertEqual(c.recomendar(RESUMEN, 5000)["llm_n_intentos"], 2)

    def test_fuera_de_rango_activa_el_respaldo(self):
        for falla, contador in (("bajo_minimo", "llm_rechazos_bajo_minimo"),
                                ("sobre_techo", "llm_rechazos_sobre_techo")):
            with self.subTest(falla=falla):
                r = cl.LLMFalso(valor=6000, fallas=[falla] * 3, **SIN_COSTO).recomendar(RESUMEN, 5000)
                self.assertEqual((r["llm_recomendacion"], r["llm_deadline_aplicado_ms"], r["llm_uso_respaldo"]),
                                 (None, 5000, True))
                self.assertEqual(r[contador], 3)
                self.assertIn("los 3 intentos fallaron", r["llm_motivo_respaldo"])
                self.assertEqual([i["valor"] for i in r["llm_intentos"]],
                                 [0] * 3 if falla == "bajo_minimo" else [15001] * 3)
        r = cl.LLMFalso(valor=6000, fallas=["sobre_techo", "bajo_minimo"], **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_recomendacion"], r["llm_rechazos_sobre_techo"], r["llm_rechazos_bajo_minimo"]),
                         (6000, 1, 1))

    def test_x8a_respuesta_50_aceptada_y_0_y_20000_rechazadas(self):
        r = cl.LLMFalso(valor=50, **SIN_COSTO).recomendar(RESUMEN, 5)
        self.assertEqual((r["llm_recomendacion"], r["llm_deadline_aplicado_ms"], r["llm_uso_respaldo"],
                          r["llm_origen_deadline"], r["llm_n_intentos"]), (50, 50, False, "LLM", 1))
        self.assertEqual((r["llm_limites"]["minimo_ms"], r["llm_limites"]["techo_ms"]), (1, 15000))
        for malo, contador in ((0, "llm_rechazos_bajo_minimo"), (20000, "llm_rechazos_sobre_techo")):
            with self.subTest(malo=malo):
                r = cl.LLMFalso(valor=malo, **SIN_COSTO).recomendar(RESUMEN, 5000)
                self.assertEqual((r["llm_recomendacion"], r[contador], r["llm_n_intentos"]), (None, 3, 3))

    def test_x8a_respaldo_a_5000_si_el_vigente_es_menor_que_2001(self):
        for vigente, aplicado in ((5, 5000), (2000, 5000), (2001, 2001), (7000, 7000)):
            with self.subTest(vigente=vigente):
                r = cl.LLMFalso(valor=20000, **SIN_COSTO).recomendar(RESUMEN, vigente)
                self.assertEqual((r["llm_deadline_actual_ms"], r["llm_deadline_aplicado_ms"]), (vigente, aplicado))
                self.assertEqual((r["llm_uso_respaldo"], r["llm_origen_deadline"], r["llm_recomendacion"]),
                                 (True, "respaldo, no LLM", None))
        self.assertEqual(cl.deadline_de_respaldo(5, techo_ms=3000), 3000)        # nunca sobre el techo

    def test_tiempo_agotado_y_latencia(self):
        c = cl.LLMFalso(valor=6000, latencia_s=0.5, fallas=["tiempo_agotado"], timeout_s=0.1, **SIN_COSTO)
        r = c.recomendar(RESUMEN, 5000)
        self.assertEqual([i["error"] for i in r["llm_intentos"]], [cl.TIEMPO_AGOTADO, None])
        self.assertEqual(r["llm_intentos"][1]["prompt"], r["llm_prompt"])     # sin respuesta: mismo prompt
        self.assertGreaterEqual(r["llm_intentos"][0]["latencia_ms"], 90)
        self.assertGreaterEqual(r["llm_intentos"][1]["latencia_ms"], 490)
        self.assertGreaterEqual(r["llm_latencia_ms"], r["llm_tiempo_total_intentos_ms"])
        self.assertAlmostEqual(r["llm_tiempo_total_intentos_ms"],
                               sum(i["latencia_ms"] for i in r["llm_intentos"]), places=2)
        r = cl.LLMFalso(valor=6000, fallas=["tiempo_agotado", "error_conexion", "tiempo_agotado"],
                        **SIN_COSTO).recomendar(RESUMEN, 7000)
        self.assertEqual((r["llm_uso_respaldo"], r["llm_deadline_aplicado_ms"]), (True, 7000))

    def test_avisos(self):
        r = cl.LLMFalso(valor=9000, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual(r["llm_recomendacion"], 9000)
        self.assertTrue(any("8000" in a for a in r["llm_avisos"]))
        self.assertEqual(cl.LLMFalso(valor=8000, **SIN_COSTO).recomendar(RESUMEN, 5000)["llm_avisos"], [])
        r = cl.LLMFalso(valor=6000, techo_ms=17000, tope_negociacion_min=90, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertTrue(any("H6" in a for a in r["llm_avisos"]))
        r = cl.LLMFalso(valor=6000, techo_ms=17000, tope_negociacion_min=None, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual(r["llm_avisos"], [])
        r = cl.LLMFalso(valor=6000, **SIN_COSTO).recomendar(RESUMEN, 5000)     # techo 15000: no se activa
        self.assertEqual(r["llm_avisos"], [])

    def test_registro(self):
        ruta = self.ruta("sub", "llm_registro.json")
        c = cl.LLMFalso(valor=6000, ruta_registro=ruta, **SIN_COSTO)
        c.recomendar(RESUMEN, 5000, contexto={"pipeline": "P2", "n_vistas": 12})
        c.recomendar(RESUMEN, 6000)
        datos = leer_json(ruta)
        self.assertEqual(datos["version"], 1)
        self.assertEqual(len(datos["llamadas"]), 2)
        self.assertEqual(datos["llamadas"][0]["contexto"], {"pipeline": "P2", "n_vistas": 12})
        self.assertEqual(datos["llamadas"][1]["llm_deadline_actual_ms"], 6000)
        self.assertEqual(os.listdir(self.ruta("sub")), ["llm_registro.json"])          # sin temporales
        m = datos["llamadas"][0]["marcas_tiempo"]
        self.assertLessEqual(m["llamada_inicio_epoch_ms"], m["latencia_inicio_epoch_ms"])
        self.assertLessEqual(m["latencia_inicio_epoch_ms"], m["latencia_fin_epoch_ms"])
        self.assertLessEqual(m["latencia_fin_epoch_ms"], m["llamada_fin_epoch_ms"])

    def test_cierre_diferido(self):
        """P3: el costo, la VRAM y el registro se cierran despues; la latencia y la ventana medida no cambian."""
        ruta = self.ruta("diferido.json")
        llamadas_vram = []

        class ConVram(cl.LLMFalso):
            def _vram_modelo(self):
                llamadas_vram.append(cl._ahora_ms())
                return 123
        c = ConVram(valor=6000, ruta_registro=ruta, medir_costo=True, linea_base_s=0, comando_gpu=None,
                    modulo_psutil=None)
        r = c.recomendar(RESUMEN, 5000, diferir_cierre=True)
        self.assertEqual((r["llm_costo"], r["llm_costo_pendiente"], llamadas_vram), (None, True, []))
        self.assertFalse(os.path.exists(ruta))                              # aun no se registra
        self.assertIsNotNone(r["llm_latencia_ms"])
        cerrados = c.cerrar_medicion()
        self.assertEqual(cerrados, [r])
        self.assertEqual((r["llm_costo_pendiente"], r["llm_costo"]["vram_modelo_bytes"], len(llamadas_vram)),
                         (False, 123, 1))
        m = r["marcas_tiempo"]
        self.assertLessEqual(m["llamada_fin_epoch_ms"], m["medicion_cierre_epoch_ms"])
        self.assertEqual(len(leer_json(ruta)["llamadas"]), 1)
        self.assertEqual(c.cerrar_medicion(), [])                           # nada pendiente
        r2 = c.recomendar(RESUMEN, 5000)                                    # sin diferir: igual que antes
        self.assertEqual((r2["llm_costo"]["vram_modelo_bytes"], "llm_costo_pendiente" in r2), (123, False))
        self.assertEqual(len(leer_json(ruta)["llamadas"]), 2)

    def test_linea_de_comandos(self):
        armar_corrida(self.ruta("corrida"), negociaciones_ejemplo())
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            cl.main(["probar", "--corrida", self.ruta("corrida"), "--falso", "6500", "--sin-costo",
                     "--registro", self.ruta("reg.json"), "--fraccion", "0.5"])
        r = json.loads(salida.getvalue())
        self.assertEqual((r["llm_recomendacion"], r["contexto"]["fraccion"]), (6500, 0.5))
        self.assertIsNone(r["llm_limites"]["tope_negociacion_min"])        # de configuracion.json
        with contextlib.redirect_stdout(io.StringIO()):
            cl.main(["agregar", "--salida", self.ruta("costo.csv"), self.ruta("reg.json")])
        with open(self.ruta("costo.csv"), encoding="utf-8") as f:
            self.assertEqual(next(csv.reader(f)), ["llm_tipo", "llm_modelo", "metrica", "n", "media", "mediana",
                                                   "p95", "maximo"])


class ClienteOllamaPruebas(unittest.TestCase):

    def cliente(self, srv, **kw):
        base = dict(SIN_COSTO, timeout_s=5)
        base.update(kw)
        return cl.ClienteOllama("modelo:prueba", url=srv.url, **base)

    def test_respuesta_valida(self):
        with ServidorOllamaFalso([ok(6500)]) as srv:
            r = self.cliente(srv, semilla=7, keep_alive="10m", medir_costo=True, comando_gpu=None,
                             modulo_psutil=None).recomendar(RESUMEN, 5000)
        pedido = srv.pedidos[0]
        self.assertEqual(pedido["model"], "modelo:prueba")
        self.assertIs(pedido["stream"], False)
        self.assertEqual(pedido["format"], cl.ESQUEMA_RESPUESTA)
        self.assertEqual(pedido["options"], {"temperature": 0, "seed": 7, "num_ctx": 4096})
        self.assertEqual(r["llm_num_ctx"], 4096)
        self.assertEqual(pedido["keep_alive"], "10m")
        self.assertNotIn("think", pedido)
        self.assertEqual(pedido["messages"], [{"role": "user", "content": r["llm_prompt"]}])
        self.assertEqual((r["llm_recomendacion"], r["llm_deadline_aplicado_ms"], r["llm_justificacion"]),
                         (6500, 6500, "porque si"))
        self.assertEqual((r["llm_modelo_digest"], r["llm_ollama_version"], r["llm_temperatura"], r["llm_semilla"]),
                         ("sha256:abc123", "0.12.6", 0, 7))
        self.assertEqual(r["llm_modelo_detalles"]["parameter_size"], "3B")
        self.assertEqual(r["llm_ollama"], {"total_ms": 2500.0, "carga_ms": 1000.0, "eval_prompt_ms": 500.0,
                                           "generacion_ms": 800.0, "tokens_prompt": 700, "tokens_generados": 40,
                                           "tokens_cache": 0, "tokens_por_s": 50.0, "done_reason": "stop"})
        self.assertEqual((r["llm_tokens_prompt_total"], r["llm_tokens_generados_total"]), (700, 40))
        self.assertEqual(r["llm_costo"]["vram_modelo_bytes"], 2147483648)
        self.assertEqual(r["llm_intentos"][0]["respuesta_cruda"], json.dumps({"deadline_ms": 6500,
                                                                               "justificacion": "porque si"}))

    def test_json_invalido_y_reintento_exitoso(self):
        with ServidorOllamaFalso([respuesta_chat("6500 ms"), ok(7000)]) as srv:
            r = self.cliente(srv).recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_recomendacion"], r["llm_n_intentos"]), (7000, 2))
        self.assertEqual(len(srv.pedidos), 2)
        p2 = srv.pedidos[1]["messages"][0]["content"]
        self.assertIn("no es JSON valido", p2)
        self.assertIn("Respuesta rechazada: 6500 ms", p2)
        self.assertEqual(r["llm_tokens_prompt_total"], 1400)

    def test_fuera_de_rango_activa_el_respaldo(self):
        with ServidorOllamaFalso([ok(0)]) as srv:
            r = self.cliente(srv).recomendar(RESUMEN, 5000)
        self.assertEqual(len(srv.pedidos), 3)
        self.assertEqual((r["llm_uso_respaldo"], r["llm_deadline_aplicado_ms"], r["llm_recomendacion"]),
                         (True, 5000, None))
        self.assertEqual(r["llm_rechazos_bajo_minimo"], 3)
        self.assertIsNone(r["llm_ollama"])
        with ServidorOllamaFalso([ok(20000), ok(14000)]) as srv:
            r = self.cliente(srv).recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_recomendacion"], r["llm_rechazos_sobre_techo"]), (14000, 1))
        self.assertIn("sobre el maximo permitido", srv.pedidos[1]["messages"][0]["content"])

    def test_tiempo_agotado(self):
        lenta = dict(ok(6000), demora=1.5)
        with ServidorOllamaFalso([lenta, ok(6100)]) as srv:
            r = self.cliente(srv, timeout_s=0.3).recomendar(RESUMEN, 5000)
        self.assertEqual([i["error"] for i in r["llm_intentos"]], [cl.TIEMPO_AGOTADO, None])
        self.assertEqual(r["llm_recomendacion"], 6100)
        self.assertEqual(srv.pedidos[0], srv.pedidos[1])                      # mismo prompt: no hubo respuesta

    def test_error_http_y_sin_servidor(self):
        with ServidorOllamaFalso([{"cuerpo": {"error": "el modelo fallo"}, "estado": 500}]) as srv:
            r = self.cliente(srv).recomendar(RESUMEN, 5000)
        self.assertEqual([i["error"] for i in r["llm_intentos"]], ["http_500"] * 3)
        self.assertIn("el modelo fallo", r["llm_motivo_respaldo"])
        # Servidor que acepta la conexion y la corta sin responder. (Un puerto cerrado no sirve:
        # en Windows el rechazo tarda ~2 s y el cliente agota antes su tiempo de espera.)
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen(8)
        puerto = s.getsockname()[1]

        def cortar():
            while True:
                try:
                    conexion, _ = s.accept()
                except OSError:
                    return
                conexion.close()
        threading.Thread(target=cortar, daemon=True).start()
        try:
            c = cl.ClienteOllama("modelo:prueba", url="http://127.0.0.1:%d" % puerto, timeout_s=2, **SIN_COSTO)
            r = c.recomendar(RESUMEN, 5000)
        finally:
            s.close()
        self.assertEqual((r["llm_uso_respaldo"], r["llm_deadline_aplicado_ms"]), (True, 5000))
        self.assertEqual({i["error"] for i in r["llm_intentos"]}, {cl.ERROR_CONEXION})
        self.assertTrue(any("version" in a for a in r["llm_avisos"]))

    def test_num_ctx(self):
        with ServidorOllamaFalso([ok(6500)]) as srv:
            r = self.cliente(srv, num_ctx=8192).recomendar(RESUMEN, 5000)
            self.cliente(srv, num_ctx=None).recomendar(RESUMEN, 5000)
        self.assertEqual(srv.pedidos[0]["options"]["num_ctx"], 8192)
        self.assertEqual(r["llm_num_ctx"], 8192)
        self.assertNotIn("num_ctx", srv.pedidos[1]["options"])
        for malo in (100, 4096.0, True, "4096"):
            with self.assertRaises(ValueError):
                cl.ClienteOllama("m", num_ctx=malo)
        self.assertIsNone(cl.LLMFalso(valor=6000, **SIN_COSTO).recomendar(RESUMEN, 5000)["llm_num_ctx"])

    def test_modelo_desconocido_y_think(self):
        with ServidorOllamaFalso([ok(6000)], modelos=[{"name": "otro:1b", "digest": "sha256:zzz"}]) as srv:
            r = cl.ClienteOllama("modelo:prueba", url=srv.url, think=False, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertIsNone(r["llm_modelo_digest"])
        self.assertTrue(any("no aparece en /api/tags" in a for a in r["llm_avisos"]))
        self.assertIs(srv.pedidos[0]["think"], False)
        with ServidorOllamaFalso([ok(6000)], modelos=[{"name": "modelo:latest", "digest": "sha256:lat"}]) as srv:
            r = cl.ClienteOllama("modelo", url=srv.url, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual(r["llm_modelo_digest"], "sha256:lat")

    def test_mismo_formato_que_el_llm_falso(self):
        with ServidorOllamaFalso([ok(6500)]) as srv:
            real = self.cliente(srv).recomendar(RESUMEN, 5000)
        falso = cl.LLMFalso(valor=6500, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual(list(real), list(falso))
        self.assertEqual(set(real["llm_intentos"][0]), set(falso["llm_intentos"][0]))
        self.assertEqual(set(real["llm_costo"]), set(falso["llm_costo"]))

    def test_precalentar_carga_el_modelo_y_mide_aparte(self):
        with ServidorOllamaFalso([ok(6500)]) as srv:
            srv.demora_carga = 0.2
            c = self.cliente(srv, keep_alive="7m")
            p = c.precalentar()
            r = c.recomendar(RESUMEN, 5000)
        self.assertEqual(srv.cargas, [{"model": "modelo:prueba", "keep_alive": "7m"}])
        self.assertEqual(srv.descargas, [])
        self.assertIs(p["precalentado"], True)
        self.assertGreaterEqual(p["tiempo_ms"], 200)
        self.assertEqual(p["carga_ms"], 1500.0)                 # load_duration (ns) -> ms
        self.assertIsNone(p["error"])
        self.assertIsInstance(p["inicio_epoch_ms"], int)
        self.assertLess(r["llm_latencia_ms"], p["tiempo_ms"] + 5000)   # la carga no entra en la latencia
        self.assertEqual(len(srv.pedidos), 1)                   # precalentar no usa /api/chat

    def test_precalentar_con_error_no_lanza(self):
        with ServidorOllamaFalso([ok(6500)]) as srv:
            srv.estado_carga = 404
            p = self.cliente(srv).precalentar()
        self.assertIs(p["precalentado"], False)
        self.assertEqual((p["error"], p["motivo"]), ("http_404", "modelo no encontrado"))
        sin_servidor = cl.ClienteOllama("m", url="http://127.0.0.1:9", **SIN_COSTO).precalentar(timeout_s=2)
        self.assertIs(sin_servidor["precalentado"], False)
        self.assertIn(sin_servidor["error"], (cl.ERROR_CONEXION, cl.TIEMPO_AGOTADO))

    def test_precalentar_llm_falso_no_aplica(self):
        p = cl.LLMFalso(valor=6000, **SIN_COSTO).precalentar()
        self.assertIsNone(p["precalentado"])
        self.assertEqual(p["tiempo_ms"], 0.0)


NVIDIA_FALSO = """import sys, time
while True:
    print("1500, 40, 100.0", flush=True)
    time.sleep(0.05)
"""


class Costo(Temporal):

    def test_sin_nvidia_smi_ni_psutil_quedan_en_null(self):
        r = cl.LLMFalso(valor=6000, medir_costo=True, linea_base_s=1.0, comando_gpu=None,
                        modulo_psutil=None).recomendar(RESUMEN, 5000)
        c = r["llm_costo"]
        self.assertEqual((c["gpu"], c["gpu_reposo"], c["cpu_ram"]), (None, None, None))
        self.assertTrue(any("nvidia-smi no disponible" in a for a in c["avisos"]))
        self.assertTrue(any("psutil no disponible" in a for a in c["avisos"]))
        self.assertLess(r["marcas_tiempo"]["latencia_inicio_epoch_ms"] - r["marcas_tiempo"]["llamada_inicio_epoch_ms"],
                        900)                                               # sin GPU no hay linea base
        r = cl.LLMFalso(valor=6000, **SIN_COSTO).recomendar(RESUMEN, 5000)
        self.assertEqual(r["llm_costo"]["avisos"], ["medicion de costo desactivada"])

    def test_gpu_con_nvidia_smi_falso(self):
        guion = self.ruta("nvidia_smi_falso.py")
        with open(guion, "w", encoding="utf-8") as f:
            f.write(NVIDIA_FALSO)
        c = cl.LLMFalso(valor=6000, latencia_s=0.8, medir_costo=True, linea_base_s=0.6, intervalo_muestreo_s=0.05,
                        comando_gpu=[sys.executable, guion], modulo_psutil=None)
        r = c.recomendar(RESUMEN, 5000)
        g, reposo = r["llm_costo"]["gpu"], r["llm_costo"]["gpu_reposo"]
        self.assertGreaterEqual(g["muestras"], 3)
        self.assertEqual((g["vram_max_mib"], g["uso_prom_pct"], g["potencia_max_w"], g["potencia_prom_w"]),
                         (1500.0, 40.0, 100.0, 100.0))
        # Potencia constante: la integral es 100 W x el tiempo entre la primera y la ultima muestra.
        self.assertAlmostEqual(g["energia_j_estimada"], 100.0 * g["duracion_entre_muestras_s"], delta=0.5)
        self.assertGreaterEqual(reposo["muestras"], 1)
        self.assertAlmostEqual(reposo["energia_reposo_j"], 100.0 * reposo["segundos"], delta=0.5)
        # La linea base queda fuera de la latencia.
        self.assertLess(r["llm_latencia_ms"], 1300)
        self.assertGreaterEqual(r["marcas_tiempo"]["latencia_inicio_epoch_ms"]
                                - r["marcas_tiempo"]["llamada_inicio_epoch_ms"], 550)

    @unittest.skipUnless(mc.psutil is not None, "psutil no esta instalado")
    def test_cpu_y_ram_con_psutil(self):
        c = cl.LLMFalso(valor=6000, latencia_s=0.6, medir_costo=True, linea_base_s=0, comando_gpu=None,
                        intervalo_muestreo_s=0.1, pid_java=os.getpid())       # este proceso hace de "Java"
        cpu = c.recomendar(RESUMEN, 5000)["llm_costo"]["cpu_ram"]
        self.assertGreaterEqual(cpu["java"]["muestras"], 3)
        self.assertGreater(cpu["java"]["rss_max_mib"], 1)
        self.assertGreaterEqual(cpu["nucleos"], 1)
        m = mc.MuestreadorProcesos(0.05, prefijo="python")
        m.iniciar()
        time.sleep(0.3)
        m.detener()
        self.assertGreaterEqual(m.resultado()["ollama"]["procesos_max"], 1)

    def test_integral_trapecio(self):
        self.assertAlmostEqual(mc.integral_trapecio([0, 1, 2, 4], [10, 20, 20, None]), 15 + 20)
        self.assertEqual(mc.integral_trapecio([0], [5]), 0)


class Agregacion(Temporal):

    def test_media_mediana_p95_maximo(self):
        def llamada(lat, tokens, modelo="m1"):
            return {"llm_tipo": "ollama", "llm_modelo": modelo, "llm_latencia_ms": lat, "llm_n_reintentos": 0,
                    "llm_ollama": {"tokens_prompt": tokens, "tokens_generados": 10},
                    "llm_costo": {"gpu": None, "gpu_reposo": None}}
        with open(self.ruta("a.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "llamadas": [llamada(100, 700), llamada(200, 710)]}, f)
        with open(self.ruta("b.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "llamadas": [llamada(300, 720), llamada(400, 730), llamada(50, 1, "m2")]}, f)
        filas = cl.agregar_registros([self.ruta("a.json"), self.ruta("b.json")], self.ruta("costo.csv"))
        lat = [f for f in filas if f["llm_modelo"] == "m1" and f["metrica"] == "latencia_ms"][0]
        self.assertEqual((lat["n"], lat["media"], lat["mediana"], lat["p95"], lat["maximo"]), (4, 250, 250, 385, 400))
        vram = [f for f in filas if f["llm_modelo"] == "m1" and f["metrica"] == "vram_max_mib"][0]
        self.assertEqual((vram["n"], vram["media"]), (0, ""))
        self.assertEqual(len([f for f in filas if f["llm_modelo"] == "m2"]), len(cl.METRICAS_AGREGADAS))
        with open(self.ruta("costo.csv"), encoding="utf-8") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 2 * len(cl.METRICAS_AGREGADAS))
        self.assertEqual(cl.percentil([5], 95), 5)
        self.assertIsNone(cl.percentil([], 95))


class ComparacionModelos(Temporal):
    """llm/comparar_modelos.py con el LLM falso y con el servidor falso de Ollama."""

    def armar(self):
        armar_corrida(self.ruta("corridas", "base_pequeno_r01"), negociaciones_ejemplo())            # 12 negociaciones
        armar_corrida(self.ruta("corridas", "base_mediano_r01"), negs_con_eventos(BANDERAS, "disconfirm"),
                      escenario="datosShovelTrucksMediano.owl")                                     # 16
        return self.ruta("corridas")

    def test_preparar_y_comparar(self):
        items = cm.preparar_resumenes(self.armar(), (1.0, 0.25))
        self.assertEqual([(i["corrida"], i["escenario"], i["fraccion"], i["resumen"]["cobertura"]["negociaciones_vistas"])
                          for i in items],
                         [("base_mediano_r01", "mediano", 1.0, 16), ("base_mediano_r01", "mediano", 0.25, 4),
                          ("base_pequeno_r01", "pequeno", 1.0, 12), ("base_pequeno_r01", "pequeno", 0.25, 3)])
        self.assertEqual(items[1]["resumen"]["motivo_fin_negociacion"], "en_curso")

        def segun_vistas(resumen, deadline):
            return deadline + 10 * resumen["cobertura"]["negociaciones_vistas"]
        clientes = {"a": cl.LLMFalso(funcion=segun_vistas, **SIN_COSTO),
                    "b": cl.LLMFalso(valor=6000, fallas=["json_invalido"], **SIN_COSTO)}
        avances = []
        filas = cm.comparar(clientes, items, repeticiones=2, al_avanzar=lambda m, h, t, f: avances.append((m, h, t)),
                            antes_de_modelo=lambda m: avances.append(("antes", m)))
        self.assertEqual(len(filas), 2 * 4 * 2)
        self.assertEqual(avances[0], ("antes", "a"))
        self.assertEqual(avances[-1], ("b", 8, 8))
        self.assertEqual([f["primera_llamada"] for f in filas].count(True), 2)
        self.assertEqual([f["repeticion"] for f in filas[:8]], [1, 1, 1, 1, 2, 2, 2, 2])   # repeticiones por fuera
        r = {x["modelo"]: x for x in cm.resumir_modelos(filas)}
        a, b = r["a"], r["b"]
        self.assertEqual((a["llamadas"], a["pct_valido_primer_intento"], a["pct_respaldo"], a["pct_determinista"]),
                         (8, 100.0, 0.0, 100.0))
        # Valores: 5160 y 5040 (mediano completo / 25 %), 5120 y 5030 (pequeno).
        self.assertEqual((a["valores_distintos"], a["recomendacion_min"], a["recomendacion_max"]), (4, 5030, 5160))
        self.assertEqual((a["mediana_pequeno"], a["mediana_mediano"], a["mediana_grande"]), (5075, 5100, ""))
        self.assertEqual(a["cambio_completo_vs_corte_mediana"], 105)                         # 90 y 120
        self.assertEqual((a["mediana_corte_1"], a["mediana_corte_0.25"]), (5140, 5035))      # 5160/5120 y 5040/5030
        self.assertEqual(cm.FRACCIONES, (1.0, 0.25, 0.05))
        self.assertEqual((b["pct_valido_primer_intento"], b["reintentos_promedio"], b["valores_distintos"]),
                         (0.0, 1.0, 1))
        self.assertEqual(filas[-1]["errores"], cl.JSON_INVALIDO)

    def test_determinismo_y_respaldo(self):
        filas = [{"modelo": "m", "corrida": "c", "escenario": "pequeno", "fraccion": 1.0, "repeticion": i + 1,
                  "primera_llamada": i == 0, "recomendacion": v, "respaldo": v is None, "n_intentos": 1 if v else 3,
                  "valido_primer_intento": v is not None, "latencia_ms": 100.0 * (i + 1), "carga_ms": 900.0,
                  "tokens_prompt": 1000, "tokens_por_s": 50.0, "vram_max_mib": 4000.0, "vram_modelo_mib": 2500.0,
                  "energia_gpu_j": 10.0}
                 for i, v in enumerate([6000, 6000, None])]
        filas += [dict(f, corrida="d", fraccion=0.25, recomendacion=7000, respaldo=False, n_intentos=1,
                       valido_primer_intento=True, primera_llamada=False) for f in filas]
        r = cm.resumir_modelos(filas)[0]
        self.assertEqual(r["pct_determinista"], 50.0)            # (c, 1.0) mezcla 6000 y respaldo; (d, 0.25) estable
        self.assertEqual(r["pct_respaldo"], round(100 / 6.0, 1))
        self.assertEqual(r["carga_en_frio_ms"], 900.0)
        self.assertEqual(r["latencia_p50_ms"], 200.0)            # sin la primera llamada: 200 300 100 200 300
        self.assertEqual((r["vram_modelo_mib"], r["vram_max_mib"]), (2500.0, 4000.0))

    def test_verificar_y_descargar_con_servidor_falso(self):
        with ServidorOllamaFalso([ok(6000)], modelos=[{"name": "qwen2.5:3b"}, {"name": "llama3.2:latest"}],
                                 cargados=[{"name": "qwen2.5:3b"}]) as srv:
            version, faltan = cm.verificar_ollama(srv.url, ["qwen2.5:3b", "llama3.2", "phi4-mini:3.8b"])
            self.assertEqual((version, faltan), ("0.12.6", ["phi4-mini:3.8b"]))
            self.assertEqual(cm.descargar_modelos_cargados(srv.url), ["qwen2.5:3b"])
        self.assertEqual(srv.descargas, [{"model": "qwen2.5:3b", "keep_alive": 0}])
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen(4)
        puerto = s.getsockname()[1]

        def cortar():
            while True:
                try:
                    conexion, _ = s.accept()
                except OSError:
                    return
                conexion.close()
        threading.Thread(target=cortar, daemon=True).start()
        try:
            with self.assertRaises(RuntimeError):
                cm.verificar_ollama("http://127.0.0.1:%d" % puerto, ["x"])
            self.assertEqual(cm.descargar_modelos_cargados("http://127.0.0.1:%d" % puerto), [])
        finally:
            s.close()
        self.assertEqual(cm.nombre_archivo("qwen3:4b-instruct-2507-q4_K_M"), "qwen3_4b-instruct-2507-q4_K_M")

    def test_linea_de_comandos_con_falso(self):
        corridas = self.armar()
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            cm.main(["--corridas", corridas, "--salida", self.ruta("out"), "--falso", "6500", "--repeticiones", "2",
                     "--sin-costo", "--modelos", "m1,m2"])
        self.assertEqual(sorted(os.listdir(self.ruta("out"))),
                         ["comparacion_tabla.md", "costo.csv", "parametros.json", "registros", "respuestas.csv",
                          "resumen_modelos.csv"])
        self.assertEqual(sorted(os.listdir(self.ruta("out", "registros"))), ["falso_m1.json", "falso_m2.json"])
        # 2 corridas x 3 cortes por defecto (1, 0.25, 0.05) x 2 repeticiones
        self.assertEqual(len(leer_json(self.ruta("out", "registros", "falso_m1.json"))["llamadas"]), 12)
        with open(self.ruta("out", "resumen_modelos.csv"), encoding="utf-8") as f:
            r = list(csv.DictReader(f))
        self.assertEqual([(x["modelo"], x["llamadas"], x["recomendacion_mediana"]) for x in r],
                         [("m1", "12", "6500"), ("m2", "12", "6500")])
        self.assertEqual([k for k in r[0] if k.startswith("mediana_corte_")],
                         ["mediana_corte_1", "mediana_corte_0.25", "mediana_corte_0.05"])
        self.assertEqual(leer_json(self.ruta("out", "parametros.json"))["fracciones"], [1.0, 0.25, 0.05])
        with open(self.ruta("out", "comparacion_tabla.md"), encoding="utf-8") as f:
            self.assertIn("NO dice que modelo mejora el plan", f.read())
        self.assertEqual(leer_json(self.ruta("out", "parametros.json"))["num_ctx"], 4096)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):     # salida no vacia
            cm.main(["--corridas", corridas, "--salida", self.ruta("out"), "--falso", "6500"])

    def test_sonda_cambia_solo_el_deadline_vigente(self):
        items = cm.preparar_resumenes(self.armar(), (1.0,))
        original = items[0]
        copia = cm.aplicar_deadline_ficticio(original, 3000)
        # El original no cambia.
        self.assertEqual((original["deadline_ms"], original["resumen"]["deadline_ms"], original["sonda"]),
                         (5000, 5000, False))
        self.assertEqual(original["resumen"]["parametros_negociacion"]["deadline_ms"], 5000)
        # La copia cambia solo los tres lugares; el resto del resumen es identico.
        self.assertEqual((copia["deadline_ms"], copia["deadline_real_ms"], copia["sonda"]), (3000, 5000, True))
        self.assertEqual(copia["resumen"]["deadline_ms"], 3000)
        self.assertEqual(copia["resumen"]["parametros_negociacion"]["deadline_ms"], 3000)
        a, b = copy.deepcopy(original["resumen"]), copy.deepcopy(copia["resumen"])
        for r in (a, b):
            r.pop("deadline_ms")
            r["parametros_negociacion"].pop("deadline_ms")
        self.assertEqual(a, b)
        self.assertEqual(copia["resumen"]["plan"], original["resumen"]["plan"])

        # El modelo recibe el deadline ficticio en $deadline_actual y en el resumen.
        vistos = []

        def menos_quinientos(resumen, deadline):
            vistos.append((resumen["deadline_ms"], deadline))
            return deadline - 500
        sonda = [cm.aplicar_deadline_ficticio(i, d) for i in items for d in (3000, 5000, 8000)]
        filas = cm.comparar({"m": cl.LLMFalso(funcion=menos_quinientos, **SIN_COSTO)}, sonda, repeticiones=1)
        self.assertEqual(vistos, [(d, d) for _ in items for d in (3000, 5000, 8000)])
        self.assertEqual([(f["deadline_vigente"], f["recomendacion"], f["sonda"]) for f in filas[:3]],
                         [(3000, 2500, True), (5000, 4500, True), (8000, 7500, True)])
        tabla = cm.tabla_sonda(filas)
        self.assertIn("SOLO para ver si el modelo repite o ancla", tabla)
        self.assertEqual(tabla.count("| relativa |"), 2)                       # una fila por corrida
        # Cada (corrida, corte, deadline) es una entrada aparte: no se mezclan al medir el determinismo.
        r = cm.resumir_modelos(filas + [dict(f, repeticion=2) for f in filas])[0]
        self.assertEqual(r["pct_determinista"], 100.0)

    def test_clasificar_sonda(self):
        self.assertEqual(cm.clasificar_sonda({3000: 6000, 5000: 6000, 8000: 6000}), "fija")
        self.assertEqual(cm.clasificar_sonda({3000: 2500, 5000: 4500, 8000: 7500}), "relativa")
        self.assertEqual(cm.clasificar_sonda({3000: 4000, 5000: 4000, 8000: 6000}), "otra")
        self.assertEqual(cm.clasificar_sonda({3000: None, 5000: 4000}), "con respaldo")
        self.assertEqual(cm.clasificar_sonda({}), "con respaldo")

    def test_linea_de_comandos_sonda_y_registros(self):
        corridas = self.armar()
        registros = self.ruta("registros_locales", "sonda")
        with contextlib.redirect_stdout(io.StringIO()):
            cm.main(["--corridas", corridas, "--salida", self.ruta("out"), "--falso", "6000", "--sin-costo",
                     "--modelos", "m1", "--repeticiones", "1", "--fracciones", "1,0.25",
                     "--sonda-deadlines", "3000,5000,8000", "--registros", registros])
        self.assertEqual(sorted(os.listdir(self.ruta("out"))),
                         ["comparacion_tabla.md", "costo.csv", "parametros.json", "respuestas.csv",
                          "resumen_modelos.csv", "sonda_tabla.md"])                  # sin registros/ en la salida
        self.assertEqual(os.listdir(registros), ["falso_m1.json"])
        # 2 corridas x 2 cortes x 3 deadlines x 1 repeticion
        self.assertEqual(len(leer_json(os.path.join(registros, "falso_m1.json"))["llamadas"]), 12)
        with open(self.ruta("out", "respuestas.csv"), encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual(sorted({x["deadline_vigente"] for x in filas}), ["3000", "5000", "8000"])
        self.assertEqual({x["sonda"] for x in filas}, {"True"})
        with open(self.ruta("out", "sonda_tabla.md"), encoding="utf-8") as f:
            tabla = f.read()
        self.assertEqual(tabla.count("| fija |"), 4)                                 # valor fijo: siempre 6000
        p = leer_json(self.ruta("out", "parametros.json"))
        self.assertEqual(p["sonda"]["deadlines_vigentes"], [3000, 5000, 8000])
        self.assertEqual((p["plantilla_version"], p["resumen_version"], p["registros"]), ("v4", 4, registros))
        # Validaciones: deadline fuera de rango, texto invalido, carpeta de registros con archivos.
        for malo in (["--sonda-deadlines", "0"], ["--sonda-deadlines", "abc"],
                     ["--registros", registros]):
            with self.subTest(args=malo), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                cm.main(["--corridas", corridas, "--salida", self.ruta("otra"), "--falso", "6000"] + malo)
        # Sin --sonda-deadlines la ronda principal no escribe sonda_tabla.md y marca sonda False.
        with contextlib.redirect_stdout(io.StringIO()):
            cm.main(["--corridas", corridas, "--salida", self.ruta("principal"), "--falso", "6000", "--sin-costo",
                     "--modelos", "m1", "--repeticiones", "1", "--fracciones", "1"])
        self.assertNotIn("sonda_tabla.md", os.listdir(self.ruta("principal")))
        self.assertIsNone(leer_json(self.ruta("principal", "parametros.json"))["sonda"])

    def test_linea_de_comandos_con_servidor_falso(self):
        corridas = self.armar()
        with ServidorOllamaFalso([ok(6400)]) as srv:
            with contextlib.redirect_stdout(io.StringIO()):
                cm.main(["--corridas", corridas, "--salida", self.ruta("out"), "--url", srv.url, "--modelos",
                         "modelo:prueba", "--repeticiones", "1", "--fracciones", "1", "--sin-costo"])
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):   # modelo no descargado
                cm.main(["--corridas", corridas, "--salida", self.ruta("out2"), "--url", srv.url,
                         "--modelos", "otro:1b"])
        self.assertEqual(len(srv.pedidos), 2)                                           # 2 corridas x 1 corte x 1
        self.assertEqual(srv.pedidos[0]["options"]["num_ctx"], 4096)
        self.assertEqual(srv.descargas, [{"model": "modelo:prueba", "keep_alive": 0}])
        with open(self.ruta("out", "respuestas.csv"), encoding="utf-8") as f:
            self.assertEqual([x["recomendacion"] for x in csv.DictReader(f)], ["6400", "6400"])
        self.assertEqual(leer_json(self.ruta("out", "parametros.json"))["ollama_version"], "0.12.6")


# ── Corridas reales (solo si TDS_CORRIDAS apunta a la carpeta) ──────────────

CORRIDAS = os.environ.get("TDS_CORRIDAS")


class AnalisisNDisparador(Temporal):
    """llm/analisis_n_disparador.py: N desde el que el resumen cortado en N queda cerca del final."""

    def test_n_cerca_se_queda_dentro(self):
        serie = [50, 0, 10, 2, 1, 1]                         # final = 1
        self.assertEqual(an.n_cerca(serie, 1, 1), 4)          # el 10 (N=3) es el ultimo fuera de +-1
        self.assertEqual(an.n_cerca(serie, 1, 10), 2)         # solo el 50 queda fuera de +-10
        self.assertEqual(an.n_cerca([5, 0, 5], 5, 1), 3)      # toca la banda en N=1 pero sale en N=2
        self.assertEqual(an.n_cerca([1, 1], 1, 1), 1)
        self.assertEqual(an.n_cerca([0.9, 1.1], 1.1, 0.2), 1)  # borde: |0.9 - 1.1| = 0.2 cuenta como dentro

    def test_corrida_sintetica(self):
        carpeta = self.ruta("base_pequeno_r01")
        armar_corrida(carpeta, negociaciones_ejemplo())
        a = an.analizar_corrida(carpeta)
        self.assertEqual((a["escenario"], a["total"], len(a["filas"])), ("pequeno", 12, 12))
        completo = rl.resumir_corrida(carpeta)["totales"]
        for t in an.TASAS:
            self.assertEqual(a["final"][t], completo[t])         # N = total da el resumen completo
            serie = [f[t] for f in a["filas"]]
            for tol in an.TOLERANCIAS:
                n = a["cerca"][(t, tol)]
                self.assertTrue(all(abs(v - completo[t]) <= tol + 1e-9 for v in serie[n - 1:]))
                if n > 1:
                    self.assertGreater(abs(serie[n - 2] - completo[t]), tol)
        for tol in an.TOLERANCIAS:
            self.assertEqual(a["cerca"][(an.LAS_CUATRO, tol)], max(a["cerca"][(t, tol)] for t in an.TASAS))
        self.assertEqual(a["filas"][3]["pct_llega_deadline"],
                         rl.resumir(a_negs(carpeta)[:4], 5000)["totales"]["pct_llega_deadline"])
        self.assertTrue(a["comprobacion"]["prefijo_en_vivo"])
        self.assertEqual(a["n_fase"], 12)
        self.assertEqual(an.puntos_log(12)[0], 1)
        self.assertEqual(an.puntos_log(12)[-1], 12)

    def test_salidas(self):
        for r in ("r01", "r02"):
            armar_corrida(self.ruta("corr", "base_pequeno_" + r), negociaciones_ejemplo())
        analisis = an.analizar(self.ruta("corr"), avisar=lambda m: None)
        salida = self.ruta("salida")
        an.escribir_salidas(analisis, salida)
        self.assertEqual(sorted(os.listdir(salida)), ["curvas.csv", "fase_y_candidatos.csv", "graficos", "n_cerca.csv",
                                                      "tabla.md"])
        self.assertEqual(len(os.listdir(os.path.join(salida, "graficos"))), 4)
        with open(os.path.join(salida, "tabla.md"), encoding="utf-8") as f:
            tabla = f.read()
        for texto in ("## Conclusión en lenguaje simple", "**(a) Esperar", "**(b) Disparar", "**Recomendación**",
                      "**Las cuatro a la vez**", "## Pequeño", "| recomendado |"):
            self.assertIn(texto, tabla)
        self.assertEqual(analisis[0]["n_recomendado"], 12)       # 90 % de llega en la 12 -> redondeo a 10 -> 20, tope 12
        with open(os.path.join(salida, "n_cerca.csv"), encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual(len(filas), 2 * (len(an.TASAS) + 1 + len(an.TASAS_EXTRA)) * len(an.TOLERANCIAS))
        with open(os.path.join(salida, "graficos", "pequeno_pct_llega_deadline.svg"), encoding="utf-8") as f:
            svg = f.read()
        self.assertTrue(svg.startswith("<svg") and svg.rstrip().endswith("</svg>"))
        self.assertEqual(svg.count("<path "), 2)                  # una linea por corrida
        with self.assertRaises(ValueError):
            an.analizar(self.ruta("vacia"), avisar=lambda m: None)


class ReintentosAPI(unittest.TestCase):
    """Reintentos ante errores pasajeros de la API remota (Gemini): 429/408/5xx, tiempo agotado y conexion se
    reintentan hasta 3 veces con esperas de 5, 30 y 120 s; el resto detiene de inmediato."""

    def cliente(self, errores, **extra):
        errores = list(errores)

        class Falso(cl.LLMFalso):
            def _llamar(yo, *a, **k):
                if errores:
                    e = errores.pop(0)
                    if e is not None:
                        raise cl.ErrorAPILLM(e, "simulado")
                return super()._llamar(*a, **k)
        c = Falso(valor=6000, **dict(SIN_COSTO, **extra))
        c.esperas = []
        c._dormir = c.esperas.append
        return c

    def test_que_es_pasajero(self):
        for codigo in ("http_429", "http_408", "http_500", "http_503", "http_504", cl.TIEMPO_AGOTADO,
                       cl.ERROR_CONEXION):
            self.assertTrue(cl.es_pasajero(codigo), codigo)
        for codigo in ("http_400", "http_401", "http_403", "http_404", "http_?", "sdk_no_instalado", cl.ERROR_SDK,
                       "UNAVAILABLE"):
            self.assertFalse(cl.es_pasajero(codigo), codigo)
        self.assertEqual(cl.ESPERAS_REINTENTO_API_S, (5, 30, 120))

    def test_reintenta_y_registra(self):
        c = self.cliente(["http_503", "http_429"], latencia_s=0.0)
        r = c.recomendar(RESUMEN, 5000)
        self.assertEqual(c.esperas, [5, 30])
        self.assertEqual(r["llm_deadline_aplicado_ms"], 6000)
        self.assertEqual((r["llm_n_intentos"], r["llm_reintentos_api"], r["llm_reintentos_api_espera_s"]), (1, 2, 35))
        d = r["llm_reintentos_api_detalle"]
        self.assertEqual([(x["intento"], x["reintento"], x["codigo"], x["espera_s"]) for x in d],
                         [(1, 1, "http_503", 5), (1, 2, "http_429", 30)])
        self.assertTrue(all("envio_ms" in x and "inicio_epoch_ms" in x for x in d))
        self.assertEqual(len(r["llm_intentos"][0]["reintentos_api"]), 2)

    def test_latencia_incluye_reintentos(self):
        c = self.cliente(["http_500"])
        c._dormir = time.sleep
        c.esperas_api_s = (0.2,)
        r = c.recomendar(RESUMEN, 5000)
        self.assertGreaterEqual(r["llm_latencia_ms"], 200)
        self.assertGreaterEqual(r["llm_intentos"][0]["latencia_ms"], 200)

    def test_sin_errores_no_hay_reintentos(self):
        r = self.cliente([]).recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_reintentos_api"], r["llm_reintentos_api_espera_s"], r["llm_reintentos_api_detalle"]),
                         (0, 0, []))

    def test_se_rinde_tras_3_reintentos(self):
        c = self.cliente([cl.TIEMPO_AGOTADO] * 4 + [None])
        with self.assertRaises(cl.ErrorAPILLM) as ctx:
            c.recomendar(RESUMEN, 5000)
        self.assertEqual(c.esperas, [5, 30, 120])
        e = ctx.exception
        self.assertEqual(len(e.reintentos), 3)
        self.assertIn("tras 3 reintentos", str(e))
        self.assertEqual(len(e.intentos), 1)
        self.assertEqual(len(e.intentos[0]["reintentos_api"]), 3)

    def test_no_pasajero_detiene_de_inmediato(self):
        for codigo in ("http_401", "http_403", "http_404"):
            c = self.cliente([codigo, None])
            with self.assertRaises(cl.ErrorAPILLM) as ctx:
                c.recomendar(RESUMEN, 5000)
            self.assertEqual(c.esperas, [], codigo)
            self.assertEqual(ctx.exception.reintentos, [])

    def test_pasajero_y_luego_no_pasajero(self):
        c = self.cliente(["http_503", "http_403"])
        with self.assertRaises(cl.ErrorAPILLM) as ctx:
            c.recomendar(RESUMEN, 5000)
        self.assertEqual(c.esperas, [5])
        self.assertEqual(ctx.exception.codigo, "http_403")
        self.assertEqual(len(ctx.exception.reintentos), 1)

    def test_reintentos_por_intento_con_respuesta_invalida(self):
        # intento 1: respuesta invalida; intento 2: un 503 y luego responde bien
        c = self.cliente([None, "http_503"])
        c.fallas = [cl.JSON_INVALIDO]
        r = c.recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_n_intentos"], r["llm_reintentos_api"]), (2, 1))
        self.assertEqual(r["llm_reintentos_api_detalle"][0]["intento"], 2)

    def test_ollama_no_cambia(self):
        # ErrorLLM (Ollama, LLM falso) sigue el camino de los intentos, sin reintentos de la API
        c = self.cliente([])
        c.fallas = [cl.ERROR_CONEXION] * 3
        r = c.recomendar(RESUMEN, 5000)
        self.assertEqual((r["llm_uso_respaldo"], r["llm_reintentos_api"], c.esperas), (True, 0, []))

    def test_registro_de_la_llamada(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "llm_registro.json")
            c = self.cliente(["http_502"], ruta_registro=ruta)
            c.recomendar(RESUMEN, 5000, contexto={"caso": 1})
            with open(ruta, encoding="utf-8") as fh:
                ll = json.load(fh)["llamadas"][0]
            self.assertEqual(ll["llm_reintentos_api"], 1)
            self.assertEqual(ll["llm_reintentos_api_detalle"][0]["codigo"], "http_502")


class ErroresGemini(unittest.TestCase):
    """Clasificacion de las excepciones del SDK de Gemini y reintentos de info_modelo, con un SDK falso."""

    class APIError(Exception):
        def __init__(self, code):
            super().__init__("error %s" % code)
            self.code = code

    def gemini(self):
        g = cl.ClienteGemini("gemini-3.5-flash-lite",
                             proyecto="proyecto-falso", **SIN_COSTO)
        g._errores = type("errores", (), {"APIError": self.APIError})
        g.esperas = []
        g._dormir = g.esperas.append
        return g

    def test_clasificacion(self):
        g = self.gemini()
        casos = [(self.APIError(429), "http_429", True), (self.APIError(503), "http_503", True),
                 (self.APIError(500), "http_500", True), (self.APIError(401), "http_401", False),
                 (self.APIError(403), "http_403", False), (self.APIError(404), "http_404", False),
                 (TimeoutError("t"), cl.TIEMPO_AGOTADO, True), (ConnectionResetError("r"), cl.ERROR_CONEXION, True),
                 (ValueError("bug"), cl.ERROR_SDK, False)]
        for exc, codigo, pasajero in casos:
            e = g._error_api(exc)
            self.assertEqual((e.codigo, e.pasajero), (codigo, pasajero), exc)

    def test_info_modelo_reintenta(self):
        g = self.gemini()
        errores = [self.APIError(503)]
        modelo = type("m", (), {"name": "publishers/google/models/x", "version": "1"})

        class Modelos:
            def get(yo, model):
                if errores:
                    raise errores.pop(0)
                return modelo
        g._cliente = type("c", (), {"models": Modelos()})()
        info = g.info_modelo()
        self.assertEqual(g.esperas, [5])
        self.assertEqual(len(info["llm_modelo_detalles"]["reintentos_api_info_modelo"]), 1)

    def test_info_modelo_404_no_reintenta(self):
        g = self.gemini()

        class Modelos:
            def get(yo, model):
                raise ErroresGemini.APIError(404)
        g._cliente = type("c", (), {"models": Modelos()})()
        with self.assertRaises(cl.ErrorAPILLM) as ctx:
            g.info_modelo()
        self.assertEqual((ctx.exception.codigo, g.esperas), ("http_404", []))


class AvisoArranque(Temporal):
    """llm/prueba_aviso_arranque.py: plantilla v4 contra v5 (aviso de arranque), con el LLM falso."""
    CORTES = {"pequeno": 4, "mediano": 5}

    def armar(self):
        armar_corrida(self.ruta("corr", "base_pequeno_r01"), negociaciones_ejemplo())                # 12
        armar_corrida(self.ruta("corr", "base_mediano_r01"), negs_con_eventos(BANDERAS, "disconfirm"),
                      escenario="datosShovelTrucksMediano.owl")                                     # 16
        return self.ruta("corr")

    def test_plantilla_v5(self):
        resumen = {"motivo_fin_negociacion": "en_curso"}
        v4 = cl.LLMFalso(valor=5000, plantilla=pa.PLANTILLAS["v4"], **SIN_COSTO)
        v5 = cl.LLMFalso(valor=5000, plantilla=pa.PLANTILLAS["v5"], **SIN_COSTO)
        self.assertEqual((v4.version_plantilla, v5.version_plantilla), ("v4", "v5"))
        self.assertEqual(os.path.basename(os.path.dirname(pa.PLANTILLAS["v5"])), "historico")     # solo E30
        p4, p5 = v4.armar_prompt(resumen, 5000), v5.armar_prompt(resumen, 5000)
        aviso = ("Si motivo_fin_negociacion es 'en_curso', el resumen cubre solo las primeras negociaciones de la "
                 "corrida. Al comienzo suelen concentrarse las negociaciones que llegan al deadline y los DISCONFIRM, "
                 "por lo que pct_llega_deadline y pct_disconfirm suelen ser mayores que al final de la corrida. ")
        self.assertNotIn("suelen ser mayores", p4)
        self.assertEqual(p5.replace(aviso, ""), p4)              # la v5 es la v4 mas el aviso, nada mas

    def test_preparar(self):
        items = pa.preparar(self.armar(), self.CORTES)
        self.assertEqual([(i["corrida"], i["corte"], i["n"], i["total"], i["resumen"]["cobertura"]["negociaciones_vistas"],
                           i["resumen"]["motivo_fin_negociacion"], i["resumen"]["plan"] is None) for i in items],
                         [("base_mediano_r01", "N", 5, 16, 5, "en_curso", True),
                          ("base_mediano_r01", "100", 16, 16, 16, "negociacion_completa", False),
                          ("base_pequeno_r01", "N", 4, 12, 4, "en_curso", True),
                          ("base_pequeno_r01", "100", 12, 12, 12, "negociacion_completa", False)])
        with self.assertRaises(ValueError):
            pa.preparar(self.ruta("corr"), {"pequeno": 12, "mediano": 5})       # N debe ser < total
        with self.assertRaises(ValueError):
            pa.preparar(self.ruta("corr"), {"pequeno": 4})                       # falta el N del mediano

    def test_ronda_y_analisis(self):
        items = pa.preparar(self.armar(), self.CORTES)

        def v4(resumen, deadline):
            return 7000 if resumen["motivo_fin_negociacion"] == "en_curso" else 6000

        def v5(resumen, deadline):
            return 4500 if resumen["motivo_fin_negociacion"] == "en_curso" else 6000
        clientes = {"v4": cl.LLMFalso(funcion=v4, plantilla=pa.PLANTILLAS["v4"], **SIN_COSTO),
                    "v5": cl.LLMFalso(funcion=v5, plantilla=pa.PLANTILLAS["v5"], **SIN_COSTO)}
        filas = pa.correr(clientes, items, repeticiones=2)
        self.assertEqual(len(filas), 2 * 4 * 2)
        self.assertEqual([f["primera_llamada"] for f in filas].count(True), 1)
        self.assertEqual({f["plantilla_version"] for f in filas if f["plantilla"] == "v5"}, {"v5"})
        c = {(x["plantilla"], x["corrida"]): x for x in pa.por_corrida(filas)}
        x = c[("v4", "base_pequeno_r01")]
        self.assertEqual((x["rec_n"], x["rec_100"], x["dif_n_menos_100"], x["sube_en_n"], x["estable_n"]),
                         (7000, 6000, 1000, True, True))
        x = c[("v5", "base_mediano_r01")]
        self.assertEqual((x["rec_n"], x["dif_n_menos_100"], x["sube_en_n"], x["n"]), (4500, -1500, False, 5))
        e = pa.por_escenario(pa.por_corrida(filas))
        self.assertEqual((e[("v4", "pequeno")]["suben_n"], e[("v5", "pequeno")]["suben_n"]), (1, 0))
        self.assertEqual(pa.control_100(filas), (4, []))
        otra = [dict(f, recomendacion=5500) if (f["plantilla"], f["corte"], f["repeticion"]) == ("v5", "100", 2)
                else f for f in filas]
        self.assertEqual(pa.control_100(otra)[1], [("base_mediano_r01", 2, 6000, 5500), ("base_pequeno_r01", 2, 6000, 5500)])
        self.assertIn("Difieren en 2 de 4 pares", pa.tabla_md(otra, {"cortes_n": self.CORTES}))

    def test_menciones_y_salidas(self):
        self.assertTrue(pa.menciona_arranque("Como el resumen esta en_curso, los valores del arranque son altos"))
        self.assertTrue(pa.menciona_arranque("Son las primeras negociaciones"))
        self.assertFalse(pa.menciona_arranque("El 60 % llega al deadline: conviene subirlo"))
        items = pa.preparar(self.armar(), self.CORTES)
        clientes = {k: cl.LLMFalso(valor=6000, plantilla=v, **SIN_COSTO) for k, v in pa.PLANTILLAS.items()}
        salida = self.ruta("salida")
        pa.escribir_salidas(salida, pa.correr(clientes, items, 1), {"cortes_n": self.CORTES, "modelo": "falso"})
        self.assertEqual(sorted(os.listdir(salida)), ["parametros.json", "por_corrida.csv", "respuestas.csv", "tabla.md"])
        with open(os.path.join(salida, "conclusion.md"), "w", encoding="utf-8") as f:
            f.write("## Conclusion de prueba")
        self.assertEqual(pa.main(["--analizar", salida]), 0)
        with open(os.path.join(salida, "tabla.md"), encoding="utf-8") as f:
            tabla = f.read()
        self.assertLess(tabla.index("## Conclusion de prueba"), tabla.index("## Por escenario"))
        self.assertIn("Iguales en los 2 pares", tabla)


def a_negs(carpeta):
    return rl.leer_corrida(carpeta)["negociaciones"]


@unittest.skipUnless(CORRIDAS and glob.glob(os.path.join(CORRIDAS or "", "base_*")),
                     "TDS_CORRIDAS no apunta a una carpeta con corridas base_*")
class CorridasReales(unittest.TestCase):
    """negociacion_inicial.csv solo se usa aca, para validar; asume la zona horaria del PC
    donde se hicieron las corridas (EstadisticasPlanInicial escribe las horas sin zona)."""

    def corridas(self):
        return sorted(d for d in glob.glob(os.path.join(CORRIDAS, "base_*")) if os.path.isdir(d))

    def test_crudo_filtrado_igual_a_negociacion_inicial_y_a_resumen_plan(self):
        for d in self.corridas():
            with self.subTest(corrida=os.path.basename(d)):
                plan = leer_json(os.path.join(d, "resumen_plan.json"))
                a = rl.resumir_corrida(d, ultimas_k=5)
                b = rl.resumir_corrida(d, formato=rl.FORMATO_INICIAL, ultimas_k=5)
                a.pop("fuente"), b.pop("fuente")
                self.assertEqual(a, b)
                t = a["totales"]["por_motivo"]
                self.assertEqual(a["cobertura"]["negociaciones_vistas"], plan["negociaciones_total"])
                self.assertEqual(t.get(G, 0), plan["negociaciones_con_ganador"])
                self.assertEqual(t, plan["negociaciones_por_motivo"])
                # resumen_plan usa contains (EstadisticasPlanInicial.java:357): suma los dos motivos.
                self.assertEqual(t.get(SP, 0) + t.get(CD, 0), plan["negociaciones_sin_propuestas"])
                self.assertEqual(a["motivo_fin_negociacion"], plan["motivo_fin_negociacion"])

    def test_bloque_plan_igual_a_resumen_plan(self):
        for d in self.corridas():
            with self.subTest(corrida=os.path.basename(d)):
                plan = leer_json(os.path.join(d, "resumen_plan.json"))
                r = rl.resumir_corrida(d)
                self.assertEqual(r["version_resumen"], 4)
                self.assertEqual(r["plan"], {k: plan[k] for k in rl.CAMPOS_PLAN})
                self.assertIsNone(rl.resumir_corrida(d, fraccion=0.05)["plan"])

    def test_mensajes_igual_a_envios_por_tipo(self):
        for d in self.corridas():
            with self.subTest(corrida=os.path.basename(d)):
                plan = leer_json(os.path.join(d, "resumen_plan.json"))
                m = rl.resumir_corrida(d, mensajes=True)["mensajes"]
                self.assertEqual(m["envios_por_performative"], plan["envios_por_tipo"])
                self.assertEqual(m["envios_total"], plan["envios_total"])


    def test_fase_inicial_cuadra_con_resumen_plan(self):
        for d in self.corridas():
            with self.subTest(corrida=os.path.basename(d)):
                datos = rl.leer_corrida(d)
                f = cb.fase_inicial(datos["negociaciones"], datos["configuracion"]["deadline_ms"])
                por_motivo = datos["resumen_plan"]["negociaciones_por_motivo"]
                self.assertEqual(f["disconfirm_total"], por_motivo.get(DC, 0))
                self.assertEqual(f["negociaciones"], datos["resumen_plan"]["negociaciones_total"])
                self.assertLessEqual(f["disconfirm_90"], f["disconfirm_ultimo"])
                r = rl.resumir(datos["negociaciones"], datos["configuracion"]["deadline_ms"])
                self.assertEqual(round(100.0 * f["llega_total"] / f["negociaciones"], 1),
                                 r["totales"]["pct_llega_deadline"])

    def test_monitor_en_vivo_igual_a_la_calibracion(self):
        """Una corrida real copiada a un temporal en trozos: el monitor dispara igual que la reproduccion."""
        d = sorted(glob.glob(os.path.join(CORRIDAS, "base_pequeno_*")))[0]
        crudo = glob.glob(os.path.join(d, "registros_negociacion", "*negotiations.csv"))[0]
        datos = rl.leer_corrida(d)
        config = {"regla": "tasa_llega_deadline", "ventana": 25, "umbral": 0.1, "max_disparos": None, "espera": 50}
        esperados = [x["n_vistas"] for x in cb.reproducir_corrida(config, 5000, datos["negociaciones"])]
        self.assertTrue(esperados)
        with open(crudo, "rb") as f:
            texto = f.read()
        tmp = tempfile.mkdtemp(prefix="test_llm_")
        try:
            ruta = os.path.join(tmp, "vivo.csv")
            m = dp.MonitorEnVivo(ruta, dp.crear_regla(config, 5000), captura_ms=datos["captura_ms"])
            for i in range(0, len(texto), 4093):
                with open(ruta, "ab") as f:
                    f.write(texto[i:i + 4093])
                m.revisar()
            self.assertEqual([x["n_vistas"] for x in m.disparos], esperados)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


    def test_resumenes_para_comparar_modelos(self):
        items = cm.preparar_resumenes(CORRIDAS, (1.0, 0.25))
        self.assertEqual(len(items), 30)
        self.assertEqual({i["escenario"] for i in items}, {"pequeno", "mediano", "grande"})
        self.assertTrue(all(i["deadline_ms"] == 5000 and i["tope"] is None for i in items))
        self.assertLess(max(rl.tamano_resumen(i["resumen"])["tokens_estimados"] for i in items), 1000)


if __name__ == "__main__":
    unittest.main()
