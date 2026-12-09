import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;

/**
 * Arnes de prueba de DeadlineEnVivo (lo usa pruebas/test_estadisticas.py), sin JADE.
 * Arranca la vigilancia (activa solo si se lanzo con -Dtds.archivoDeadline) y escribe
 * cada valor en <archivo> como lo hace P2 (temporal + renombrar); tras cada uno espera
 * y muestra DEADLINE_MS. Al final muestra inicial() y cambios().
 *
 * Uso: java [-Dtds.archivoDeadline=<archivo>] ArnesDeadlineEnVivo <archivo> <valor>...
 */
public class ArnesDeadlineEnVivo {
    public static void main(String[] a) throws Exception {
        DeadlineEnVivo.iniciar();
        File archivo = new File(a[0]);
        File tmp = new File(a[0] + ".tmp");
        for (int i = 1; i < a.length; i++) {
            Files.write(tmp.toPath(), a[i].getBytes(StandardCharsets.UTF_8));
            Files.move(tmp.toPath(), archivo.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            Thread.sleep(4 * DeadlineEnVivo.INTERVALO_MS);
            System.out.println("DEADLINE_MS=" + ParametrosConfiguracion.DEADLINE_MS);
        }
        System.out.println("inicial=" + DeadlineEnVivo.inicial() + " cambios=" + DeadlineEnVivo.cambios().size());
        System.out.println(EstadisticasPlanInicial.json(DeadlineEnVivo.cambios(), 0));
    }
}
