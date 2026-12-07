# Calibracion del disparador

Corridas: pequeno 5, mediano 5, grande 5.

Notas:
- Se considera el PRIMER disparo de cada corrida. "n" = negociaciones vistas al
  dispararse: mediana y rango (min-max) entre las corridas que dispararon;
  "% vista" = fraccion de la negociacion vista (mediana). Los minutos estan en
  calibracion.csv, solo como informacion: se calculan con las horas del propio
  registro.
- Umbrales como fraccion; la regla se cumple con tasa > umbral (estricto) y solo
  con la ventana llena. "v" = ventana, "u" = umbral, "cal" = calentamiento; la
  primera evaluacion es en la negociacion max(cal, v).
- Llega al deadline: duracion >= deadline_ms - 10 ms.
- La tasa de DISCONFIRM incluye DISCONFIRM espurios del codigo original: el
  camion se compara consigo mismo o con CFPs que aun no proceso (H19 en
  HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md; cerca de la mitad en el escenario pequeno).
- Sin ganador incluye el barrido normal ("No hubieron propuestas").
- Fase inicial: "90 %" = negociacion en que ya ocurrio al menos el 90 % de los
  eventos de la corrida (el evento numero ceil(0.9 x total)); "ultimo" =
  negociacion del ultimo evento. La causa de que los eventos se concentren al
  comienzo NO esta verificada (ver llm/BITACORA.md, E7).

## pequeno

Fase inicial por corrida:

| corrida | negociaciones | DISCONFIRM (total / 90 % / ultimo) | llega al deadline (total / 90 % / ultimo) |
|---|---|---|---|
| base_pequeno_r01 | 1492 | 12 / 27 / 31 | 16 / 35 / 39 |
| base_pequeno_r02 | 1483 | 10 / 22 / 26 | 13 / 30 / 31 |
| base_pequeno_r03 | 1593 | 9 / 153 / 153 | 12 / 30 / 159 |
| base_pequeno_r04 | 1480 | 9 / 26 / 26 | 16 / 31 / 32 |
| base_pequeno_r05 | 1479 | 7 / 22 / 22 | 12 / 26 / 29 |

| id | regla | corridas con disparo | n mediana (rango) | % vista (mediana) |
|---|---|---|---|---|
| R001 | cada_n n=10 cal=0 | 5/5 | 10 (10-10) | 0.7 % |
| R002 | cada_n n=20 cal=0 | 5/5 | 20 (20-20) | 1.3 % |
| R003 | cada_n n=30 cal=0 | 5/5 | 30 (30-30) | 2 % |
| R004 | llega_deadline v=10 u=0.1 cal=10 | 5/5 | 11 (10-11) | 0.7 % |
| R005 | llega_deadline v=10 u=0.2 cal=10 | 5/5 | 12 (11-12) | 0.8 % |
| R006 | llega_deadline v=10 u=0.3 cal=10 | 5/5 | 13 (12-15) | 0.9 % |
| R007 | llega_deadline v=10 u=0.5 cal=10 | 4/5 | 16 (15-18) | 1 % |
| R008 | llega_deadline v=10 u=0.7 cal=10 | 4/5 | 21 (18-26) | 1.4 % |
| R009 | llega_deadline v=10 u=0.1 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R010 | llega_deadline v=10 u=0.2 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R011 | llega_deadline v=10 u=0.3 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R012 | llega_deadline v=10 u=0.5 cal=20 | 4/5 | 20 (20-20) | 1.3 % |
| R013 | llega_deadline v=10 u=0.7 cal=20 | 4/5 | 22 (20-26) | 1.5 % |
| R014 | llega_deadline v=10 u=0.1 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R015 | llega_deadline v=10 u=0.2 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R016 | llega_deadline v=10 u=0.3 cal=30 | 4/5 | 30 (30-30) | 2 % |
| R017 | llega_deadline v=10 u=0.5 cal=30 | 1/5 | 31 (31-31) | 2.1 % |
| R018 | llega_deadline v=10 u=0.7 cal=30 | 0/5 | - | - |
| R019 | llega_deadline v=20 u=0.1 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R020 | llega_deadline v=20 u=0.2 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R021 | llega_deadline v=20 u=0.3 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R022 | llega_deadline v=20 u=0.5 cal=20 | 4/5 | 24.5 (24-26) | 1.7 % |
| R023 | llega_deadline v=20 u=0.7 cal=20 | 0/5 | - | - |
| R024 | llega_deadline v=20 u=0.1 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R025 | llega_deadline v=20 u=0.2 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R026 | llega_deadline v=20 u=0.3 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R027 | llega_deadline v=20 u=0.5 cal=30 | 4/5 | 30 (30-30) | 2 % |
| R028 | llega_deadline v=20 u=0.7 cal=30 | 0/5 | - | - |
| R029 | llega_deadline v=30 u=0.1 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R030 | llega_deadline v=30 u=0.2 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R031 | llega_deadline v=30 u=0.3 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R032 | llega_deadline v=30 u=0.5 cal=30 | 1/5 | 32 (32-32) | 2.2 % |
| R033 | llega_deadline v=30 u=0.7 cal=30 | 0/5 | - | - |
| R034 | disconfirm v=10 u=0.1 cal=10 | 5/5 | 10 (10-10) | 0.7 % |
| R035 | disconfirm v=10 u=0.2 cal=10 | 5/5 | 11 (10-12) | 0.7 % |
| R036 | disconfirm v=10 u=0.3 cal=10 | 5/5 | 13 (13-17) | 0.9 % |
| R037 | disconfirm v=10 u=0.5 cal=10 | 2/5 | 17.5 (17-18) | 1.1 % |
| R038 | disconfirm v=10 u=0.7 cal=10 | 0/5 | - | - |
| R039 | disconfirm v=10 u=0.1 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R040 | disconfirm v=10 u=0.2 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R041 | disconfirm v=10 u=0.3 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R042 | disconfirm v=10 u=0.5 cal=20 | 2/5 | 20 (20-20) | 1.3 % |
| R043 | disconfirm v=10 u=0.7 cal=20 | 0/5 | - | - |
| R044 | disconfirm v=10 u=0.1 cal=30 | 3/5 | 30 (30-31) | 2 % |
| R045 | disconfirm v=10 u=0.2 cal=30 | 0/5 | - | - |
| R046 | disconfirm v=10 u=0.3 cal=30 | 0/5 | - | - |
| R047 | disconfirm v=10 u=0.5 cal=30 | 0/5 | - | - |
| R048 | disconfirm v=10 u=0.7 cal=30 | 0/5 | - | - |
| R049 | disconfirm v=20 u=0.1 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R050 | disconfirm v=20 u=0.2 cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R051 | disconfirm v=20 u=0.3 cal=20 | 4/5 | 20 (20-20) | 1.3 % |
| R052 | disconfirm v=20 u=0.5 cal=20 | 0/5 | - | - |
| R053 | disconfirm v=20 u=0.7 cal=20 | 0/5 | - | - |
| R054 | disconfirm v=20 u=0.1 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R055 | disconfirm v=20 u=0.2 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R056 | disconfirm v=20 u=0.3 cal=30 | 3/5 | 30 (30-30) | 2 % |
| R057 | disconfirm v=20 u=0.5 cal=30 | 0/5 | - | - |
| R058 | disconfirm v=20 u=0.7 cal=30 | 0/5 | - | - |
| R059 | disconfirm v=30 u=0.1 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R060 | disconfirm v=30 u=0.2 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R061 | disconfirm v=30 u=0.3 cal=30 | 2/5 | 30 (30-30) | 2 % |
| R062 | disconfirm v=30 u=0.5 cal=30 | 0/5 | - | - |
| R063 | disconfirm v=30 u=0.7 cal=30 | 0/5 | - | - |
| R064 | sin_ganador v=10 u=0.5 cal=10 | 5/5 | 13 (12-25) | 0.9 % |
| R065 | sin_ganador v=10 u=0.9 cal=10 | 5/5 | 37 (33-42) | 2.5 % |
| R066 | sin_ganador v=10 u=0.5 cal=20 | 5/5 | 20 (20-26) | 1.4 % |
| R067 | sin_ganador v=10 u=0.9 cal=20 | 5/5 | 37 (33-42) | 2.5 % |
| R068 | sin_ganador v=10 u=0.5 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R069 | sin_ganador v=10 u=0.9 cal=30 | 5/5 | 37 (33-42) | 2.5 % |
| R070 | sin_ganador v=20 u=0.5 cal=20 | 5/5 | 25 (20-26) | 1.6 % |
| R071 | sin_ganador v=20 u=0.9 cal=20 | 5/5 | 47 (43-48) | 3.2 % |
| R072 | sin_ganador v=20 u=0.5 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R073 | sin_ganador v=20 u=0.9 cal=30 | 5/5 | 47 (43-48) | 3.2 % |
| R074 | sin_ganador v=30 u=0.5 cal=30 | 5/5 | 30 (30-30) | 2 % |
| R075 | sin_ganador v=30 u=0.9 cal=30 | 5/5 | 56 (51-57) | 3.8 % |
| R076 | cierre_deadline v=10 u=0.1 cal=10 | 2/5 | 29.5 (29-30) | 2 % |
| R077 | cierre_deadline v=10 u=0.2 cal=10 | 1/5 | 31 (31-31) | 2.1 % |
| R078 | cierre_deadline v=10 u=0.1 cal=20 | 2/5 | 29.5 (29-30) | 2 % |
| R079 | cierre_deadline v=10 u=0.2 cal=20 | 1/5 | 31 (31-31) | 2.1 % |
| R080 | cierre_deadline v=10 u=0.1 cal=30 | 2/5 | 30 (30-30) | 2 % |
| R081 | cierre_deadline v=10 u=0.2 cal=30 | 1/5 | 31 (31-31) | 2.1 % |
| R082 | cierre_deadline v=20 u=0.1 cal=20 | 1/5 | 31 (31-31) | 2.1 % |
| R083 | cierre_deadline v=20 u=0.2 cal=20 | 0/5 | - | - |
| R084 | cierre_deadline v=20 u=0.1 cal=30 | 1/5 | 31 (31-31) | 2.1 % |
| R085 | cierre_deadline v=20 u=0.2 cal=30 | 0/5 | - | - |
| R086 | cierre_deadline v=30 u=0.1 cal=30 | 0/5 | - | - |
| R087 | cierre_deadline v=30 u=0.2 cal=30 | 0/5 | - | - |
| R088 | (llega_deadline v=20 u=0.3) O (disconfirm v=20 u=0.3) cal=20 | 5/5 | 20 (20-20) | 1.3 % |
| R089 | (llega_deadline v=20 u=0.2) Y (disconfirm v=20 u=0.2) cal=20 | 5/5 | 20 (20-20) | 1.3 % |

## mediano

Fase inicial por corrida:

| corrida | negociaciones | DISCONFIRM (total / 90 % / ultimo) | llega al deadline (total / 90 % / ultimo) |
|---|---|---|---|
| base_mediano_r01 | 2907 | 62 / 133 / 474 | 96 / 143 / 486 |
| base_mediano_r02 | 2886 | 63 / 127 / 339 | 94 / 142 / 350 |
| base_mediano_r03 | 2999 | 59 / 128 / 329 | 89 / 146 / 345 |
| base_mediano_r04 | 3022 | 62 / 132 / 1037 | 93 / 139 / 1047 |
| base_mediano_r05 | 2980 | 66 / 124 / 340 | 98 / 133 / 354 |

| id | regla | corridas con disparo | n mediana (rango) | % vista (mediana) |
|---|---|---|---|---|
| R090 | cada_n n=50 cal=0 | 5/5 | 50 (50-50) | 1.7 % |
| R091 | cada_n n=100 cal=0 | 5/5 | 100 (100-100) | 3.4 % |
| R092 | cada_n n=150 cal=0 | 5/5 | 150 (150-150) | 5 % |
| R093 | llega_deadline v=25 u=0.1 cal=25 | 5/5 | 25 (25-25) | 0.8 % |
| R094 | llega_deadline v=25 u=0.2 cal=25 | 5/5 | 25 (25-25) | 0.8 % |
| R095 | llega_deadline v=25 u=0.3 cal=25 | 5/5 | 25 (25-26) | 0.9 % |
| R096 | llega_deadline v=25 u=0.5 cal=25 | 5/5 | 30 (29-64) | 1 % |
| R097 | llega_deadline v=25 u=0.7 cal=25 | 5/5 | 67 (34-71) | 2.2 % |
| R098 | llega_deadline v=25 u=0.1 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R099 | llega_deadline v=25 u=0.2 cal=50 | 5/5 | 50 (50-54) | 1.7 % |
| R100 | llega_deadline v=25 u=0.3 cal=50 | 5/5 | 50 (50-56) | 1.7 % |
| R101 | llega_deadline v=25 u=0.5 cal=50 | 5/5 | 50 (50-64) | 1.7 % |
| R102 | llega_deadline v=25 u=0.7 cal=50 | 5/5 | 67 (50-71) | 2.2 % |
| R103 | llega_deadline v=25 u=0.1 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R104 | llega_deadline v=25 u=0.2 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R105 | llega_deadline v=25 u=0.3 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R106 | llega_deadline v=25 u=0.5 cal=100 | 5/5 | 100 (100-101) | 3.4 % |
| R107 | llega_deadline v=25 u=0.7 cal=100 | 5/5 | 100 (100-112) | 3.4 % |
| R108 | llega_deadline v=25 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R109 | llega_deadline v=25 u=0.2 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R110 | llega_deadline v=25 u=0.3 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R111 | llega_deadline v=25 u=0.5 cal=150 | 4/5 | 150 (150-150) | 5 % |
| R112 | llega_deadline v=25 u=0.7 cal=150 | 2/5 | 150 (150-150) | 5.1 % |
| R113 | llega_deadline v=50 u=0.1 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R114 | llega_deadline v=50 u=0.2 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R115 | llega_deadline v=50 u=0.3 cal=50 | 5/5 | 50 (50-54) | 1.7 % |
| R116 | llega_deadline v=50 u=0.5 cal=50 | 5/5 | 58 (50-80) | 1.9 % |
| R117 | llega_deadline v=50 u=0.7 cal=50 | 5/5 | 92 (57-150) | 3.1 % |
| R118 | llega_deadline v=50 u=0.1 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R119 | llega_deadline v=50 u=0.2 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R120 | llega_deadline v=50 u=0.3 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R121 | llega_deadline v=50 u=0.5 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R122 | llega_deadline v=50 u=0.7 cal=100 | 5/5 | 100 (100-150) | 3.5 % |
| R123 | llega_deadline v=50 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R124 | llega_deadline v=50 u=0.2 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R125 | llega_deadline v=50 u=0.3 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R126 | llega_deadline v=50 u=0.5 cal=150 | 4/5 | 150 (150-150) | 5 % |
| R127 | llega_deadline v=50 u=0.7 cal=150 | 3/5 | 150 (150-150) | 5 % |
| R128 | llega_deadline v=100 u=0.1 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R129 | llega_deadline v=100 u=0.2 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R130 | llega_deadline v=100 u=0.3 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R131 | llega_deadline v=100 u=0.5 cal=100 | 5/5 | 100 (100-104) | 3.4 % |
| R132 | llega_deadline v=100 u=0.7 cal=100 | 3/5 | 115 (103-138) | 3.9 % |
| R133 | llega_deadline v=100 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R134 | llega_deadline v=100 u=0.2 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R135 | llega_deadline v=100 u=0.3 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R136 | llega_deadline v=100 u=0.5 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R137 | llega_deadline v=100 u=0.7 cal=150 | 2/5 | 150 (150-150) | 5.1 % |
| R138 | llega_deadline v=150 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R139 | llega_deadline v=150 u=0.2 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R140 | llega_deadline v=150 u=0.3 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R141 | llega_deadline v=150 u=0.5 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R142 | llega_deadline v=150 u=0.7 cal=150 | 0/5 | - | - |
| R143 | disconfirm v=25 u=0.1 cal=25 | 5/5 | 25 (25-25) | 0.8 % |
| R144 | disconfirm v=25 u=0.2 cal=25 | 5/5 | 25 (25-42) | 0.8 % |
| R145 | disconfirm v=25 u=0.3 cal=25 | 5/5 | 25 (25-50) | 0.9 % |
| R146 | disconfirm v=25 u=0.5 cal=25 | 5/5 | 84 (64-91) | 2.8 % |
| R147 | disconfirm v=25 u=0.7 cal=25 | 1/5 | 84 (84-84) | 2.9 % |
| R148 | disconfirm v=25 u=0.1 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R149 | disconfirm v=25 u=0.2 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R150 | disconfirm v=25 u=0.3 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R151 | disconfirm v=25 u=0.5 cal=50 | 5/5 | 84 (64-91) | 2.8 % |
| R152 | disconfirm v=25 u=0.7 cal=50 | 1/5 | 84 (84-84) | 2.9 % |
| R153 | disconfirm v=25 u=0.1 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R154 | disconfirm v=25 u=0.2 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R155 | disconfirm v=25 u=0.3 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R156 | disconfirm v=25 u=0.5 cal=100 | 5/5 | 100 (100-105) | 3.4 % |
| R157 | disconfirm v=25 u=0.7 cal=100 | 0/5 | - | - |
| R158 | disconfirm v=25 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R159 | disconfirm v=25 u=0.2 cal=150 | 3/5 | 150 (150-150) | 5.2 % |
| R160 | disconfirm v=25 u=0.3 cal=150 | 0/5 | - | - |
| R161 | disconfirm v=25 u=0.5 cal=150 | 0/5 | - | - |
| R162 | disconfirm v=25 u=0.7 cal=150 | 0/5 | - | - |
| R163 | disconfirm v=50 u=0.1 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R164 | disconfirm v=50 u=0.2 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R165 | disconfirm v=50 u=0.3 cal=50 | 5/5 | 50 (50-64) | 1.7 % |
| R166 | disconfirm v=50 u=0.5 cal=50 | 5/5 | 107 (80-114) | 3.5 % |
| R167 | disconfirm v=50 u=0.7 cal=50 | 0/5 | - | - |
| R168 | disconfirm v=50 u=0.1 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R169 | disconfirm v=50 u=0.2 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R170 | disconfirm v=50 u=0.3 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R171 | disconfirm v=50 u=0.5 cal=100 | 5/5 | 107 (100-114) | 3.5 % |
| R172 | disconfirm v=50 u=0.7 cal=100 | 0/5 | - | - |
| R173 | disconfirm v=50 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R174 | disconfirm v=50 u=0.2 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R175 | disconfirm v=50 u=0.3 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R176 | disconfirm v=50 u=0.5 cal=150 | 0/5 | - | - |
| R177 | disconfirm v=50 u=0.7 cal=150 | 0/5 | - | - |
| R178 | disconfirm v=100 u=0.1 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R179 | disconfirm v=100 u=0.2 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R180 | disconfirm v=100 u=0.3 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R181 | disconfirm v=100 u=0.5 cal=100 | 2/5 | 121 (116-126) | 4.1 % |
| R182 | disconfirm v=100 u=0.7 cal=100 | 0/5 | - | - |
| R183 | disconfirm v=100 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R184 | disconfirm v=100 u=0.2 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R185 | disconfirm v=100 u=0.3 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R186 | disconfirm v=100 u=0.5 cal=150 | 0/5 | - | - |
| R187 | disconfirm v=100 u=0.7 cal=150 | 0/5 | - | - |
| R188 | disconfirm v=150 u=0.1 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R189 | disconfirm v=150 u=0.2 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R190 | disconfirm v=150 u=0.3 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R191 | disconfirm v=150 u=0.5 cal=150 | 0/5 | - | - |
| R192 | disconfirm v=150 u=0.7 cal=150 | 0/5 | - | - |
| R193 | sin_ganador v=25 u=0.5 cal=25 | 5/5 | 25 (25-25) | 0.8 % |
| R194 | sin_ganador v=25 u=0.9 cal=25 | 5/5 | 168 (158-176) | 5.7 % |
| R195 | sin_ganador v=25 u=0.5 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R196 | sin_ganador v=25 u=0.9 cal=50 | 5/5 | 168 (158-176) | 5.7 % |
| R197 | sin_ganador v=25 u=0.5 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R198 | sin_ganador v=25 u=0.9 cal=100 | 5/5 | 168 (158-176) | 5.7 % |
| R199 | sin_ganador v=25 u=0.5 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R200 | sin_ganador v=25 u=0.9 cal=150 | 5/5 | 168 (158-176) | 5.7 % |
| R201 | sin_ganador v=50 u=0.5 cal=50 | 5/5 | 50 (50-50) | 1.7 % |
| R202 | sin_ganador v=50 u=0.9 cal=50 | 5/5 | 202 (187-1362) | 6.7 % |
| R203 | sin_ganador v=50 u=0.5 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R204 | sin_ganador v=50 u=0.9 cal=100 | 5/5 | 202 (187-1362) | 6.7 % |
| R205 | sin_ganador v=50 u=0.5 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R206 | sin_ganador v=50 u=0.9 cal=150 | 5/5 | 202 (187-1362) | 6.7 % |
| R207 | sin_ganador v=100 u=0.5 cal=100 | 5/5 | 100 (100-100) | 3.4 % |
| R208 | sin_ganador v=100 u=0.9 cal=100 | 5/5 | 252 (237-1376) | 8.4 % |
| R209 | sin_ganador v=100 u=0.5 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R210 | sin_ganador v=100 u=0.9 cal=150 | 5/5 | 252 (237-1376) | 8.4 % |
| R211 | sin_ganador v=150 u=0.5 cal=150 | 5/5 | 150 (150-150) | 5 % |
| R212 | sin_ganador v=150 u=0.9 cal=150 | 5/5 | 302 (287-1381) | 10.2 % |
| R213 | cierre_deadline v=25 u=0.1 cal=25 | 2/5 | 145.5 (141-150) | 4.9 % |
| R214 | cierre_deadline v=25 u=0.2 cal=25 | 0/5 | - | - |
| R215 | cierre_deadline v=25 u=0.1 cal=50 | 2/5 | 145.5 (141-150) | 4.9 % |
| R216 | cierre_deadline v=25 u=0.2 cal=50 | 0/5 | - | - |
| R217 | cierre_deadline v=25 u=0.1 cal=100 | 2/5 | 145.5 (141-150) | 4.9 % |
| R218 | cierre_deadline v=25 u=0.2 cal=100 | 0/5 | - | - |
| R219 | cierre_deadline v=25 u=0.1 cal=150 | 2/5 | 150 (150-150) | 5 % |
| R220 | cierre_deadline v=25 u=0.2 cal=150 | 0/5 | - | - |
| R221 | cierre_deadline v=50 u=0.1 cal=50 | 0/5 | - | - |
| R222 | cierre_deadline v=50 u=0.2 cal=50 | 0/5 | - | - |
| R223 | cierre_deadline v=50 u=0.1 cal=100 | 0/5 | - | - |
| R224 | cierre_deadline v=50 u=0.2 cal=100 | 0/5 | - | - |
| R225 | cierre_deadline v=50 u=0.1 cal=150 | 0/5 | - | - |
| R226 | cierre_deadline v=50 u=0.2 cal=150 | 0/5 | - | - |
| R227 | cierre_deadline v=100 u=0.1 cal=100 | 0/5 | - | - |
| R228 | cierre_deadline v=100 u=0.2 cal=100 | 0/5 | - | - |
| R229 | cierre_deadline v=100 u=0.1 cal=150 | 0/5 | - | - |
| R230 | cierre_deadline v=100 u=0.2 cal=150 | 0/5 | - | - |
| R231 | cierre_deadline v=150 u=0.1 cal=150 | 0/5 | - | - |
| R232 | cierre_deadline v=150 u=0.2 cal=150 | 0/5 | - | - |
| R233 | (llega_deadline v=50 u=0.3) O (disconfirm v=50 u=0.3) cal=50 | 5/5 | 50 (50-54) | 1.7 % |
| R234 | (llega_deadline v=50 u=0.2) Y (disconfirm v=50 u=0.2) cal=50 | 5/5 | 50 (50-50) | 1.7 % |

## grande

Fase inicial por corrida:

| corrida | negociaciones | DISCONFIRM (total / 90 % / ultimo) | llega al deadline (total / 90 % / ultimo) |
|---|---|---|---|
| base_grande_r01 | 4299 | 126 / 384 / 797 | 215 / 400 / 816 |
| base_grande_r02 | 4461 | 129 / 318 / 1253 | 233 / 336 / 1276 |
| base_grande_r03 | 4699 | 144 / 348 / 1026 | 246 / 357 / 1052 |
| base_grande_r04 | 4389 | 137 / 306 / 514 | 228 / 328 / 533 |
| base_grande_r05 | 4296 | 135 / 309 / 1547 | 237 / 320 / 1567 |

| id | regla | corridas con disparo | n mediana (rango) | % vista (mediana) |
|---|---|---|---|---|
| R235 | cada_n n=100 cal=0 | 5/5 | 100 (100-100) | 2.3 % |
| R236 | cada_n n=200 cal=0 | 5/5 | 200 (200-200) | 4.6 % |
| R237 | cada_n n=300 cal=0 | 5/5 | 300 (300-300) | 6.8 % |
| R238 | llega_deadline v=50 u=0.1 cal=50 | 5/5 | 50 (50-50) | 1.1 % |
| R239 | llega_deadline v=50 u=0.2 cal=50 | 5/5 | 50 (50-50) | 1.1 % |
| R240 | llega_deadline v=50 u=0.3 cal=50 | 5/5 | 50 (50-54) | 1.2 % |
| R241 | llega_deadline v=50 u=0.5 cal=50 | 5/5 | 54 (52-65) | 1.2 % |
| R242 | llega_deadline v=50 u=0.7 cal=50 | 5/5 | 74 (73-187) | 1.7 % |
| R243 | llega_deadline v=50 u=0.1 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R244 | llega_deadline v=50 u=0.2 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R245 | llega_deadline v=50 u=0.3 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R246 | llega_deadline v=50 u=0.5 cal=100 | 5/5 | 100 (100-166) | 2.3 % |
| R247 | llega_deadline v=50 u=0.7 cal=100 | 5/5 | 100 (100-240) | 2.3 % |
| R248 | llega_deadline v=50 u=0.1 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R249 | llega_deadline v=50 u=0.2 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R250 | llega_deadline v=50 u=0.3 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R251 | llega_deadline v=50 u=0.5 cal=200 | 5/5 | 200 (200-237) | 4.7 % |
| R252 | llega_deadline v=50 u=0.7 cal=200 | 5/5 | 248 (200-259) | 5.5 % |
| R253 | llega_deadline v=50 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R254 | llega_deadline v=50 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R255 | llega_deadline v=50 u=0.3 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R256 | llega_deadline v=50 u=0.5 cal=300 | 5/5 | 300 (300-375) | 6.8 % |
| R257 | llega_deadline v=50 u=0.7 cal=300 | 4/5 | 300 (300-300) | 6.8 % |
| R258 | llega_deadline v=100 u=0.1 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R259 | llega_deadline v=100 u=0.2 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R260 | llega_deadline v=100 u=0.3 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R261 | llega_deadline v=100 u=0.5 cal=100 | 5/5 | 101 (100-120) | 2.4 % |
| R262 | llega_deadline v=100 u=0.7 cal=100 | 5/5 | 251 (111-274) | 5.8 % |
| R263 | llega_deadline v=100 u=0.1 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R264 | llega_deadline v=100 u=0.2 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R265 | llega_deadline v=100 u=0.3 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R266 | llega_deadline v=100 u=0.5 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R267 | llega_deadline v=100 u=0.7 cal=200 | 4/5 | 259.5 (212-274) | 5.9 % |
| R268 | llega_deadline v=100 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R269 | llega_deadline v=100 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R270 | llega_deadline v=100 u=0.3 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R271 | llega_deadline v=100 u=0.5 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R272 | llega_deadline v=100 u=0.7 cal=300 | 3/5 | 300 (300-300) | 6.8 % |
| R273 | llega_deadline v=200 u=0.1 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R274 | llega_deadline v=200 u=0.2 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R275 | llega_deadline v=200 u=0.3 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R276 | llega_deadline v=200 u=0.5 cal=200 | 5/5 | 200 (200-213) | 4.6 % |
| R277 | llega_deadline v=200 u=0.7 cal=200 | 3/5 | 332 (234-335) | 7.5 % |
| R278 | llega_deadline v=200 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R279 | llega_deadline v=200 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R280 | llega_deadline v=200 u=0.3 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R281 | llega_deadline v=200 u=0.5 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R282 | llega_deadline v=200 u=0.7 cal=300 | 3/5 | 332 (300-335) | 7.5 % |
| R283 | llega_deadline v=300 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R284 | llega_deadline v=300 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R285 | llega_deadline v=300 u=0.3 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R286 | llega_deadline v=300 u=0.5 cal=300 | 5/5 | 300 (300-302) | 6.8 % |
| R287 | llega_deadline v=300 u=0.7 cal=300 | 1/5 | 317 (317-317) | 7.4 % |
| R288 | disconfirm v=50 u=0.1 cal=50 | 5/5 | 50 (50-50) | 1.1 % |
| R289 | disconfirm v=50 u=0.2 cal=50 | 5/5 | 50 (50-50) | 1.1 % |
| R290 | disconfirm v=50 u=0.3 cal=50 | 5/5 | 50 (50-60) | 1.1 % |
| R291 | disconfirm v=50 u=0.5 cal=50 | 3/5 | 205 (150-248) | 4.8 % |
| R292 | disconfirm v=50 u=0.7 cal=50 | 0/5 | - | - |
| R293 | disconfirm v=50 u=0.1 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R294 | disconfirm v=50 u=0.2 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R295 | disconfirm v=50 u=0.3 cal=100 | 5/5 | 103 (100-157) | 2.3 % |
| R296 | disconfirm v=50 u=0.5 cal=100 | 3/5 | 205 (150-248) | 4.8 % |
| R297 | disconfirm v=50 u=0.7 cal=100 | 0/5 | - | - |
| R298 | disconfirm v=50 u=0.1 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R299 | disconfirm v=50 u=0.2 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R300 | disconfirm v=50 u=0.3 cal=200 | 5/5 | 200 (200-205) | 4.7 % |
| R301 | disconfirm v=50 u=0.5 cal=200 | 3/5 | 228 (205-248) | 5.2 % |
| R302 | disconfirm v=50 u=0.7 cal=200 | 0/5 | - | - |
| R303 | disconfirm v=50 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R304 | disconfirm v=50 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R305 | disconfirm v=50 u=0.3 cal=300 | 5/5 | 300 (300-332) | 6.8 % |
| R306 | disconfirm v=50 u=0.5 cal=300 | 0/5 | - | - |
| R307 | disconfirm v=50 u=0.7 cal=300 | 0/5 | - | - |
| R308 | disconfirm v=100 u=0.1 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R309 | disconfirm v=100 u=0.2 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R310 | disconfirm v=100 u=0.3 cal=100 | 5/5 | 100 (100-112) | 2.3 % |
| R311 | disconfirm v=100 u=0.5 cal=100 | 3/5 | 262 (210-288) | 6 % |
| R312 | disconfirm v=100 u=0.7 cal=100 | 0/5 | - | - |
| R313 | disconfirm v=100 u=0.1 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R314 | disconfirm v=100 u=0.2 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R315 | disconfirm v=100 u=0.3 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R316 | disconfirm v=100 u=0.5 cal=200 | 3/5 | 262 (210-288) | 6 % |
| R317 | disconfirm v=100 u=0.7 cal=200 | 0/5 | - | - |
| R318 | disconfirm v=100 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R319 | disconfirm v=100 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R320 | disconfirm v=100 u=0.3 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R321 | disconfirm v=100 u=0.5 cal=300 | 2/5 | 300 (300-300) | 6.6 % |
| R322 | disconfirm v=100 u=0.7 cal=300 | 0/5 | - | - |
| R323 | disconfirm v=200 u=0.1 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R324 | disconfirm v=200 u=0.2 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R325 | disconfirm v=200 u=0.3 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R326 | disconfirm v=200 u=0.5 cal=200 | 0/5 | - | - |
| R327 | disconfirm v=200 u=0.7 cal=200 | 0/5 | - | - |
| R328 | disconfirm v=200 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R329 | disconfirm v=200 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R330 | disconfirm v=200 u=0.3 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R331 | disconfirm v=200 u=0.5 cal=300 | 0/5 | - | - |
| R332 | disconfirm v=200 u=0.7 cal=300 | 0/5 | - | - |
| R333 | disconfirm v=300 u=0.1 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R334 | disconfirm v=300 u=0.2 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R335 | disconfirm v=300 u=0.3 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R336 | disconfirm v=300 u=0.5 cal=300 | 0/5 | - | - |
| R337 | disconfirm v=300 u=0.7 cal=300 | 0/5 | - | - |
| R338 | sin_ganador v=50 u=0.5 cal=50 | 5/5 | 50 (50-50) | 1.1 % |
| R339 | sin_ganador v=50 u=0.9 cal=50 | 5/5 | 2104 (567-2292) | 47.2 % |
| R340 | sin_ganador v=50 u=0.5 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R341 | sin_ganador v=50 u=0.9 cal=100 | 5/5 | 2104 (567-2292) | 47.2 % |
| R342 | sin_ganador v=50 u=0.5 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R343 | sin_ganador v=50 u=0.9 cal=200 | 5/5 | 2104 (567-2292) | 47.2 % |
| R344 | sin_ganador v=50 u=0.5 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R345 | sin_ganador v=50 u=0.9 cal=300 | 5/5 | 2104 (567-2292) | 47.2 % |
| R346 | sin_ganador v=100 u=0.5 cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R347 | sin_ganador v=100 u=0.9 cal=100 | 5/5 | 2130 (1660-2336) | 47.7 % |
| R348 | sin_ganador v=100 u=0.5 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R349 | sin_ganador v=100 u=0.9 cal=200 | 5/5 | 2130 (1660-2336) | 47.7 % |
| R350 | sin_ganador v=100 u=0.5 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R351 | sin_ganador v=100 u=0.9 cal=300 | 5/5 | 2130 (1660-2336) | 47.7 % |
| R352 | sin_ganador v=200 u=0.5 cal=200 | 5/5 | 200 (200-200) | 4.6 % |
| R353 | sin_ganador v=200 u=0.9 cal=200 | 5/5 | 2341 (2202-2388) | 52.4 % |
| R354 | sin_ganador v=200 u=0.5 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R355 | sin_ganador v=200 u=0.9 cal=300 | 5/5 | 2341 (2202-2388) | 52.4 % |
| R356 | sin_ganador v=300 u=0.5 cal=300 | 5/5 | 300 (300-300) | 6.8 % |
| R357 | sin_ganador v=300 u=0.9 cal=300 | 5/5 | 2375 (2315-2441) | 53.5 % |
| R358 | cierre_deadline v=50 u=0.1 cal=50 | 3/5 | 349 (346-406) | 8.1 % |
| R359 | cierre_deadline v=50 u=0.2 cal=50 | 1/5 | 414 (414-414) | 9.6 % |
| R360 | cierre_deadline v=50 u=0.1 cal=100 | 3/5 | 349 (346-406) | 8.1 % |
| R361 | cierre_deadline v=50 u=0.2 cal=100 | 1/5 | 414 (414-414) | 9.6 % |
| R362 | cierre_deadline v=50 u=0.1 cal=200 | 3/5 | 349 (346-406) | 8.1 % |
| R363 | cierre_deadline v=50 u=0.2 cal=200 | 1/5 | 414 (414-414) | 9.6 % |
| R364 | cierre_deadline v=50 u=0.1 cal=300 | 3/5 | 349 (346-406) | 8.1 % |
| R365 | cierre_deadline v=50 u=0.2 cal=300 | 1/5 | 414 (414-414) | 9.6 % |
| R366 | cierre_deadline v=100 u=0.1 cal=100 | 1/5 | 414 (414-414) | 9.6 % |
| R367 | cierre_deadline v=100 u=0.2 cal=100 | 0/5 | - | - |
| R368 | cierre_deadline v=100 u=0.1 cal=200 | 1/5 | 414 (414-414) | 9.6 % |
| R369 | cierre_deadline v=100 u=0.2 cal=200 | 0/5 | - | - |
| R370 | cierre_deadline v=100 u=0.1 cal=300 | 1/5 | 414 (414-414) | 9.6 % |
| R371 | cierre_deadline v=100 u=0.2 cal=300 | 0/5 | - | - |
| R372 | cierre_deadline v=200 u=0.1 cal=200 | 0/5 | - | - |
| R373 | cierre_deadline v=200 u=0.2 cal=200 | 0/5 | - | - |
| R374 | cierre_deadline v=200 u=0.1 cal=300 | 0/5 | - | - |
| R375 | cierre_deadline v=200 u=0.2 cal=300 | 0/5 | - | - |
| R376 | cierre_deadline v=300 u=0.1 cal=300 | 0/5 | - | - |
| R377 | cierre_deadline v=300 u=0.2 cal=300 | 0/5 | - | - |
| R378 | (llega_deadline v=100 u=0.3) O (disconfirm v=100 u=0.3) cal=100 | 5/5 | 100 (100-100) | 2.3 % |
| R379 | (llega_deadline v=100 u=0.2) Y (disconfirm v=100 u=0.2) cal=100 | 5/5 | 100 (100-100) | 2.3 % |
