#!/usr/bin/env python3
"""Verifica que el codigo ORIGINAL de la simulacion y del scheduling no cambio.

Compara cada archivo src/*.java que existia en el commit original (ORIGINAL,
anterior a la rama cierre-schedule-inicial) con su version actual en disco.
Falla (codigo de salida 1) si:
  - cambio un archivo PROTEGIDO (agentes, Schedule, Slot, registros, plan,
    reprogramacion, ... : todo lo que no esta en AUTORIZADOS), o
  - se borro un archivo original, o
  - cambio un valor por defecto de los parametros.
Los archivos AUTORIZADOS solo tienen cambios alrededor de la negociacion
(arranque, cierre, registros); se listan con su cantidad de lineas cambiadas.

Uso (desde la raiz del repo):  python3 pruebas/verificar_codigo_original.py
"""
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ORIGINAL = "f5a5309"   # "Agrega preprocesador de registros...", antes de cierre-schedule-inicial (en el historial de GitHub; antes figuraba como cc87b39, que no existe en main)

# Archivos originales que SI se modificaron, y por que (todos aprobados).
AUTORIZADOS = {
    "VentanaSimulacion.java": "cierre al capturar el plan inicial y cierre sin slots",
    "InicializadorSimulador.java": "opcion -Dtds.sinVentana (no mostrar la mina)",
    "MainContainer.java": "valida parametros, verifica etiqueta, guarda el contenedor para apagarlo",
    "ParametrosConfiguracion.java": "DEADLINE_MS, escenario y parametros de negociacion entregables al lanzar (mismos valores por defecto)",
    "ShovelAgent.java": "parametros de negociacion entregables al lanzar (mismos valores por defecto)",
    "TruckAgent.java": "parametros de negociacion entregables al lanzar (mismos valores por defecto)",
    "ParametrosSimulador.java": "etiqueta y tope entregables; USAR_PLAN_INICIAL_FIJO=false, NINGUNO; interruptor de cierre",
    "GuardarPlanInicial.java": "no guarda un plan vacio como plan unico",
    "CsvNegotiationsLogger.java": "solo el encabezado proposes/refuses corregido",
}

# Valores por defecto que deben seguir iguales (archivo, patron).
DEFECTOS = [
    ("ParametrosConfiguracion.java", r"DEADLINE_MS=ConfiguracionCorrida\.deadlineMs\(5000L\)"),
    ("ParametrosConfiguracion.java", r'NOMBRE_ARCHIVO_FLOTA = ConfiguracionCorrida\.escenario\("datosShovelTrucksGrande_original\.owl"\)'),
    ("ParametrosConfiguracion.java", r"SEGUNDO_FINAL_HORARIO = 6\*60\*60\*1000"),
    # Parametros de negociacion: defecto = el valor que estaba fijo en ShovelAgent / TruckAgent.
    ("ParametrosConfiguracion.java", r"UMBRAL_CONFIRMACION_MS=ConfiguracionCorrida\.umbralConfirmacionMs\(60000L\)"),
    ("ParametrosConfiguracion.java", r"PROB_DISCONFIRM=ConfiguracionCorrida\.probDisconfirm\(0\.5\)"),
    ("ParametrosConfiguracion.java", r'W_ESPERA_PALA=ConfiguracionCorrida\.peso\(ConfiguracionCorrida\.P_PESO_ESPERA_PALA, "peso_espera_pala", "W_ESPERA_PALA", 2\.0\)'),
    ("ParametrosConfiguracion.java", r'W_VIAJE_VACIO=ConfiguracionCorrida\.peso\(ConfiguracionCorrida\.P_PESO_VIAJE_VACIO, "peso_viaje_vacio", "W_VIAJE_VACIO", 1\.0\)'),
    ("ParametrosConfiguracion.java", r'W_VIAJE_CARGADO=ConfiguracionCorrida\.peso\(ConfiguracionCorrida\.P_PESO_VIAJE_CARGADO, "peso_viaje_cargado", "W_VIAJE_CARGADO", 1\.0\)'),
    ("ParametrosConfiguracion.java", r'W_ESPERA_DESCARGA=ConfiguracionCorrida\.peso\(ConfiguracionCorrida\.P_PESO_ESPERA_DESCARGA, "peso_espera_descarga", "W_ESPERA_DESCARGA", 1\.5\)'),
    ("ParametrosConfiguracion.java", r'W_CAPACIDAD=ConfiguracionCorrida\.peso\(ConfiguracionCorrida\.P_PESO_CAPACIDAD, "peso_capacidad", "W_CAPACIDAD", 1000\.0\)'),
    ("ParametrosConfiguracion.java", r"PASO_REOFERTA_MS=ConfiguracionCorrida\.pasoReofertaMs\(60000L\)"),
    # La secuencia aleatoria por defecto se conserva (nextBoolean con 0.5).
    ("TruckAgent.java", r"PROB_DISCONFIRM == 0\.5\) \{\s*return this\.random\.nextBoolean\(\);"),
    ("ParametrosSimulador.java", r'ETIQUETA_ESCENARIO = ConfiguracionCorrida\.etiqueta\("grande_F1_COMPLETE"\)'),
    ("ParametrosSimulador.java", r"TOPE_NEGOCIACION_INICIAL_MS = ConfiguracionCorrida\.topeNegociacionMs\(5_400_000L\)"),
    ("ParametrosSimulador.java", r"ARRANQUE_AUTOMATICO = true"),
    ("ParametrosSimulador.java", r"VARIACION_VELOCIDAD_CAMION = 0\.0"),
    ("ParametrosSimulador.java", r"SEMILLA_ALEATORIA = 42L"),
]

# Agentes de la negociacion: el UNICO cambio permitido es leer los parametros de
# ParametrosConfiguracion. Se deshacen exactamente estas sustituciones (actual ->
# original, una vez cada una) y el resultado debe ser IDENTICO al original: asi
# cualquier otro cambio en la logica de estos archivos hace fallar la verificacion.
_TS, _TT = "\t\t            \t\t", "\t\t\t"
SUSTITUCIONES = {
    "ShovelAgent.java": [
        ("     *\n     * Los pesos se leen de ParametrosConfiguracion (por defecto 2.0, 1.0, 1.0,\n"
         "     * 1.5 y 1000.0, los valores que antes estaban fijos aca); se pueden entregar\n"
         "     * al lanzar con -Dtds.pesoEsperaPala, -Dtds.pesoViajeVacio,\n"
         "     * -Dtds.pesoViajeCargado, -Dtds.pesoEsperaDescarga y -Dtds.pesoCapacidad.\n", ""),
        ("W_ESPERA_PALA     = ParametrosConfiguracion.W_ESPERA_PALA;     // ms — penaliza tiempo ocioso de la pala (def. 2.0)\n",
         "W_ESPERA_PALA     = 2.0;     // ms — penaliza tiempo ocioso de la pala\n"),
        ("W_VIAJE_VACIO     = ParametrosConfiguracion.W_VIAJE_VACIO;     // ms (def. 1.0)\n",
         "W_VIAJE_VACIO     = 1.0;     // ms\n"),
        ("W_VIAJE_CARGADO   = ParametrosConfiguracion.W_VIAJE_CARGADO;   // ms (def. 1.0)\n",
         "W_VIAJE_CARGADO   = 1.0;     // ms\n"),
        ("W_ESPERA_DESCARGA = ParametrosConfiguracion.W_ESPERA_DESCARGA; // ms — penaliza cola en punto de descarga (def. 1.5)\n",
         "W_ESPERA_DESCARGA = 1.5;     // ms — penaliza cola en punto de descarga\n"),
        ("W_CAPACIDAD       = ParametrosConfiguracion.W_CAPACIDAD;       // ms/ton — premia mayor capacidad (def. 1000.0)\n",
         "W_CAPACIDAD       = 1000.0;  // ms/ton — premia mayor capacidad\n"),
        ("base = ultima_HoraInicioCargaOfertadaPorPalaNegociada + ParametrosConfiguracion.PASO_REOFERTA_MS;\n",
         "base = ultima_HoraInicioCargaOfertadaPorPalaNegociada + 60000;\n"),
        ("long oferta = ultima_HoraInicioCargaOfertadaPorPalaNegociada+ParametrosConfiguracion.PASO_REOFERTA_MS;"
         "//60 segundos mas (PASO_REOFERTA_MS, por defecto 60000)\n",
         "long oferta = ultima_HoraInicioCargaOfertadaPorPalaNegociada+60000;//60 segundos mas  mas\n"),
        (_TT + "// (60 s = ParametrosConfiguracion.PASO_REOFERTA_MS, por defecto 60000.)\n", ""),
        ("dop.getHoraInicioCargaOfertadaPorPala() + ParametrosConfiguracion.PASO_REOFERTA_MS);\n",
         "dop.getHoraInicioCargaOfertadaPorPala() + 60_000L);\n"),
    ],
    "TruckAgent.java": [
        (_TS + "// DISCONFIRM con probabilidad PROB_DISCONFIRM (-Dtds.probDisconfirm).\n"
         + _TS + "// Con el valor por defecto 0.5 se sigue llamando nextBoolean(), como\n"
         + _TS + "// antes: asi se conserva EXACTAMENTE la secuencia aleatoria original\n"
         + _TS + "// (nextDouble() consume el generador distinto que nextBoolean()).\n"
         + _TS + "// Con otro valor, nextDouble() < p: 0.0 nunca, 1.0 siempre.\n"
         + _TS + "if (ParametrosConfiguracion.PROB_DISCONFIRM == 0.5) {\n", ""),
        (_TS + "}\n" + _TS + "return this.random.nextDouble() < ParametrosConfiguracion.PROB_DISCONFIRM;\n", ""),
        ("            // UMBRAL_CONFIRMACION_MS: por defecto 60000 (el valor que estaba fijo aca); -Dtds.umbralConfirmacionMs\n", ""),
        ("getTiempoInactivoDesdeActividadAnterior() <= ParametrosConfiguracion.UMBRAL_CONFIRMACION_MS && ",
         "getTiempoInactivoDesdeActividadAnterior() <= 60000 && "),
    ],
}


def deshacer_sustituciones(nombre, texto):
    """Texto actual -> original deshaciendo SUSTITUCIONES; None si alguna no aparece exactamente una vez."""
    texto = texto.replace("\r\n", "\n")
    for actual, original in SUSTITUCIONES.get(nombre, []):
        if texto.count(actual) != 1:
            return None
        texto = texto.replace(actual, original)
    return texto


def git(*args):
    # encoding explicito: en Windows text=True usaria cp1252 y fallaria con los .java en UTF-8.
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def main():
    r = git("ls-tree", "--name-only", ORIGINAL, "src/")
    if r.returncode != 0:
        print("ERROR: no se encontro el commit original %s (%s)" % (ORIGINAL, r.stderr.strip()))
        return 2
    originales = sorted(Path(p).name for p in r.stdout.split() if p.endswith(".java"))
    errores, intactos, autorizados = [], [], []
    for nombre in originales:
        actual = REPO / "src" / nombre
        if not actual.exists():
            errores.append("se borro el archivo original src/%s" % nombre)
            continue
        antes = git("show", "%s:src/%s" % (ORIGINAL, nombre)).stdout.encode("utf-8")
        ahora = actual.read_text(encoding="utf-8", errors="replace").encode("utf-8")
        if antes == ahora:
            intactos.append(nombre)
        elif nombre in SUSTITUCIONES and (deshacer_sustituciones(nombre, ahora.decode("utf-8"))
                                          != antes.decode("utf-8").replace("\r\n", "\n")):
            errores.append("CAMBIO src/%s mas alla de leer los parametros de negociacion de "
                           "ParametrosConfiguracion (ver SUSTITUCIONES)" % nombre)
        elif nombre in AUTORIZADOS:
            n = git("diff", "--numstat", ORIGINAL, "--", "src/" + nombre).stdout.split()
            autorizados.append("%-30s +%s -%s  (%s)" % (nombre, n[0] if n else "?", n[1] if n else "?", AUTORIZADOS[nombre]))
        else:
            errores.append("CAMBIO un archivo protegido: src/%s" % nombre)
    for archivo, patron in DEFECTOS:
        if not re.search(patron, (REPO / "src" / archivo).read_text(encoding="utf-8")):
            errores.append("cambio un valor por defecto en %s (se esperaba /%s/)" % (archivo, patron))

    print("Comparado con el commit original %s: %d archivos .java" % (ORIGINAL, len(originales)))
    print("  intactos (protegidos): %d" % len(intactos))
    for x in intactos:
        print("     ok  " + x)
    print("  modificados autorizados: %d" % len(autorizados))
    for x in autorizados:
        print("     ~   " + x)
    nuevos = sorted(p.name for p in (REPO / "src").glob("*.java") if p.name not in originales)
    print("  nuevos (solo registros/configuracion): %s" % ", ".join(nuevos))
    if errores:
        print("\nFALLA:")
        for e in errores:
            print("  - " + e)
        return 1
    print("\nOK: el codigo original de la simulacion y del scheduling no cambio.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
