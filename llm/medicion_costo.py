"""Medicion del costo computacional de una llamada al LLM (la usa llm/cliente_llm.py).

GPU (si existe nvidia-smi)
  Un solo proceso `nvidia-smi --query-gpu=memory.used,utilization.gpu,power.draw
  --format=csv,noheader,nounits -lms <ms> -i <gpu>` durante la llamada, leido en
  un hilo aparte. Se usa un proceso que muestrea solo (y no uno por muestra)
  porque lanzar nvidia-smi cuesta ~60 ms en Windows.
  Se guardan maximo y promedio de VRAM usada (MiB), uso (%) y potencia (W), y
  una ESTIMACION de la energia: integral de la potencia en el tiempo por la
  regla del trapecio entre la primera y la ultima muestra (J). Es la potencia de
  la GPU COMPLETA (incluye el escritorio y cualquier otro proceso), no solo la
  de Ollama; por eso tambien se mide una linea base en reposo antes de la
  llamada, que se registra aparte y no se resta.

CPU y RAM (si psutil esta instalado; es opcional)
  Cada intervalo se suman los procesos cuyo nombre empieza por "ollama"
  (servidor, runner y la app de bandeja en Windows) y, si se entrega su PID,
  el proceso Java de la corrida (para medir la contencion con el MAS).
  cpu_pct es psutil.Process.cpu_percent: 100 = un nucleo completo, asi que
  puede pasar de 100 en un equipo con varios nucleos.

Si falta nvidia-smi o psutil, la parte correspondiente queda en None y se
agrega un aviso; nada falla.
"""
import shutil
import statistics
import subprocess
import threading
import time

try:
    import psutil
except ImportError:          # opcional
    psutil = None

AUTO = "auto"


def _numero(texto):
    """'11.82' -> 11.82; '[N/A]', '[Not Supported]' o vacio -> None."""
    try:
        return float(texto.strip())
    except (ValueError, AttributeError):
        return None


def _estadisticas(valores, decimales=1):
    v = [x for x in valores if x is not None]
    if not v:
        return None, None
    return round(max(v), decimales), round(statistics.mean(v), decimales)


def integral_trapecio(tiempos_s, valores):
    """Integral de valores(t) por la regla del trapecio (omite pares con None)."""
    total = 0.0
    for i in range(1, len(tiempos_s)):
        a, b = valores[i - 1], valores[i]
        if a is None or b is None:
            continue
        total += (tiempos_s[i] - tiempos_s[i - 1]) * (a + b) / 2.0
    return total


class MuestreadorGPU:
    """Muestrea la GPU con nvidia-smi en un hilo aparte (iniciar() ... detener() -> resultado()).

    comando: AUTO (busca nvidia-smi en el PATH), None (desactivado) o una lista
             con el ejecutable y sus argumentos iniciales (para pruebas).
    """

    def __init__(self, intervalo_s=0.2, comando=AUTO, indice_gpu=0):
        self.intervalo_s = intervalo_s
        self.indice_gpu = indice_gpu
        if comando == AUTO:
            ruta = shutil.which("nvidia-smi")
            comando = [ruta] if ruta else None
        self.comando = list(comando) if comando else None
        self.muestras = []           # (t_perf_s, vram_mib, uso_pct, potencia_w)
        self.aviso = None if self.comando else "nvidia-smi no disponible: metricas de GPU en null"
        self._proc = None
        self._hilo = None
        self._t0 = None
        self._t1 = None

    def disponible(self):
        return self.comando is not None

    def iniciar(self):
        self.muestras = []
        self._t0 = time.perf_counter()
        self._t1 = None
        if not self.comando:
            return
        args = self.comando + ["--query-gpu=memory.used,utilization.gpu,power.draw",
                               "--format=csv,noheader,nounits",
                               "-lms", str(max(1, int(round(self.intervalo_s * 1000)))),
                               "-i", str(self.indice_gpu)]
        try:
            self._proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                          encoding="utf-8", errors="replace",
                                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            self.aviso = "no se pudo ejecutar nvidia-smi (%s): metricas de GPU en null" % e
            self._proc = None
            return
        self._hilo = threading.Thread(target=self._leer, name="muestreo-gpu", daemon=True)
        self._hilo.start()

    def _leer(self):
        for linea in self._proc.stdout:
            partes = linea.strip().split(",")
            if len(partes) < 3:
                continue
            self.muestras.append((time.perf_counter(), _numero(partes[0]), _numero(partes[1]), _numero(partes[2])))

    def detener(self):
        self._t1 = time.perf_counter()
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(5)
            except Exception:
                pass
            if self._hilo is not None:
                self._hilo.join(5)
            try:
                self._proc.stdout.close()
            except Exception:
                pass
            self._proc = None

    def resultado(self):
        """Dict con las metricas, o None si no hay nvidia-smi o no llego ninguna muestra."""
        if not self.comando or not self.muestras:
            if self.comando and not self.muestras and self.aviso is None:
                self.aviso = "nvidia-smi no entrego muestras durante la llamada (llamada demasiado corta?)"
            return None
        t = [m[0] for m in self.muestras]
        vram, uso, pot = ([m[i] for m in self.muestras] for i in (1, 2, 3))
        vmax, vprom = _estadisticas(vram)
        umax, uprom = _estadisticas(uso)
        pmax, pprom = _estadisticas(pot, 2)
        energia = integral_trapecio(t, pot) if any(p is not None for p in pot) else None
        return {"muestras": len(self.muestras), "intervalo_ms": int(round(self.intervalo_s * 1000)),
                "duracion_medida_s": round((self._t1 or time.perf_counter()) - self._t0, 3),
                "duracion_entre_muestras_s": round(t[-1] - t[0], 3),
                "vram_max_mib": vmax, "vram_prom_mib": vprom,
                "uso_max_pct": umax, "uso_prom_pct": uprom,
                "potencia_max_w": pmax, "potencia_prom_w": pprom,
                "energia_j_estimada": None if energia is None else round(energia, 2),
                "metodo_energia": "trapecio entre la primera y la ultima muestra; GPU completa (estimacion)"}


def linea_base_gpu(segundos, intervalo_s=0.2, comando=AUTO, indice_gpu=0):
    """Mide la GPU en reposo durante `segundos` (antes de la llamada, fuera de la latencia).

    Devuelve (dict o None, aviso o None). energia_reposo_j = potencia promedio x duracion medida.
    """
    m = MuestreadorGPU(intervalo_s, comando, indice_gpu)
    if not m.disponible():
        return None, m.aviso
    m.iniciar()
    time.sleep(segundos)
    m.detener()
    r = m.resultado()
    if r is None:
        return None, m.aviso
    energia = None if r["potencia_prom_w"] is None else round(r["potencia_prom_w"] * r["duracion_medida_s"], 2)
    return {"segundos": r["duracion_medida_s"], "muestras": r["muestras"],
            "potencia_prom_w": r["potencia_prom_w"], "vram_prom_mib": r["vram_prom_mib"],
            "uso_prom_pct": r["uso_prom_pct"], "energia_reposo_j": energia}, None


class MuestreadorProcesos:
    """Muestrea CPU y RAM de los procesos de Ollama (y del Java de la corrida) con psutil, en un hilo.

    modulo_psutil: AUTO (el importado, si existe) o None (desactivado; para simular su ausencia).
    """

    def __init__(self, intervalo_s=0.2, pid_java=None, prefijo="ollama", modulo_psutil=AUTO):
        self.ps = psutil if modulo_psutil == AUTO else modulo_psutil
        self.intervalo_s, self.pid_java, self.prefijo = intervalo_s, pid_java, prefijo.lower()
        self.aviso = None if self.ps else "psutil no disponible: metricas de CPU y RAM en null"
        self.muestras_ollama = []     # (cpu_pct, rss_mib, n_procesos)
        self.muestras_java = []       # (cpu_pct, rss_mib)
        self._procs = {}
        self._java = None
        self._detener = threading.Event()
        self._hilo = None

    def disponible(self):
        return self.ps is not None

    def _ollama(self):
        vistos = set()
        for p in self.ps.process_iter(["name"]):
            nombre = (p.info.get("name") or "").lower()
            if nombre.startswith(self.prefijo):
                vistos.add(p.pid)
                if p.pid not in self._procs:
                    self._procs[p.pid] = p
                    try:
                        p.cpu_percent(None)          # primera llamada: fija la referencia
                    except Exception:
                        pass
        for pid in list(self._procs):
            if pid not in vistos:
                del self._procs[pid]
        return list(self._procs.values())

    def _medir(self, procesos):
        cpu = rss = 0.0
        n = 0
        for p in procesos:
            try:
                cpu += p.cpu_percent(None)
                rss += p.memory_info().rss / 1048576.0
                n += 1
            except Exception:                       # el proceso termino
                pass
        return cpu, rss, n

    def iniciar(self):
        self.muestras_ollama, self.muestras_java = [], []
        if not self.ps:
            return
        self._detener.clear()
        self._procs = {}
        self._ollama()
        self._java = None
        if self.pid_java:
            try:
                self._java = self.ps.Process(self.pid_java)
                self._java.cpu_percent(None)
            except Exception:
                self.aviso = "no se encontro el proceso Java (pid %s)" % self.pid_java
                self._java = None
        self._hilo = threading.Thread(target=self._bucle, name="muestreo-procesos", daemon=True)
        self._hilo.start()

    def _bucle(self):
        while not self._detener.wait(self.intervalo_s):
            cpu, rss, n = self._medir(self._ollama())
            self.muestras_ollama.append((cpu, rss, n))
            if self._java is not None:
                c, r, k = self._medir([self._java])
                if k:
                    self.muestras_java.append((c, r))

    def detener(self):
        self._detener.set()
        if self._hilo is not None:
            self._hilo.join(5)

    def resultado(self):
        """{"ollama": {...} o None, "java": {...} o None, "nucleos": n} o None sin psutil."""
        if not self.ps:
            return None

        def resumen(muestras, con_n=False):
            if not muestras:
                return None
            cmax, cprom = _estadisticas([m[0] for m in muestras])
            rmax, rprom = _estadisticas([m[1] for m in muestras])
            d = {"muestras": len(muestras), "cpu_max_pct": cmax, "cpu_prom_pct": cprom,
                 "rss_max_mib": rmax, "rss_prom_mib": rprom}
            if con_n:
                d["procesos_max"] = max(m[2] for m in muestras)
            return d
        ollama = resumen([m for m in self.muestras_ollama if m[2] > 0], con_n=True)
        try:
            nucleos = self.ps.cpu_count()
        except Exception:
            nucleos = None
        return {"ollama": ollama, "java": resumen(self.muestras_java), "nucleos": nucleos,
                "intervalo_ms": int(round(self.intervalo_s * 1000))}


class Medicion:
    """Mide GPU y procesos durante una llamada: with Medicion(...) as m: ...; luego m.resultado()."""

    def __init__(self, activa=True, intervalo_s=0.2, linea_base_s=1.0, pid_java=None,
                 comando_gpu=AUTO, indice_gpu=0, modulo_psutil=AUTO):
        self.activa = activa
        self.linea_base_s = linea_base_s
        self.gpu = MuestreadorGPU(intervalo_s, comando_gpu if activa else None, indice_gpu)
        self.procesos = MuestreadorProcesos(intervalo_s, pid_java, modulo_psutil=modulo_psutil if activa else None)
        self.reposo = None
        self.avisos = []

    def medir_linea_base(self):
        """GPU en reposo antes de la llamada (fuera de la latencia)."""
        if not self.activa or not self.gpu.disponible() or not self.linea_base_s:
            return
        self.reposo, aviso = linea_base_gpu(self.linea_base_s, self.gpu.intervalo_s, self.gpu.comando,
                                            self.gpu.indice_gpu)
        if aviso:
            self.avisos.append("linea base: " + aviso)

    def iniciar(self):
        self.gpu.iniciar()
        self.procesos.iniciar()

    def detener(self):
        self.gpu.detener()
        self.procesos.detener()

    def resultado(self):
        if not self.activa:
            return {"gpu": None, "gpu_reposo": None, "cpu_ram": None, "avisos": ["medicion de costo desactivada"]}
        gpu = self.gpu.resultado()
        cpu = self.procesos.resultado()
        avisos = list(self.avisos)
        for a in (self.gpu.aviso, self.procesos.aviso):
            if a:
                avisos.append(a)
        if cpu is not None and cpu["ollama"] is None:
            avisos.append("no se encontraron procesos cuyo nombre empiece por 'ollama'")
        return {"gpu": gpu, "gpu_reposo": self.reposo, "cpu_ram": cpu, "avisos": avisos}
