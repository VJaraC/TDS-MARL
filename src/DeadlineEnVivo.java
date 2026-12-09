import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Cambio de DEADLINE_MS en vivo, sin reiniciar la corrida (pipeline P2, llm/pipeline_p2.py).
 *
 * INACTIVO salvo que se lance con -Dtds.archivoDeadline=<ruta>. Activo, un hilo de fondo
 * lee ese archivo cada 200 ms; si trae un entero > 0 distinto del vigente lo asigna a
 * ParametrosConfiguracion.DEADLINE_MS y lo escribe en el log. No toca la negociacion:
 * la pala lee DEADLINE_MS al iniciar cada negociacion (ShovelAgent.startNegotiation),
 * asi que el valor nuevo vale para las negociaciones que empiezan despues y las abiertas
 * terminan con el viejo (su replyBy y su WakerBehaviour ya quedaron fijos).
 *
 * Quien escribe el archivo debe reemplazarlo de una vez (temporal + renombrar), para que
 * nunca se lea a medias. Un valor invalido se ignora (con aviso); uno igual al vigente
 * se registra como "sin cambio".
 */
public class DeadlineEnVivo {
    static final String P_ARCHIVO = "tds.archivoDeadline";
    static final long INTERVALO_MS = 200;

    /** DEADLINE_MS al cargar esta clase: MainContainer la carga antes de crear los agentes,
     *  y DEADLINE_MS solo cambia desde aca, asi que es el valor con que arranco la corrida. */
    private static final long INICIAL = ParametrosConfiguracion.DEADLINE_MS;
    private static final List<Map<String, Object>> cambios = new ArrayList<>();

    /** Arranca la vigilancia si se entrego -Dtds.archivoDeadline; si no, no hace nada. */
    public static void iniciar() {
        String ruta = System.getProperty(P_ARCHIVO);
        if (ruta == null || ruta.trim().isEmpty()) return;
        final File archivo = new File(ruta.trim());
        System.out.println("[DeadlineEnVivo] vigilando " + archivo.getPath() + " cada " + INTERVALO_MS
                + " ms (deadline_ms inicial " + INICIAL + ")");
        Thread t = new Thread(new Runnable() {
            public void run() {
                String visto = null;
                while (true) {
                    try {
                        if (archivo.isFile()) {
                            String texto = new String(Files.readAllBytes(archivo.toPath()), StandardCharsets.UTF_8).trim();
                            if (!texto.equals(visto)) {
                                visto = texto;
                                aplicar(texto);
                            }
                        }
                    } catch (Exception e) {
                        // archivo justo reemplazado o bloqueado: se reintenta en la siguiente vuelta
                    }
                    try {
                        Thread.sleep(INTERVALO_MS);
                    } catch (InterruptedException e) {
                        return;
                    }
                }
            }
        }, "DeadlineEnVivo");
        t.setDaemon(true);
        t.start();
    }

    /** Aplica el texto leido del archivo; devuelve true si cambio DEADLINE_MS. */
    static synchronized boolean aplicar(String texto) {
        long ahora = System.currentTimeMillis();
        long viejo = ParametrosConfiguracion.DEADLINE_MS;
        long nuevo;
        try {
            nuevo = Long.parseLong(texto.trim());
        } catch (NumberFormatException e) {
            nuevo = -1;
        }
        if (nuevo <= 0) {
            System.out.println("[DeadlineEnVivo] valor invalido \"" + texto + "\": se ignora (deadline_ms sigue en "
                    + viejo + ") epoch_ms=" + ahora);
            return false;
        }
        if (nuevo == viejo) {
            System.out.println("[DeadlineEnVivo] sin cambio: deadline_ms " + viejo + " epoch_ms=" + ahora);
            return false;
        }
        ParametrosConfiguracion.DEADLINE_MS = nuevo;
        Map<String, Object> c = new LinkedHashMap<>();
        c.put("de", viejo);
        c.put("a", nuevo);
        c.put("epoch_ms", ahora);
        cambios.add(c);
        System.out.println("[DeadlineEnVivo] cambio aplicado: deadline_ms " + viejo + " -> " + nuevo + " epoch_ms=" + ahora);
        return true;
    }

    /** Valor de DEADLINE_MS con que arranco la corrida (el de -Dtds.deadlineMs o el por defecto). */
    public static long inicial() {
        return INICIAL;
    }

    /** Cambios aplicados, en orden: {de, a, epoch_ms}. Lista vacia si no hubo. */
    public static synchronized List<Map<String, Object>> cambios() {
        return new ArrayList<>(cambios);
    }
}
