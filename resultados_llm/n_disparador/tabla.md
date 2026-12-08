# N del disparador (opción A): cuándo el resumen cortado en N se parece al final

Generado por `llm/analisis_n_disparador.py` sobre las 15 corridas base (5 por escenario, deadline 5000, sin tope). Orden del archivo (orden de cierre), sin reordenar. Cada N usa `resumen_logs.resumir(negs[:N])`, la función que usaría P3. *[ejecutado]* salvo lo marcado *[deducido]*.

- **Cerca** con tolerancia T: desde ese N, la tasa del resumen queda a T puntos porcentuales o menos de su valor final **en todos los N siguientes** (tocar la banda una vez no basta).
- **Las cuatro a la vez**: el mayor de los N de las cuatro tasas.
- **% de la corrida**: N / negociaciones de la fase inicial. Es lo que se descartaría si P3 reinicia en N. Los minutos son los del registro (fin de la última negociación vista − inicio de la primera).

## Conclusión en lenguaje simple

La pregunta es en qué momento (después de cuántas negociaciones, N) conviene que P3 le pida la recomendación al LLM. Hay dos formas de elegir N:

**(a) Esperar a que el resumen se parezca al final** (las cuatro tasas a ±2 puntos de su valor final y sin volver a salirse):

  - Pequeño: N ≈ 1.159, el 78 % de la corrida (17,5 de 24,0 min). Con ±5 pp, igual el 58 %.
  - Mediano: N ≈ 2.575, el 86 % de la corrida (20,3 de 25,0 min). Con ±5 pp, igual el 71 %.
  - Grande: N ≈ 3.936, el 90 % de la corrida (23,1 de 26,8 min). Con ±5 pp, igual el 79 %.

  - **Qué se pierde si P3 reinicia ahí:** casi toda la corrida (entre el 77 y el 91 %).
  - **Qué ve el LLM:** un resumen casi igual al de la corrida completa (lo mismo que vería en P1).
  - En corto: el resumen es fiel, pero llega tan tarde que reiniciar casi no ahorra tiempo frente a P1.

**(b) Disparar cuando termina la fase inicial** (ya ocurrió el 90 % de los DISCONFIRM y de las negociaciones que llegan al deadline):

  - Pequeño: N ≈ 31, el 2,1 % de la corrida (0,5 min). El LLM vería llega al deadline 42 % (al final 0,9 %), sin propuesta válida 0 % (al final 93 %), DISCONFIRM 29 % (al final 0,6 %) y con ganador 43 % (al final 6 %).
  - Mediano: N ≈ 142, el 4,9 % de la corrida (1,3 min). El LLM vería llega al deadline 60 % (al final 3,3 %), sin propuesta válida 0 % (al final 87 %), DISCONFIRM 41 % (al final 2,1 %) y con ganador 35 % (al final 10 %).
  - Grande: N ≈ 336, el 7,5 % de la corrida (2,0 min). El LLM vería llega al deadline 62 % (al final 5,2 %), sin propuesta válida 0 % (al final 80 %), DISCONFIRM 37 % (al final 3,1 %) y con ganador 32 % (al final 13 %).

  - **Qué se pierde si P3 reinicia ahí:** poco (entre el 1,8 y el 9,6 % de la corrida; entre 0,5 y 2,3 min).
  - **Qué ve el LLM:** solo el arranque, que es casi lo contrario del resto de la corrida: muchas negociaciones que llegan al deadline y muchos DISCONFIRM, y ninguna "sin propuesta válida", cuando en la corrida completa pasa lo inverso.
  - En corto: se pierde poco, pero el LLM decide con una foto del arranque que no representa la corrida.

**Por qué pasa.** *[ejecutado]* Las tasas del resumen son acumuladas (eventos vistos / N). Los DISCONFIRM y las negociaciones que llegan al deadline se concentran en las primeras negociaciones, y "sin propuesta válida" casi no aparece al comienzo pero domina después. *[deducido]* Por eso una tasa acumulada solo se acerca a su valor final cuando ya pasó la mayor parte de la corrida: no existe un N que sea a la vez temprano y representativo.

**Recomendación** *[deducido; la decisión es del usuario]*. Si se usa la opción A, elegir N con la forma (b), con un margen: el mayor "90 % de llega al deadline" de las 5 corridas, redondeado hacia arriba.

  - Pequeño: **N = 40** (el 2,7 % de la corrida, 0,7 min). Cubre el fin de la fase de las 5 corridas según "llega al deadline"; en base_pequeno_r03, el 90 % de los DISCONFIRM llega recién en la 153 (tiene pocos DISCONFIRM y uno tardío).
  - Mediano: **N = 150** (el 5,0 % de la corrida, 1,3 min). Cubre el fin de la fase de las 5 corridas.
  - Grande: **N = 400** (el 9,1 % de la corrida, 2,3 min). Cubre el fin de la fase de las 5 corridas.

  - **Compromiso:** con N más chico se dispara antes, pero el LLM puede no haber visto ni el arranque completo; con N más grande el resumen se parece más al final, pero se pierde más corrida y, para parecerse de verdad, habría que esperar casi hasta el final (forma a).
  - **Condición** *[deducido]*: con ese N el resumen describe el arranque. Si P3 usa la opción A, hay que decirle al LLM que está viendo el arranque (hoy el resumen solo trae `motivo_fin_negociacion` = "en_curso" y las negociaciones vistas) o mostrarle otra cosa; eso es una decisión de diseño de P3, no de N.
  - **Variación entre corridas:** el N de cada forma varía poco dentro de un escenario (ver los rangos en las tablas). La excepción es la forma (b) en el pequeño r03, por el DISCONFIRM tardío.


## Pequeño (5 corridas; 1.483 (1.479–1.593) negociaciones de la fase inicial)

**N desde el que la tasa queda cerca de su valor final** (mediana entre las corridas, rango mín.–máx.; debajo, el % de la corrida que representa ese N).

| tasa (valor final) | ±1 pp | ±2 pp | ±5 pp |
|---|---|---|---|
| Llega al deadline (final 0,9 % (0,8–1,1)) | N = 667 (649–745)<br>45 % (41–50) | N = 441 (422–508)<br>30 % (26–34) | N = 219 (206–261)<br>15 % (13–18) |
| Todos responden sin propuesta válida (final 92,9 % (92,6–93,2)) | N = 1.301 (1.284–1.376)<br>87 % (86–88) | N = 1.159 (1.140–1.221)<br>78 % (77–79) | N = 865 (583–892)<br>58 % (37–60) |
| DISCONFIRM (final 0,6 % (0,5–0,8)) | N = 546 (452–649)<br>37 % (31–43) | N = 340 (275–422)<br>23 % (19–28) | N = 160 (127–206)<br>11 % (9–14) |
| Con ganador (final 5,9 % (5,8–5,9)) | N = 1.267 (1.267–1.358)<br>85 % (85–86) | N = 1.107 (1.107–1.185)<br>75 % (74–75) | N = 804 (378–804)<br>54 % (24–54) |
| **Las cuatro a la vez** | N = 1.301 (1.284–1.376)<br>87 % (86–88) | N = 1.159 (1.140–1.221)<br>78 % (77–79) | N = 865 (583–892)<br>58 % (37–60) |

**Fin de la fase inicial y N candidatos**: tasas que vería el LLM en ese N (mediana entre las corridas) frente a su valor final (mediana).

| N candidato | N | % de la corrida | min. hasta N | llega | sin prop. válida | DISCONFIRM | con ganador |
|---|---|---|---|---|---|---|---|
| cada_n=10 | 10 (10–10) | 0,7 % (0,6–0,7) | 0,2 (0,2–0,2) | 10,0 % | 0,0 % | 20,0 % | 60,0 % |
| cada_n=20 | 20 (20–20) | 1,3 % (1,3–1,4) | 0,3 (0,3–0,4) | 45,0 % | 0,0 % | 35,0 % | 50,0 % |
| cada_n=30 | 30 (30–30) | 2,0 % (1,9–2,0) | 0,5 (0,5–0,5) | 40,0 % | 0,0 % | 30,0 % | 43,3 % |
| fin_fase_inicial | 31 (26–153) | 2,1 % (1,8–9,6) | 0,5 (0,5–2,1) | 42,3 % | 0,0 % | 29,0 % | 43,3 % |
| recomendado | 40 (40–40) | 2,7 % (2,5–2,7) | 0,7 (0,6–0,7) | 32,5 % | 20,0 % | 22,5 % | 35,0 % |
| cerca_2pp_las_cuatro | 1.159 (1.140–1.221) | 77,6 % (76,6–78,8) | 17,5 (16,8–18,2) | 1,1 % | 90,9 % | 0,8 % | 7,6 % |
| *valor final* | 1.483 (1.479–1.593) | 100 % | 24,0 (24,0–24,4) | 0,9 % | 92,9 % | 0,6 % | 5,9 % |

Fin de la fase inicial por corrida (N = máx.(90 % de DISCONFIRM, 90 % de llega)): pequeno_r01 35, pequeno_r02 30, pequeno_r03 153, pequeno_r04 31, pequeno_r05 26.

## Mediano (5 corridas; 2.980 (2.886–3.022) negociaciones de la fase inicial)

**N desde el que la tasa queda cerca de su valor final** (mediana entre las corridas, rango mín.–máx.; debajo, el % de la corrida que representa ese N).

| tasa (valor final) | ±1 pp | ±2 pp | ±5 pp |
|---|---|---|---|
| Llega al deadline (final 3,3 % (3,0–3,3)) | N = 2.207 (2.161–2.253)<br>75 % (73–76) | N = 1.795 (1.758–1.832)<br>61 % (59–62) | N = 1.142 (1.106–1.174)<br>39 % (37–40) |
| Todos responden sin propuesta válida (final 86,9 % (86,6–87,2)) | N = 2.757 (2.672–2.798)<br>93 % (93–93) | N = 2.575 (2.499–2.612)<br>86 % (86–87) | N = 2.110 (2.093–2.133)<br>71 % (71–73) |
| DISCONFIRM (final 2,1 % (2,0–2,2)) | N = 1.969 (1.935–2.031)<br>67 % (65–68) | N = 1.494 (1.457–1.553)<br>51 % (49–52) | N = 868 (837–911)<br>30 % (28–31) |
| Con ganador (final 9,6 % (9,1–9,8)) | N = 2.683 (2.596–2.730)<br>90 % (90–90) | N = 2.440 (2.375–2.494)<br>82 % (81–83) | N = 1.859 (1.811–1.911)<br>63 % (62–65) |
| **Las cuatro a la vez** | N = 2.757 (2.672–2.798)<br>93 % (93–93) | N = 2.575 (2.499–2.612)<br>86 % (86–87) | N = 2.110 (2.093–2.133)<br>71 % (71–73) |

**Fin de la fase inicial y N candidatos**: tasas que vería el LLM en ese N (mediana entre las corridas) frente a su valor final (mediana).

| N candidato | N | % de la corrida | min. hasta N | llega | sin prop. válida | DISCONFIRM | con ganador |
|---|---|---|---|---|---|---|---|
| cada_n=50 | 50 (50–50) | 1,7 % (1,7–1,7) | 0,4 (0,4–0,5) | 42,0 % | 0,0 % | 34,0 % | 30,0 % |
| cada_n=100 | 100 (100–100) | 3,4 % (3,3–3,5) | 0,9 (0,8–0,9) | 55,0 % | 0,0 % | 41,0 % | 33,0 % |
| cada_n=150 | 150 (150–150) | 5,0 % (5,0–5,2) | 1,3 (1,3–1,4) | 60,0 % | 0,7 % | 40,0 % | 32,7 % |
| fin_fase_inicial | 142 (133–146) | 4,9 % (4,5–4,9) | 1,3 (1,2–1,3) | 60,4 % | 0,0 % | 41,0 % | 34,6 % |
| recomendado | 150 (150–150) | 5,0 % (5,0–5,2) | 1,3 (1,3–1,4) | 60,0 % | 0,7 % | 40,0 % | 32,7 % |
| cerca_2pp_las_cuatro | 2.575 (2.499–2.612) | 86,5 % (86,4–86,9) | 20,3 (20,2–20,8) | 3,8 % | 84,9 % | 2,5 % | 11,0 % |
| *valor final* | 2.980 (2.886–3.022) | 100 % | 25,0 (24,5–25,9) | 3,3 % | 86,9 % | 2,1 % | 9,6 % |

Fin de la fase inicial por corrida (N = máx.(90 % de DISCONFIRM, 90 % de llega)): mediano_r01 143, mediano_r02 142, mediano_r03 146, mediano_r04 139, mediano_r05 133.

## Grande (5 corridas; 4.389 (4.296–4.699) negociaciones de la fase inicial)

**N desde el que la tasa queda cerca de su valor final** (mediana entre las corridas, rango mín.–máx.; debajo, el % de la corrida que representa ese N).

| tasa (valor final) | ±1 pp | ±2 pp | ±5 pp |
|---|---|---|---|
| Llega al deadline (final 5,2 % (5,0–5,5)) | N = 3.648 (3.554–3.936)<br>84 % (83–84) | N = 3.145 (3.050–3.394)<br>72 % (71–73) | N = 2.247 (2.140–2.400)<br>51 % (50–52) |
| Todos responden sin propuesta válida (final 80,4 % (78,9–81,8)) | N = 4.141 (4.088–4.466)<br>95 % (94–95) | N = 3.936 (3.876–4.199)<br>90 % (89–91) | N = 3.449 (3.400–3.656)<br>79 % (78–80) |
| DISCONFIRM (final 3,1 % (2,9–3,1)) | N = 3.266 (3.190–3.470)<br>74 % (73–76) | N = 2.622 (2.546–2.797)<br>60 % (58–61) | N = 1.657 (1.585–1.767)<br>38 % (36–39) |
| Con ganador (final 13,4 % (12,4–13,5)) | N = 4.038 (3.966–4.269)<br>92 % (91–93) | N = 3.758 (3.685–3.891)<br>86 % (83–86) | N = 3.090 (2.739–3.112)<br>71 % (58–72) |
| **Las cuatro a la vez** | N = 4.141 (4.088–4.466)<br>95 % (94–95) | N = 3.936 (3.876–4.199)<br>90 % (89–91) | N = 3.449 (3.400–3.656)<br>79 % (78–80) |

**Fin de la fase inicial y N candidatos**: tasas que vería el LLM en ese N (mediana entre las corridas) frente a su valor final (mediana).

| N candidato | N | % de la corrida | min. hasta N | llega | sin prop. válida | DISCONFIRM | con ganador |
|---|---|---|---|---|---|---|---|
| cada_n=100 | 100 (100–100) | 2,3 % (2,1–2,3) | 0,6 (0,6–0,6) | 50,0 % | 0,0 % | 31,0 % | 29,0 % |
| cada_n=200 | 200 (200–200) | 4,6 % (4,3–4,7) | 1,2 (1,1–1,2) | 53,5 % | 0,0 % | 34,5 % | 28,5 % |
| cada_n=300 | 300 (300–300) | 6,8 % (6,4–7,0) | 1,8 (1,7–1,8) | 60,3 % | 0,0 % | 39,0 % | 32,0 % |
| fin_fase_inicial | 336 (320–400) | 7,5 % (7,4–9,3) | 2,0 (1,9–2,3) | 62,5 % | 0,0 % | 36,7 % | 32,1 % |
| recomendado | 400 (400–400) | 9,1 % (8,5–9,3) | 2,3 (2,3–2,4) | 57,2 % | 6,8 % | 32,2 % | 30,2 % |
| cerca_2pp_las_cuatro | 3.936 (3.876–4.199) | 90,2 % (89,4–90,9) | 23,1 (22,9–23,4) | 5,8 % | 78,4 % | 3,4 % | 14,6 % |
| *valor final* | 4.389 (4.296–4.699) | 100 % | 26,8 (26,5–28,0) | 5,2 % | 80,4 % | 3,1 % | 13,4 % |

Fin de la fase inicial por corrida (N = máx.(90 % de DISCONFIRM, 90 % de llega)): grande_r01 400, grande_r02 336, grande_r03 357, grande_r04 328, grande_r05 320.

## Comprobaciones

- Lectura de P3 en vivo: en 15 de 15 corridas, las negociaciones de la fase inicial son exactamente las primeras filas que se leen sin conocer la captura (filas después de la captura: 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0).
- Las tasas del resumen vienen redondeadas a 0,1 (como las ve el LLM); la tolerancia se compara contra esos valores.

