import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Parametros de UNA corrida entregados desde fuera, sin recompilar
 * (ver COMO_CORRER.md). Se leen UNA vez, de propiedades del sistema, cuando se
 * inicializan ParametrosConfiguracion / ParametrosSimulador, es decir al
 * comienzo de MainContainer.main y antes de crear los agentes:
 *
 *   -Dtds.etiqueta=<texto>             ETIQUETA_ESCENARIO
 *   -Dtds.escenario=<pequeno|mediano|grande|archivo.owl>   NOMBRE_ARCHIVO_FLOTA
 *   -Dtds.deadlineMs=<entero > 0>      DEADLINE_MS
 *   -Dtds.topeNegociacionMin=<numero > 0 | null>   TOPE_NEGOCIACION_INICIAL_MS (null = sin tope)
 *
 * Parametros de la negociacion (en ParametrosConfiguracion; defecto entre []):
 *   -Dtds.umbralConfirmacionMs=<entero >= 0>   UMBRAL_CONFIRMACION_MS [60000]
 *        el camion solo evalua DISCONFIRM si la pala queda ociosa <= este umbral
 *   -Dtds.probDisconfirm=<real en [0,1]>       PROB_DISCONFIRM [0.5]
 *        probabilidad de DISCONFIRM cuando hay un CFP mas conveniente
 *   -Dtds.pesoEsperaPala=<real >= 0>           W_ESPERA_PALA [2.0]
 *   -Dtds.pesoViajeVacio=<real >= 0>           W_VIAJE_VACIO [1.0]
 *   -Dtds.pesoViajeCargado=<real >= 0>         W_VIAJE_CARGADO [1.0]
 *   -Dtds.pesoEsperaDescarga=<real >= 0>       W_ESPERA_DESCARGA [1.5]
 *   -Dtds.pesoCapacidad=<real >= 0>            W_CAPACIDAD [1000.0]
 *        pesos del costo multicriterio con que la pala elige al ganador
 *   -Dtds.pasoReofertaMs=<entero > 0>          PASO_REOFERTA_MS [60000]
 *        cuanto avanza la pala su oferta cuando una negociacion queda sin ganador
 *   Los reales se leen con Double.parseDouble, sin depender del idioma del
 *   sistema: punto decimal y notacion cientifica (2, 2.0, 1e-05). NaN e
 *   Infinity son invalidos. Los enteros (Long.parseLong) no aceptan decimales.
 *   -Dtds.sinDialogo=true              cierre sin dialogos (lo usa correr_lote.py)
 *   -Dtds.sinVentana=true              no muestra la ventana de la simulacion (la mina)
 *
 * Si una propiedad no se entrega se usa el valor escrito en el codigo, asi que
 * sin propiedades el sistema se comporta exactamente como antes. Los valores
 * invalidos no se corrigen: se anotan y validar() impide que la corrida arranque.
 */
public final class ConfiguracionCorrida {

    public static final String P_ETIQUETA = "tds.etiqueta";
    public static final String P_ESCENARIO = "tds.escenario";
    public static final String P_DEADLINE = "tds.deadlineMs";
    public static final String P_TOPE = "tds.topeNegociacionMin";
    public static final String P_SIN_DIALOGO = "tds.sinDialogo";
    public static final String P_SIN_VENTANA = "tds.sinVentana";
    public static final String P_UMBRAL_CONFIRMACION = "tds.umbralConfirmacionMs";
    public static final String P_PROB_DISCONFIRM = "tds.probDisconfirm";
    public static final String P_PESO_ESPERA_PALA = "tds.pesoEsperaPala";
    public static final String P_PESO_VIAJE_VACIO = "tds.pesoViajeVacio";
    public static final String P_PESO_VIAJE_CARGADO = "tds.pesoViajeCargado";
    public static final String P_PESO_ESPERA_DESCARGA = "tds.pesoEsperaDescarga";
    public static final String P_PESO_CAPACIDAD = "tds.pesoCapacidad";
    public static final String P_PASO_REOFERTA = "tds.pasoReofertaMs";

    /** Real con punto decimal o notacion cientifica. Deja fuera NaN, Infinity, hex y sufijos d/f
     *  que Double.parseDouble aceptaria. */
    private static final java.util.regex.Pattern REAL =
            java.util.regex.Pattern.compile("[+-]?(\\d+\\.?\\d*|\\.\\d+)([eE][+-]?\\d+)?");

    /** Nombres cortos de escenario. "grande" es el original (el que usan planes_iniciales/). */
    private static final Map<String, String> ESCENARIOS = new LinkedHashMap<>();
    static {
        ESCENARIOS.put("pequeno", "datosShovelTrucksPequeno.owl");
        ESCENARIOS.put("mediano", "datosShovelTrucksMediano.owl");
        ESCENARIOS.put("grande", "datosShovelTrucksGrande_original.owl");
    }

    /** Valor de TOPE_NEGOCIACION_INICIAL_MS que significa "sin tope". */
    public static final long SIN_TOPE = Long.MAX_VALUE;

    private static final List<String> errores = new ArrayList<>();
    /** Para configuracion.json: de donde salio cada parametro ("propiedad" o "codigo"). */
    private static final Map<String, Object> origen = new LinkedHashMap<>();

    private ConfiguracionCorrida() {}

    private static String prop(String nombre) {
        String v = System.getProperty(nombre);
        return v == null ? null : v.trim();
    }

    static synchronized String etiqueta(String porDefecto) {
        String v = prop(P_ETIQUETA);
        if (v == null) { origen.put("etiqueta", "codigo"); return porDefecto; }
        origen.put("etiqueta", "propiedad");
        if (v.isEmpty() || v.contains("/") || v.contains("\\") || v.contains(",")) {
            errores.add("-D" + P_ETIQUETA + "=\"" + v + "\": la etiqueta no puede estar vacia ni tener / \\ o comas.");
            return porDefecto;
        }
        return v;
    }

    static synchronized String escenario(String porDefecto) {
        String v = prop(P_ESCENARIO);
        if (v == null) { origen.put("escenario", "codigo"); return porDefecto; }
        origen.put("escenario", "propiedad");
        String archivo = ESCENARIOS.getOrDefault(v.toLowerCase(Locale.ROOT), v);
        if (!archivo.contains(".")) {
            errores.add("-D" + P_ESCENARIO + "=" + v + ": no es un nombre corto conocido " + ESCENARIOS.keySet()
                    + " ni un archivo .owl.");
            return porDefecto;
        }
        return archivo;
    }

    static synchronized long deadlineMs(long porDefecto) {
        String v = prop(P_DEADLINE);
        if (v == null) { origen.put("deadline_ms", "codigo"); return porDefecto; }
        origen.put("deadline_ms", "propiedad");
        try {
            long x = Long.parseLong(v);
            if (x > 0) return x;
        } catch (NumberFormatException e) {
            // se informa abajo
        }
        errores.add("-D" + P_DEADLINE + "=" + v + ": DEADLINE_MS debe ser un numero entero positivo (en ms).");
        return porDefecto;
    }

    /** Minutos -> ms. "null" (o "sin_tope") = sin tope. */
    static synchronized long topeNegociacionMs(long porDefecto) {
        String v = prop(P_TOPE);
        if (v == null) { origen.put("tope_negociacion_min", "codigo"); return porDefecto; }
        origen.put("tope_negociacion_min", "propiedad");
        String x = v.toLowerCase(Locale.ROOT);
        if (x.equals("null") || x.equals("sin_tope") || x.equals("ninguno")) return SIN_TOPE;
        try {
            double min = Double.parseDouble(x);
            if (min > 0 && !Double.isInfinite(min) && !Double.isNaN(min)) return Math.round(min * 60_000.0);
        } catch (NumberFormatException e) {
            // se informa abajo
        }
        errores.add("-D" + P_TOPE + "=" + v + ": el tope debe ser un numero de minutos mayor que 0, o null (sin tope).");
        return porDefecto;
    }

    /**
     * Entero >= minimo. Si la propiedad falta se usa porDefecto; si es invalida
     * se anota el error (validar() no deja arrancar) y se devuelve porDefecto.
     */
    static synchronized long entero(String propiedad, String clave, String nombre, long porDefecto,
                                    long minimo, String requisito) {
        String v = prop(propiedad);
        if (v == null) { origen.put(clave, "codigo"); return porDefecto; }
        origen.put(clave, "propiedad");
        try {
            long x = Long.parseLong(v);
            if (x >= minimo) return x;
        } catch (NumberFormatException e) {
            // se informa abajo
        }
        errores.add("-D" + propiedad + "=" + v + ": " + nombre + " debe ser " + requisito + ".");
        return porDefecto;
    }

    /** Real finito en [minimo, maximo]. Ausentes e invalidos se tratan igual que en entero(). */
    static synchronized double real(String propiedad, String clave, String nombre, double porDefecto,
                                    double minimo, double maximo, String requisito) {
        String v = prop(propiedad);
        if (v == null) { origen.put(clave, "codigo"); return porDefecto; }
        origen.put(clave, "propiedad");
        if (REAL.matcher(v).matches()) {
            try {
                double x = Double.parseDouble(v);
                // -0.0 (p. ej. "-0") vale como 0.0: asi configuracion.json, el CSV y el log muestran 0.0.
                if (!Double.isNaN(x) && !Double.isInfinite(x) && x >= minimo && x <= maximo) return x == 0.0 ? 0.0 : x;
            } catch (NumberFormatException e) {
                // se informa abajo
            }
        }
        errores.add("-D" + propiedad + "=" + v + ": " + nombre + " debe ser " + requisito + ".");
        return porDefecto;
    }

    static long umbralConfirmacionMs(long porDefecto) {
        return entero(P_UMBRAL_CONFIRMACION, "umbral_confirmacion_ms", "UMBRAL_CONFIRMACION_MS", porDefecto, 0,
                "un numero entero mayor o igual que 0 (en ms)");
    }

    static double probDisconfirm(double porDefecto) {
        return real(P_PROB_DISCONFIRM, "prob_disconfirm", "PROB_DISCONFIRM", porDefecto, 0.0, 1.0,
                "un numero real entre 0 y 1");
    }

    /** Peso del costo multicriterio de la pala: real finito >= 0. */
    static double peso(String propiedad, String clave, String nombre, double porDefecto) {
        return real(propiedad, clave, nombre, porDefecto, 0.0, Double.MAX_VALUE,
                "un numero real finito mayor o igual que 0");
    }

    static long pasoReofertaMs(long porDefecto) {
        return entero(P_PASO_REOFERTA, "paso_reoferta_ms", "PASO_REOFERTA_MS", porDefecto, 1,
                "un numero entero mayor que 0 (en ms)");
    }

    public static boolean sinDialogo() {
        return "true".equalsIgnoreCase(prop(P_SIN_DIALOGO));
    }

    /**
     * true: la ventana de la simulacion se crea pero NO se muestra. Su reloj
     * (Swing Timer) sigue corriendo y es el que detecta el fin de la
     * negociacion, asi que el comportamiento es el mismo; solo no se dibuja.
     */
    public static boolean sinVentana() {
        return "true".equalsIgnoreCase(prop(P_SIN_VENTANA));
    }

    public static synchronized Map<String, Object> origen() {
        return new LinkedHashMap<>(origen);
    }

    /**
     * Lo primero que hace MainContainer.main: fuerza la lectura de los
     * parametros y comprueba lo indispensable (escenario existente, DEADLINE_MS
     * entero positivo y parametros de negociacion dentro de su rango). Si algo esta mal, la corrida no arranca:
     * no se borra nada ni se crean agentes. Codigo de salida 2.
     */
    public static void validar() {
        // Inicializa las clases de parametros (lee las propiedades).
        String escenario = ParametrosConfiguracion.NOMBRE_ARCHIVO_FLOTA;
        long deadline = ParametrosConfiguracion.DEADLINE_MS;
        String etiqueta = ParametrosSimulador.ETIQUETA_ESCENARIO;
        long tope = ParametrosSimulador.TOPE_NEGOCIACION_INICIAL_MS;
        String negociacion = "umbral_confirmacion_ms=" + ParametrosConfiguracion.UMBRAL_CONFIRMACION_MS
                + " prob_disconfirm=" + ParametrosConfiguracion.PROB_DISCONFIRM
                + " peso_espera_pala=" + ParametrosConfiguracion.W_ESPERA_PALA
                + " peso_viaje_vacio=" + ParametrosConfiguracion.W_VIAJE_VACIO
                + " peso_viaje_cargado=" + ParametrosConfiguracion.W_VIAJE_CARGADO
                + " peso_espera_descarga=" + ParametrosConfiguracion.W_ESPERA_DESCARGA
                + " peso_capacidad=" + ParametrosConfiguracion.W_CAPACIDAD
                + " paso_reoferta_ms=" + ParametrosConfiguracion.PASO_REOFERTA_MS;

        List<String> e;
        synchronized (ConfiguracionCorrida.class) { e = new ArrayList<>(errores); }
        if (!new File(escenario).isFile()) {
            e.add("el escenario " + escenario + " no existe en " + new File(".").getAbsoluteFile().getParent() + ".");
        }
        if (e.isEmpty()) {
            System.out.println("[ConfiguracionCorrida] etiqueta=" + etiqueta + " escenario=" + escenario
                    + " deadline_ms=" + deadline + " tope_negociacion="
                    + (tope == SIN_TOPE ? "sin tope" : (tope / 60_000.0) + " min") + " " + negociacion
                    + (sinDialogo() ? " (sin dialogo)" : "") + (sinVentana() ? " (sin ventana)" : "")
                    + " origen=" + origen());
            return;
        }
        StringBuilder s = new StringBuilder("La corrida NO arranca: configuracion invalida.");
        for (String x : e) s.append("\n - ").append(x);
        System.err.println("[ConfiguracionCorrida] ERROR: " + s);
        if (!sinDialogo()) {
            try {
                javax.swing.JOptionPane.showMessageDialog(null, s.toString(), "Configuracion invalida",
                        javax.swing.JOptionPane.ERROR_MESSAGE);
            } catch (Exception ex) {
                // sin entorno grafico: basta la consola
            }
        }
        System.exit(2);
    }
}
