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

La tabla recoge los GPIO del montaje probado para V1 a V4 y el motor.

| Canal | Entrada (pin) | Salida (pin) | Carga | GPIO BCM | Pin físico Pi |
| --- | --- | --- | --- | ---: | ---: |
| 1 | I1 (1) | O1 (18) | Válvula 1 | 2 | 3 |
| 2 | I2 (2) | O2 (17) | Válvula 2 | 3 | 5 |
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

## Datos necesarios antes de integrar el control físico

En el montaje actual, la carga se despresuriza al desconectarla manualmente. La quinta válvula queda en reserva. Se evalúa agregar una bomba de vacío para automatizar la despresurización o realizar ciclos con presión negativa.

- Confirmar que el motor usa el canal I5/O5 y el tipo normalmente abierto o cerrado de cada válvula.
- Medir corriente de arranque, régimen y bloqueo del motor y corriente de las bobinas. Si se ensaya con 5 V, medir la tensión en cada carga con el driver y comprobar arranque, accionamiento y temperatura. Dimensionar fuente, cableado, desacoplo y protecciones con esos resultados.
- Completar selecciones SPI y verificar el comportamiento de las salidas durante arranque, reinicio y pérdida de energía, en particular V1 y V2 en BCM 2 y 3 por sus resistencias pull-up de I²C. Definir despresurización y protecciones independientes, incluido el comportamiento ante fallo de sensor, timeout y watchdog.
- Definir escala y calibración de presión, límites y secuencias por modelo. Registrar los datos del ensayo físico en perfiles propios y versionados.

## Integración en el repositorio

El registrador independiente `scripts/record_pressure.py` usa la configuración
de prueba de un sensor y guarda las lecturas en CSV para analizar el banco.

El controlador de aplicación recibe la fuente de muestras por constructor y el arranque habitual usa el simulador. Los futuros adaptadores GPIO y SPI se integrarán detrás del controlador, con el mapa de pines aprobado en una configuración revisada junto con el esquema. Las operaciones bloqueantes se ejecutarán en un worker y publicarán resultados mediante señales. El flujo físico requiere un ciclo de vida explícito para inicio, muestreo, fallo y cancelación antes de conectarlo a la GUI.

Orden de trabajo en banco tras aprobar los esquemas y autorizar el control físico: comprobar el sensor y sus lecturas, verificar salidas con cargas de prueba, validar cada actuador y finalmente validar el ciclo neumático y la respuesta ante fallos. La aplicación distribuida ejecuta la simulación con `python -m leak_tester`.
