"""Pruebas de las piezas comunes del componente LLM (carpeta llm/).

Datos sinteticos de resultado conocido; no levantan JADE ni necesitan Ollama.
Las pruebas con corridas reales se saltan si la variable de entorno
TDS_CORRIDAS no apunta a la carpeta con las corridas base (base_*/).

Uso (desde la raiz del repo):  python3 -m unittest pruebas.test_llm   (en Windows: python)
"""
import contextlib
import glob
import io
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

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
        self.assertEqual(t["pct_sin_propuestas"], round(100 * 5 / 12, 1))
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
        self.assertEqual(tr[1]["pct_sin_propuestas"], 25.0)    # RF, SP, SC, G
        self.assertEqual(tr[1]["duracion_mediana_ms"], 4344.5)  # ordenadas 3600 3700 4989 5010
        self.assertEqual(tr[2]["pct_disconfirm"], 25.0)
        self.assertEqual(set(tr[0]), {"tramo", "negociaciones", "pct_con_ganador", "pct_sin_propuestas",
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
                                   "motivo_fin_negociacion", "cobertura", "totales", "tramos", "por_pala",
                                   "mensajes", "ultimas_filas"])
        self.assertEqual(r["motivo_fin_negociacion"], "en_curso")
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


class Corrida(Temporal):
    """Carpeta de corrida sintetica con la misma estructura que corridas/<etiqueta>/."""

    def armar(self, negs, extra_crudo=()):
        os.makedirs(self.ruta("registros_negociacion"))
        cfg = {"escenario": "datosShovelTrucksPequeno.owl", "palas": 3, "camiones": 15, "deadline_ms": 5000,
               "pesos_seleccion_pala": {"w_espera_pala": 2.0, "w_viaje_vacio": 1.0, "w_viaje_cargado": 1.0,
                                        "w_espera_descarga": 1.5, "w_capacidad": 1000.0},
               "paso_reoferta_ms": 60000, "umbral_confirmacion_ms": 60000, "prob_disconfirm": 0.5,
               "tope_negociacion_min": None, "origen_parametros": {"deadline_ms": "codigo"}, "git_commit": "abc"}
        captura = max(n.fin_ms for n in negs) + 1
        plan = {"motivo_fin_negociacion": "negociacion_completa", "captura_plan": fecha_local(captura),
                "inicio_primera_negociacion": fecha_local(min(n.inicio_ms for n in negs)),
                "negociaciones_total": len(negs)}
        with open(self.ruta("configuracion.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        with open(self.ruta("resumen_plan.json"), "w", encoding="utf-8") as f:
            json.dump(plan, f)
        escribir(self.ruta("registros_negociacion", "PequenoSinRLnegotiations.csv"), ENCABEZADO_CRUDO,
                 [linea_cruda(n) for n in negs] + list(extra_crudo))
        escribir(self.ruta("negociacion_inicial.csv"), ENCABEZADO_INICIAL, [linea_inicial(n) for n in negs])
        mensajes = [",".join([n.marca, n.pala, "SEND", n.pala, "", "CFP", n.conversacion, "x", "-1"]) for n in negs]
        escribir(self.ruta("registros_negociacion", "PequenoSinRLmessages.csv"), ENCABEZADO_MENSAJES, mensajes)
        return captura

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


# ── Corridas reales (solo si TDS_CORRIDAS apunta a la carpeta) ──────────────

CORRIDAS = os.environ.get("TDS_CORRIDAS")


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

    def test_mensajes_igual_a_envios_por_tipo(self):
        for d in self.corridas():
            with self.subTest(corrida=os.path.basename(d)):
                plan = leer_json(os.path.join(d, "resumen_plan.json"))
                m = rl.resumir_corrida(d, mensajes=True)["mensajes"]
                self.assertEqual(m["envios_por_performative"], plan["envios_por_tipo"])
                self.assertEqual(m["envios_total"], plan["envios_total"])


if __name__ == "__main__":
    unittest.main()
