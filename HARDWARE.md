# Hardware del probador de fugas

## Componentes definidos

| Componente | Especificación |
| --- | --- |
| Controlador | Raspberry Pi 3 Model B con Raspberry Pi OS |
| Pantalla | Táctil capacitiva de 7 pulgadas, 1024 × 600 |
| Presión | 160MDSA3, alimentación de 3,3 V desde la Raspberry Pi y comunicación SPI |
| Actuadores | Motor de la bomba y cinco electroválvulas, todos nominales de 6 V |
| Driver | Toshiba TBD62083APG, ocho salidas de lado bajo |
| Alimentación de cargas | Fuente de 6 V CC en el montaje de referencia probado. 5 V en evaluación |

## Conector de 40 pines de la Raspberry Pi

Referencia para el diseño con SPI0. Los números físicos corresponden al conector; BCM identifica el GPIO en software. La asignación definitiva se aprueba con el esquema.

| Función | Pin físico | BCM | Nota |
| --- | ---: | ---: | --- |
| 3,3 V | 1 o 17 | — | Alimentación de sensores; confirmar consumo total |
| GND | 6, entre otros | — | Referencia de señal; definir retorno de potencia |
| SPI0 MOSI | 19 | 10 | No lo requiere el sensor|
| SPI0 MISO | 21 | 9 | Datos hacia la Raspberry Pi |
| SPI0 SCLK | 23 | 11 | Reloj |
| SPI0 CE0 | 24 | 8 | Selección usada en la prueba de un sensor |
| SPI0 CE1 | 26 | 7 | Selección disponible |

La prueba de un 160MDSA3 usó los pines predeterminados de SPI0 y CE0, sin conexión MOSI. El script abrió `spidev` en bus 0, dispositivo 0, con modo 0, 500 kHz y 8 bits por palabra. Por lectura solicitó dos bytes, interpretó los dos bits superiores como estado y los 14 restantes como presión cruda. Solo convirtió las muestras con estado cero. La conversión usada asigna los conteos 1638–14745 a −160–160 mbar. El script esperó 20 ms entre lecturas. Estos parámetros corresponden a la prueba reportada y queda pendiente contrastarlos con la ficha del sensor.

El montaje tiene un sensor por rama. Si los cuatro comparten SPI0, definir cómo obtener cuatro selecciones independientes y verificar que cada sensor libere MISO al quedar deseleccionado. Revisar qué pines ocupa la pantalla antes de cerrar las asignaciones.

[Documentación oficial de Raspberry Pi](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)

## TBD62083APG (DIP-18)

La tabla recoge los GPIO configurados en ambos modos físicos. El cambio
de V1 y V2 a BCM 22 y 23 está pendiente de verificación en el banco.

| Canal | Entrada (pin) | Salida (pin) | Carga | GPIO BCM | Pin físico Pi |
| --- | --- | --- | --- | ---: | ---: |
| 1 | I1 (1) | O1 (18) | Válvula 1 | 22 | 15 |
| 2 | I2 (2) | O2 (17) | Válvula 2 | 23 | 16 |
| 3 | I3 (3) | O3 (16) | Válvula 3 | 4 | 7 |
| 4 | I4 (4) | O4 (15) | Válvula 4 | 17 | 11 |
| 5 | I5 (5) | O5 (14) | Motor (canal según el dibujo) | 27 | 13 |
| 6 | I6 (6) | O6 (13) | Pendiente | — | — |
| 7 | I7 (7) | O7 (12) | Pendiente | — | — |
| 8 | I8 (8) | O8 (11) | Pendiente | — | — |

El dibujo eléctrico muestra masa común entre la Raspberry Pi, el driver y la fuente, con COM conectado a +6 V.

El pin 9 es GND. El pin 10 (COMMON) es el común de los diodos de protección. Para el esquema típico con cargas inductivas y una sola fuente de actuadores, COMMON va al positivo de esa fuente. Definir en el esquema el retorno de corriente y las protecciones. Los 500 mA por canal de la ficha son un máximo absoluto; el dimensionamiento depende de la simultaneidad, el ciclo de trabajo y la temperatura.

[Ficha técnica de Toshiba](https://toshiba.semicon-storage.com/info/datasheet_en_20160511.pdf?did=29893)

## Montaje neumático probado

Una bomba alimenta un colector común con cuatro ramas. En cada rama, la válvula V1–V4 está antes del punto de medición P1–P4 y de la carga correspondiente. Al cerrar la válvula, el punto de medición queda del lado de la carga. El diagrama muestra el reposo con la bomba apagada y las cuatro válvulas cerradas, y pide comprobar la presión inicial antes del ensayo.

En el montaje actual, la carga se despresuriza al desconectarla manualmente. La quinta válvula queda en reserva.

## Banco supervisado con P1

La bomba es de diafragma. P1 está en una derivación a la salida de V1,
antes de la manguera larga. El operador informó que el globo de la sonda
se infla con unos 15 ml. Es un dato aproximado, sin una presión asociada.

```text
Bomba ── V1 ──┬── manguera de 1,20 m ── globo de la sonda
              P1
```

Las mangueras tienen 1,59 mm de diámetro interno. La carga ensayada usa
1,20 m de manguera y los equipos usan aproximadamente 20 cm. El volumen
interno de esos tramos es de 2,38 ml y 0,40 ml respectivamente, sin incluir
la carga ni los conectores.

V1 se identificó como FA0520E. En la [variante de tres vías documentada
por Adafruit](https://www.adafruit.com/product/4663?gQT=1), el puerto central
comunica con el plástico al energizar y con el metálico al desenergizar.
El operador confirmó bomba al puerto plástico, P1 y carga al central y
tapón en el metálico. En esa variante, al desenergizar V1 la carga queda
comunicada con el tapón. La retención depende de la estanqueidad del
tapón, la válvula, las conexiones y la carga. La orden de cierre indica
desenergización y no demuestra aislamiento.
La [ficha de la válvula](https://cdn-shop.adafruit.com/product-files/4663/4663_C14660_DC_6V.pdf)
especifica una prueba de descarga, sin indicar el tiempo de conmutación.

El operador confirmó bomba BCM 27 activa en HIGH, V1–V4 descritas inicialmente como normalmente cerradas
y activas en HIGH, y P1 en SPI0/CE0 con la conversión calibrada indicada arriba.
Estos datos corresponden a este banco. No hay P0, válvula de venteo común ni
protección independiente instalada.

El controlador experimental muestrea cada 10 ms nominales y espera al menos
20 ms entre la orden de apertura de V1 y el encendido. Transcurridos 100 ms
desde la orden de encendido, empieza a reunir tres muestras para evaluar
el objetivo de 35 cmH₂O sobre la mediana móvil. El máximo de llenado es 5 s.
El umbral de fallo de 60 cmH₂O en P1 se aplica desde la primera lectura.
Al alcanzar el objetivo se ordena apagar la bomba, cerrar V1
y registrar 20 s desde la orden de cierre. Ante fallo o cancelación se solicita
apagar la bomba y abrir V1–V4. Esta respuesta requiere validación física.
Abrir las ramas puede comunicar cargas sin descargar a la atmósfera. Al cortar
la alimentación puede quedar presión atrapada o producirse un venteo según las conexiones.
Si V1 no abre, P1 no mide la presión de salida de la bomba.

El operador midió 60 cmH₂O en una prueba de 60 s con las válvulas cerradas.
Es una observación de ese montaje, sin garantía de presión máxima de la bomba.

En otra prueba manual, el operador energizó V1 antes de encender la bomba,
mantuvo la bomba encendida unos 3–4 s y apagó ambas a la vez. Informó lecturas
de hasta 150 cmH₂O con el mismo sensor y registrador. P1 tenía una toma
conectada a la rama y la otra a la atmósfera, con polaridad confirmada por
el operador. Falta distinguir un pico de una presión retenida y determinar
dónde se midieron los 60 cmH₂O con V1 cerrada. No usar esos tiempos como
consigna ni los 60 cmH₂O como límite físico.

El operador aclaró que 30–40 cmH₂O corresponde al uso por comodidad del
paciente. Informó funcionamiento de la sonda a 110 cmH₂O y deformación
a 180–200 cmH₂O. Son observaciones del operador. Queda por validar la presión
transitoria admisible y su duración para cada modelo y para el banco completo.

El ensayo de identificación sin paciente usa un pulso nominal de hasta 3 s
y un umbral de fallo de 110 cmH₂O en P1. El ciclo habitual conserva su
umbral de 60 cmH₂O. Ambos dependen del muestreo y del tiempo de respuesta
de los actuadores. Falta validar la protección independiente y el estado
ante fallos antes de la prueba física.

La confirmación de preparación con `P` es común a los dos ciclos físicos.
El registro pasivo y la simulación no solicitan confirmaciones de actuadores.

## Propuesta de supervisión y venteo del colector

Esquema conceptual pendiente de validación. P0 y V5 se conectan al colector común, antes de las cuatro válvulas de aislamiento.

```text
Bomba ── Colector ──┬── P0
                    ├── V5 ── Atmósfera
                    ├── V1 ── P1 ── Carga 1
                    ├── V2 ── P2 ── Carga 2
                    ├── V3 ── P3 ── Carga 3
                    └── V4 ── P4 ── Carga 4
```

**P0** mediría la presión de salida de la bomba incluso con todas las ramas aisladas. Si durante el llenado sube P0 y la presión del puerto seleccionado permanece estable, habría que investigar una válvula cerrada, una obstrucción o un fallo de medición antes de atribuir el problema al producto.

**V5** permitiría ventear el colector entre ensayos y evaluar la descarga individual de una carga comunicada con él. P0 permitiría verificar la descarga del colector. Una carga aislada puede seguir presurizada y requiere verificación en su propio sensor P1–P4.

El venteo atmosférico no genera vacío. La necesidad de una bomba de vacío depende de los tiempos de descarga y de si se requieren ciclos de presión negativa. Ni P0 ni V5 sustituyen una protección independiente contra sobrepresión.

## Datos necesarios antes de integrar el control físico

- Confirmar que el motor usa el canal I5/O5 y el tipo normalmente abierto o cerrado de cada válvula.
- Medir corriente de arranque, régimen y bloqueo del motor y corriente de las bobinas. Si se ensaya con 5 V, medir la tensión en cada carga con el driver y comprobar arranque, accionamiento y temperatura. Dimensionar fuente, cableado, desacoplo y protecciones con esos resultados.
- Completar selecciones SPI y comprobar que la pantalla y otros periféricos dejan libres BCM 22 y 23. Verificar las salidas durante arranque, liberación de GPIO tras confirmar C, reinicio y pérdida de energía. Definir despresurización y protecciones independientes, incluido el comportamiento ante fallo de sensor, timeout y watchdog.
- Definir escala y calibración de presión, límites y secuencias por modelo. Registrar los datos del ensayo físico en perfiles propios y versionados.

## Integración en el repositorio

El [ciclo experimental](README.md#ciclo-automático-experimental-con-p1) usa
`scripts/run_bench_v1.py` con GPIO Zero y SPI0/CE0, sin P0 ni venteo común.
Comparte un bloqueo exclusivo de SPI con el registrador pasivo del proyecto.
La orden de cierre no tiene realimentación de posición. El temporizador
del proceso no cubre un bloqueo del sistema operativo ni una pérdida de energía.

El registrador independiente `scripts/record_pressure.py` usa la configuración
de prueba de un sensor y guarda las lecturas en CSV para analizar el banco.

El controlador de aplicación recibe la fuente de muestras por constructor y el arranque habitual usa el simulador. Los futuros adaptadores GPIO y SPI se integrarán detrás del controlador, con el mapa de pines aprobado en una configuración revisada junto con el esquema. Las operaciones bloqueantes se ejecutarán en un worker y publicarán resultados mediante señales. El flujo físico requiere un ciclo de vida explícito para inicio, muestreo, fallo y cancelación antes de conectarlo a la GUI.

Orden de trabajo en banco tras aprobar los esquemas y autorizar el control físico: comprobar el sensor y sus lecturas, verificar salidas con cargas de prueba, validar cada actuador y finalmente validar el ciclo neumático y la respuesta ante fallos. La aplicación distribuida ejecuta la simulación con `python -m leak_tester`.
