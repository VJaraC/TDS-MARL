
public class ParametrosConfiguracion {

	public static int NUMERODESHOVELS;//en main container se inicializa.
	public static int NUMERODETRUCKS; //en main container se inicializa.
	// DEADLINE_MS, NOMBRE_ARCHIVO_FLOTA: el valor escrito es el POR DEFECTO; se pueden
	// entregar al lanzar con -Dtds.deadlineMs y -Dtds.escenario (ver ConfiguracionCorrida y COMO_CORRER.md).
	public static volatile long DEADLINE_MS=ConfiguracionCorrida.deadlineMs(5000L);
	// Parametros de la negociacion. El valor escrito es el POR DEFECTO (el mismo que
	// antes estaba fijo en ShovelAgent / TruckAgent); se pueden entregar al lanzar con
	// -Dtds.<propiedad> (ver ConfiguracionCorrida y COMO_CORRER.md).
	// Camion: solo evalua DISCONFIRM si la pala queda ociosa <= este umbral (ms).   -Dtds.umbralConfirmacionMs
	public static long UMBRAL_CONFIRMACION_MS=ConfiguracionCorrida.umbralConfirmacionMs(60000L);
	// Camion: probabilidad de DISCONFIRM cuando hay un CFP mas conveniente.         -Dtds.probDisconfirm
	public static double PROB_DISCONFIRM=ConfiguracionCorrida.probDisconfirm(0.5);
	// Pala: pesos del costo multicriterio con que elige al ganador (ShovelAgent).   -Dtds.peso*
	public static double W_ESPERA_PALA=ConfiguracionCorrida.peso(ConfiguracionCorrida.P_PESO_ESPERA_PALA, "peso_espera_pala", "W_ESPERA_PALA", 2.0);
	public static double W_VIAJE_VACIO=ConfiguracionCorrida.peso(ConfiguracionCorrida.P_PESO_VIAJE_VACIO, "peso_viaje_vacio", "W_VIAJE_VACIO", 1.0);
	public static double W_VIAJE_CARGADO=ConfiguracionCorrida.peso(ConfiguracionCorrida.P_PESO_VIAJE_CARGADO, "peso_viaje_cargado", "W_VIAJE_CARGADO", 1.0);
	public static double W_ESPERA_DESCARGA=ConfiguracionCorrida.peso(ConfiguracionCorrida.P_PESO_ESPERA_DESCARGA, "peso_espera_descarga", "W_ESPERA_DESCARGA", 1.5);
	public static double W_CAPACIDAD=ConfiguracionCorrida.peso(ConfiguracionCorrida.P_PESO_CAPACIDAD, "peso_capacidad", "W_CAPACIDAD", 1000.0);
	// Pala: cuanto avanza su oferta tras una negociacion sin ganador (ms).          -Dtds.pasoReofertaMs
	public static long PASO_REOFERTA_MS=ConfiguracionCorrida.pasoReofertaMs(60000L);
	public static final long SEGUNDO_FINAL_HORARIO = 6*60*60*1000; // turno de 6 horas en milisegundos;
	public static final String LEARNING_ENABLED = "false";
	//public static final String NOMBRE_ARCHIVO_FLOTA = "datosShovelTrucksPequeno.owl";
	//public static final String NOMBRE_ARCHIVO_FLOTA = "datosShovelTrucksMediano.owl";
	public static final String NOMBRE_ARCHIVO_FLOTA = ConfiguracionCorrida.escenario("datosShovelTrucksGrande_original.owl");
	
	
	public static final String prefijoArchivos() {
		String prefijo;
		int index = NOMBRE_ARCHIVO_FLOTA.indexOf('.');
        
		if (LEARNING_ENABLED.equals("false")) {
			prefijo = NOMBRE_ARCHIVO_FLOTA.substring(0, index)+"SinRL";
		} else {
			prefijo = NOMBRE_ARCHIVO_FLOTA.substring(0, index)+"ConRL";

		}
		 
		return prefijo;
		
	}
}
