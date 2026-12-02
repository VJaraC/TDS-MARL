#!/usr/bin/env python3
"""Disparador calibrable (pieza 2 del componente LLM): reglas intercambiables y monitor en vivo.

Las reglas solo usan el CONTENIDO de los registros (cantidad de negociaciones y
tasas). Ninguna usa el reloj: el intervalo del monitor es solo la frecuencia
de lectura.

ORDEN Y EVALUACION
  Las negociaciones se toman en el orden del archivo (orden de cierre; ver
  llm/resumen_logs.py) y no se reordenan. La regla se evalua despues de CADA
  negociacion, no en cada lectura: asi el momento del disparo (en
  negociaciones) no depende de cada cuantos segundos lee el monitor, y la
  calibracion sobre corridas hechas reproduce exactamente lo que pasaria en vivo.

PARAMETROS COMUNES (todas las reglas)
  calentamiento  K: no se evalua hasta haber visto K negociaciones (se evalua
                 desde la negociacion numero max(K, 1)).
  max_disparos   maximo de disparos por corrida (defecto 1; None = sin limite).
  espera         espera minima entre disparos, en negociaciones: despues de un
                 disparo en la negociacion n, el siguiente puede ocurrir desde
                 la n + espera (defecto 0).

REGLAS (umbral U como FRACCION, 0.10 = 10 %; se dispara con tasa > U estricto)
  cada_n                {"n"}: cada n negociaciones (control).
  tasa_llega_deadline   {"ventana", "umbral", "deadline_ms", "tolerancia_ms"=10}:
                        fraccion de las ultimas `ventana` negociaciones con
                        duracion >= deadline_ms - tolerancia_ms.
  tasa_cierre_deadline  {"ventana", "umbral"}: motivo "deadline cumplido. No hubieron propuestas".
  tasa_sin_ganador      {"ventana", "umbral"}: motivo distinto de "recibi inform. ganador acepto".
  tasa_disconfirm       {"ventana", "umbral"}: motivo "recibi Disconfirm". INCLUYE DISCONFIRM
                        ESPURIOS del codigo original (el camion se compara consigo
                        mismo o con CFPs que aun no proceso; H19 en
                        HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md).
  combinacion           {"operador": "y" | "o", "reglas": [...]}: une condiciones.
                        Las reglas internas solo aportan su condicion; calentamiento,
                        max_disparos y espera van en la combinacion.
  Las reglas de ventana solo se evaluan con la ventana LLENA (vistas >= ventana).

CONFIGURACION
  crear_regla({"regla": "tasa_llega_deadline", "ventana": 50, "umbral": 0.10,
               "calentamiento": 30, "max_disparos": 1}, deadline_ms=5000)
  (tambien acepta el texto JSON). deadline_ms se inyecta en las reglas que lo
  necesitan si la configuracion no lo trae. Para agregar una regla: subclase de
  Regla (o de ReglaVentana) y registrar_regla("nombre", Clase).

MONITOR EN VIVO
  MonitorEnVivo(ruta_negotiations_csv, regla, intervalo_s=5).iniciar() lee el
  CSV en vivo cada intervalo_s (con LectorIncremental), evalua la regla y avisa
  cada disparo (al_disparar). No detiene ni modifica la corrida.

Uso desde la linea de comandos (monitor en vivo, imprime los disparos):
  python3 -m llm.disparador <prefijo>negotiations.csv --regla '{"regla": "cada_n", "n": 100}' --deadline 5000
  (en Windows: python)
"""
import argparse
import collections
import json
import sys
import threading
import time

from llm import resumen_logs as rl

COMUNES = ("calentamiento", "max_disparos", "espera")


class Regla:
    """Base de todas las reglas.

    Una subclase define _observar(neg) (actualiza su estado con UNA negociacion)
    y condicion() -> (se_cumple, motivo, valores). La base aplica calentamiento,
    max_disparos y espera, y registra los disparos.
    """
    nombre = None

    def __init__(self, calentamiento=0, max_disparos=1, espera=0):
        if not isinstance(calentamiento, int) or calentamiento < 0:
            raise ValueError("calentamiento debe ser un entero >= 0")
        if max_disparos is not None and (not isinstance(max_disparos, int) or max_disparos < 1):
            raise ValueError("max_disparos debe ser un entero >= 1 o null")
        if not isinstance(espera, int) or espera < 0:
            raise ValueError("espera debe ser un entero >= 0")
        self.calentamiento, self.max_disparos, self.espera = calentamiento, max_disparos, espera
        self._estado_inicial()

    def _estado_inicial(self):
        self.vistas = 0
        self.fin_ultima_ms = None
        self.disparos = []

    def reiniciar(self):
        """Vuelve al estado inicial (misma configuracion)."""
        self._estado_inicial()

    # -- a definir en cada regla --
    def _observar(self, neg):
        pass

    def condicion(self):
        raise NotImplementedError

    def parametros(self):
        """Parametros propios de la regla (sin los comunes), para describirla."""
        return {}

    # -- comun --
    def configuracion(self):
        """Dict equivalente al de crear_regla (sirve para registrar o reproducir la regla)."""
        c = {"regla": self.nombre}
        c.update(self.parametros())
        c.update(calentamiento=self.calentamiento, max_disparos=self.max_disparos, espera=self.espera)
        return c

    def _registrar(self, neg):
        self.vistas += 1
        self.fin_ultima_ms = neg.fin_ms
        self._observar(neg)

    def puede_evaluar(self):
        if self.vistas < max(self.calentamiento, 1):
            return False
        if self.max_disparos is not None and len(self.disparos) >= self.max_disparos:
            return False
        if self.disparos and self.vistas - self.disparos[-1]["n_vistas"] < self.espera:
            return False
        return True

    def actualizar(self, nuevas):
        """Observa las negociaciones nuevas UNA POR UNA, en orden, y devuelve los disparos ocurridos.

        Cada disparo: {"regla", "numero", "n_vistas", "fin_ultima_ms", "motivo", "valores"}.
        n_vistas = negociaciones vistas al disparar (la que disparo es la n_vistas-esima);
        fin_ultima_ms = fin de esa negociacion (hora del registro, epoch ms).
        """
        ocurridos = []
        for neg in nuevas:
            self._registrar(neg)
            if not self.puede_evaluar():
                continue
            ok, motivo, valores = self.condicion()
            if ok:
                d = {"regla": self.nombre, "numero": len(self.disparos) + 1, "n_vistas": self.vistas,
                     "fin_ultima_ms": self.fin_ultima_ms, "motivo": motivo, "valores": valores}
                self.disparos.append(d)
                ocurridos.append(d)
        return ocurridos


class CadaN(Regla):
    """Control: se cumple cada n negociaciones (n, 2n, 3n, ...)."""
    nombre = "cada_n"

    def __init__(self, n, **comunes):
        if not isinstance(n, int) or n < 1:
            raise ValueError("n debe ser un entero >= 1")
        self.n = n
        super().__init__(**comunes)

    def parametros(self):
        return {"n": self.n}

    def condicion(self):
        ok = self.vistas % self.n == 0
        return ok, "%d negociaciones vistas (cada %d)" % (self.vistas, self.n), {"vistas": self.vistas}


class ReglaVentana(Regla):
    """Base de las reglas de tasa en una ventana movil de las ultimas `ventana` negociaciones.

    Una subclase define es_evento(neg) -> bool. Se cumple si la ventana esta llena
    y la fraccion de eventos es > umbral (estricto).
    """
    descripcion_evento = "eventos"

    def __init__(self, ventana, umbral, **comunes):
        if not isinstance(ventana, int) or ventana < 1:
            raise ValueError("ventana debe ser un entero >= 1")
        if isinstance(umbral, bool) or not isinstance(umbral, (int, float)) or not 0 <= umbral <= 1:
            raise ValueError("umbral debe ser una fraccion entre 0 y 1 (0.10 = 10 %)")
        self.ventana, self.umbral = ventana, float(umbral)
        super().__init__(**comunes)

    def _estado_inicial(self):
        super()._estado_inicial()
        self._marcas = collections.deque()
        self._eventos = 0

    def parametros(self):
        return {"ventana": self.ventana, "umbral": self.umbral}

    def es_evento(self, neg):
        raise NotImplementedError

    def _observar(self, neg):
        ev = 1 if self.es_evento(neg) else 0
        self._marcas.append(ev)
        self._eventos += ev
        if len(self._marcas) > self.ventana:
            self._eventos -= self._marcas.popleft()

    def tasa(self):
        """Fraccion de eventos en la ventana, o None si todavia no esta llena."""
        return self._eventos / self.ventana if len(self._marcas) == self.ventana else None

    def condicion(self):
        t = self.tasa()
        valores = {"tasa": None if t is None else round(t, 4), "eventos": self._eventos,
                   "ventana": self.ventana, "umbral": self.umbral}
        if t is None:
            return False, "ventana incompleta", valores
        return (t > self.umbral,
                "%s en las ultimas %d: %d (%.4f %s %.4f)" % (self.descripcion_evento, self.ventana, self._eventos, t,
                                                            ">" if t > self.umbral else "<=", self.umbral),
                valores)


class TasaLlegaDeadline(ReglaVentana):
    nombre = "tasa_llega_deadline"
    descripcion_evento = "llegan al deadline"

    def __init__(self, ventana, umbral, deadline_ms, tolerancia_ms=rl.TOLERANCIA_MS, **comunes):
        if not isinstance(deadline_ms, int) or deadline_ms < 1:
            raise ValueError("deadline_ms debe ser un entero > 0")
        if not isinstance(tolerancia_ms, int) or tolerancia_ms < 0:
            raise ValueError("tolerancia_ms debe ser un entero >= 0")
        self.deadline_ms, self.tolerancia_ms = deadline_ms, tolerancia_ms
        super().__init__(ventana, umbral, **comunes)

    def parametros(self):
        p = super().parametros()
        p.update(deadline_ms=self.deadline_ms, tolerancia_ms=self.tolerancia_ms)
        return p

    def es_evento(self, neg):
        return neg.duracion_ms >= self.deadline_ms - self.tolerancia_ms


class TasaCierreDeadline(ReglaVentana):
    nombre = "tasa_cierre_deadline"
    descripcion_evento = "cerradas por deadline"

    def es_evento(self, neg):
        return neg.motivo == rl.MOTIVO_CIERRE_DEADLINE


class TasaSinGanador(ReglaVentana):
    nombre = "tasa_sin_ganador"
    descripcion_evento = "sin ganador"

    def es_evento(self, neg):
        return neg.motivo != rl.MOTIVO_GANADOR


class TasaDisconfirm(ReglaVentana):
    """Tasa de DISCONFIRM. Incluye los DISCONFIRM espurios del codigo original (H19)."""
    nombre = "tasa_disconfirm"
    descripcion_evento = "DISCONFIRM"

    def es_evento(self, neg):
        return neg.motivo == rl.MOTIVO_DISCONFIRM


class Combinacion(Regla):
    """Une las condiciones de varias reglas con "y" (todas) u "o" (alguna)."""
    nombre = "combinacion"

    def __init__(self, operador, reglas, **comunes):
        if operador not in ("y", "o"):
            raise ValueError('operador debe ser "y" u "o"')
        if not reglas or not all(isinstance(r, Regla) for r in reglas):
            raise ValueError("reglas debe ser una lista no vacia de reglas")
        self.operador, self.reglas = operador, list(reglas)
        super().__init__(**comunes)

    def _estado_inicial(self):
        super()._estado_inicial()
        for r in getattr(self, "reglas", ()):
            r.reiniciar()

    def parametros(self):
        internas = []
        for r in self.reglas:
            c = r.configuracion()
            for k in COMUNES:
                c.pop(k, None)
            internas.append(c)
        return {"operador": self.operador, "reglas": internas}

    def _observar(self, neg):
        for r in self.reglas:
            r._registrar(neg)

    def condicion(self):
        resultados = [r.condicion() for r in self.reglas]
        oks = [ok for ok, _, _ in resultados]
        ok = all(oks) if self.operador == "y" else any(oks)
        motivo = (" Y " if self.operador == "y" else " O ").join(
            "[%s: %s%s]" % (r.nombre, m, "" if o else " (no)") for r, (o, m, _) in zip(self.reglas, resultados))
        return ok, motivo, {"reglas": [v for _, _, v in resultados], "cumplen": oks}


REGLAS = {}


def registrar_regla(nombre, clase):
    """Agrega una regla al registro que usa crear_regla."""
    if not (isinstance(clase, type) and issubclass(clase, Regla)):
        raise TypeError("la clase debe heredar de Regla")
    REGLAS[nombre] = clase


for _c in (CadaN, TasaLlegaDeadline, TasaCierreDeadline, TasaSinGanador, TasaDisconfirm, Combinacion):
    registrar_regla(_c.nombre, _c)


def crear_regla(config, deadline_ms=None, interna=False):
    """Regla desde un dict o texto JSON, ej. {"regla": "tasa_disconfirm", "ventana": 50, "umbral": 0.05}.

    deadline_ms se usa en las reglas que lo necesitan si la configuracion no lo trae.
    ValueError con un mensaje claro si la configuracion no es valida.
    """
    if isinstance(config, str):
        config = json.loads(config)
    if not isinstance(config, dict) or "regla" not in config:
        raise ValueError('la configuracion debe ser un objeto con la clave "regla"')
    c = dict(config)
    nombre = c.pop("regla")
    if nombre not in REGLAS:
        raise ValueError("regla desconocida: %r (conocidas: %s)" % (nombre, ", ".join(sorted(REGLAS))))
    if interna:
        puestos = [k for k in COMUNES if k in c]
        if puestos:
            raise ValueError("en una combinacion, %s van en la combinacion, no en las reglas internas"
                             % ", ".join(puestos))
    clase = REGLAS[nombre]
    if clase is Combinacion:
        c["reglas"] = [crear_regla(x, deadline_ms, interna=True) for x in c.get("reglas") or []]
    elif issubclass(clase, TasaLlegaDeadline) and "deadline_ms" not in c:
        if deadline_ms is None:
            raise ValueError("%s necesita deadline_ms" % nombre)
        c["deadline_ms"] = deadline_ms
    try:
        return clase(**c)
    except TypeError as e:
        raise ValueError("parametros invalidos para %s: %s" % (nombre, e))


def reproducir(regla, negs):
    """Reinicia la regla y la evalua sobre negs (en orden). Devuelve todos los disparos."""
    regla.reiniciar()
    return regla.actualizar(negs)


# ── Monitor en vivo ─────────────────────────────────────────────────────────

class MonitorEnVivo:
    """Lee <prefijo>negotiations.csv en vivo cada intervalo_s segundos, evalua la regla y avisa.

    Cada disparo entregado (y guardado en self.disparos) agrega a lo de Regla.actualizar:
      negociaciones           las negociaciones vistas HASTA LA FILA QUE DISPARO (lista de Negociacion)
      negociaciones_leidas    cuantas negociaciones (fase inicial) se habian leido al detectarlo
      filas_leidas            filas de datos leidas del archivo al detectarlo (antes del filtro)
      fin_ultima_ms           fin de la fila que disparo (hora del registro, epoch ms)
      hora_deteccion_ms       reloj del PC al detectarlo (solo informativo; las reglas no lo usan)
    No detiene ni modifica la corrida (eso lo haran P2 y P3).
    Si el archivo se achica (empezo otra corrida), se descartan las negociaciones
    vistas, se reinicia la regla y se anota en avisos.
    """

    def __init__(self, ruta, regla, intervalo_s=5.0, captura_ms=None, al_disparar=None):
        if intervalo_s <= 0:
            raise ValueError("intervalo_s debe ser > 0")
        self.ruta, self.regla, self.intervalo_s = ruta, regla, intervalo_s
        self.al_disparar = al_disparar
        self.lector = rl.LectorIncremental(ruta, captura_ms=captura_ms)
        self.negociaciones = []
        self.disparos = []
        self.lecturas = 0
        self.avisos = []
        self._reinicios = 0
        self._detener = threading.Event()
        self._hilo = None
        self._cerrojo = threading.Lock()

    def revisar(self):
        """Una lectura: lee lo nuevo, evalua y devuelve los disparos ocurridos en esta lectura."""
        with self._cerrojo:
            nuevas = self.lector.leer_nuevas()
            self.lecturas += 1
            if self.lector.reinicios != self._reinicios:
                self._reinicios = self.lector.reinicios
                self.avisos.append("el archivo se achico (otra corrida): se descartan %d negociaciones vistas "
                                   "y se reinicia la regla" % len(self.negociaciones))
                self.negociaciones = []
                self.regla.reiniciar()
            self.negociaciones.extend(nuevas)
            ocurridos = self.regla.actualizar(nuevas)
            ahora = int(time.time() * 1000)
            for d in ocurridos:
                d["negociaciones"] = self.negociaciones[:d["n_vistas"]]
                d["negociaciones_leidas"] = len(self.negociaciones)
                d["filas_leidas"] = self.lector.filas_leidas
                d["hora_deteccion_ms"] = ahora
                self.disparos.append(d)
        for d in ocurridos:
            if self.al_disparar is not None:
                try:
                    self.al_disparar(d)
                except Exception as e:          # un error del aviso no detiene el monitor
                    self.avisos.append("error en al_disparar: %r" % (e,))
        return ocurridos

    def _bucle(self):
        while True:
            try:
                self.revisar()
            except Exception as e:              # p. ej. un encabezado ilegible: se anota y se sigue
                self.avisos.append("error al revisar: %r" % (e,))
            if self._detener.wait(self.intervalo_s):
                break

    def iniciar(self):
        """Corre el monitor en un hilo aparte (demonio)."""
        if self._hilo is not None and self._hilo.is_alive():
            raise RuntimeError("el monitor ya esta corriendo")
        self._detener.clear()
        self._hilo = threading.Thread(target=self._bucle, name="monitor-disparador", daemon=True)
        self._hilo.start()

    def detener(self, timeout=None):
        self._detener.set()
        if self._hilo is not None:
            self._hilo.join(timeout)

    def corriendo(self):
        return self._hilo is not None and self._hilo.is_alive()


def _sin_negociaciones(d):
    return {k: v for k, v in d.items() if k != "negociaciones"}


def main(argv=None):
    p = argparse.ArgumentParser(description="Monitor en vivo del disparador: imprime cada disparo (JSON).")
    p.add_argument("ruta", help="<prefijo>negotiations.csv (en vivo, en la raiz del repo)")
    p.add_argument("--regla", required=True, help="configuracion JSON de la regla, o ruta a un archivo .json")
    p.add_argument("--deadline", type=int, help="DEADLINE_MS vigente (para tasa_llega_deadline)")
    p.add_argument("--intervalo", type=float, default=5.0, help="segundos entre lecturas (defecto 5)")
    p.add_argument("--hasta", type=float, help="terminar despues de tantos segundos (defecto: Ctrl+C)")
    a = p.parse_args(argv)
    texto = a.regla
    if texto.strip().endswith(".json"):
        with open(texto, encoding="utf-8") as f:
            texto = f.read()
    regla = crear_regla(texto, deadline_ms=a.deadline)
    m = MonitorEnVivo(a.ruta, regla, a.intervalo,
                      al_disparar=lambda d: print(json.dumps(_sin_negociaciones(d), ensure_ascii=False), flush=True))
    print("monitor: %s cada %.1f s, regla %s" % (a.ruta, a.intervalo, json.dumps(regla.configuracion())),
          file=sys.stderr)
    m.iniciar()
    try:
        inicio = time.time()
        while m.corriendo() and (a.hasta is None or time.time() - inicio < a.hasta):
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    m.detener(5)
    print("monitor detenido: %d negociaciones vistas, %d disparos" % (len(m.negociaciones), len(m.disparos)),
          file=sys.stderr)
    for aviso in m.avisos:
        print("aviso: " + aviso, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
