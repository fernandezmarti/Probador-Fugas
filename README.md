# Probador de fugas

Interfaz táctil en español para Sondas, Sensores y Equipos. En Raspberry Pi,
BA-A-SEMI, BA-006-SEMI y BA-012-SEMI usan **BANCO REAL**. El resto de los modelos usan
**SIMULACIÓN**. En escritorio todos los modelos se simulan por defecto.

## Escritorio

Con Python 3.9 o posterior, desde la raíz del repositorio:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m leak_tester --window --size 1024x600
python -m leak_tester --fullscreen
```

En Windows, activar con `.venv\Scripts\activate` y usar `python` para crear
el entorno si `python3` no está disponible. Una vez instaladas las
dependencias, la GUI funciona sin conexión.

## Ensayos demo

Elegí una familia y, en Preparación, el escenario **Aprobado**,
**Rechazado** o **Error**. El escaneo es opcional en simulación y banco. Para asociar
un lote a una prueba, escaneá el Data Matrix en Preparación con un lector en modo teclado (HID)
configurado para enviar un Enter final. El GM65 puede enviar
`01077309080212981026-0931126121817291218` sin paréntesis. En ese formato
se espera el orden 01, 10, 11, 17 y se muestra **26-093**.
También se admiten campos con paréntesis. En simulación podés
escribir `(01)00123(10)L007(21)009` y pulsar Enter. Solo verás el lote L007.
Se exige un único campo (10) y todos los valores deben tener contenido.
Si hay un error, volvé a escanear o tocá **Borrar lote** para continuar sin código.
Cada prueba empieza sin datos de la anterior.
El ensayo comienza al tocar **Iniciar ensayo**. Para ver
el resultado **Cancelado**, iniciá cualquier escenario y tocá **Cancelar ensayo**. Las mediciones simuladas se muestran en cmH₂O. Historial y
Configuración aparecen como funciones pendientes.

En Sondas y Sensores, la prueba de fugas y la inspección Point & Call comienzan juntos.
Respondé cada control con **Conforme** o **No conforme**.
La anomalía queda registrada y permite continuar al control siguiente. El
resultado de la prueba de fugas se conserva por separado y una anomalía impide la
aprobación global. Si la prueba de fugas termina primero, podés completar o cancelar
la inspección pendiente. Las respuestas parciales quedan en memoria de sesión.

## Controles e imágenes de demostración

Editá el Markdown del producto y regenerá el JSON que usa la aplicación:

```sh
PYTHONPATH=src python scripts/export_visual_checks.py docs/PROBE_VISUAL_CHECKS.md src/leak_tester/assets/checks/probes.json
PYTHONPATH=src python scripts/export_visual_checks.py --product sensors docs/SENSOR_VISUAL_CHECKS.md src/leak_tester/assets/checks/sensors.json
```

El exportador conserva el orden del Markdown y valida los IDs, la versión y
las referencias de imagen. Los títulos admiten hasta 60 caracteres y la
instrucción y el criterio hasta 100 cada uno. El campo de criterio separado es
opcional si la instrucción ya incluye la condición a verificar. Usá un nombre de archivo simple
con extensión para cada imagen.

Para las tarjetas, colocá `probes.png`, `sensors.png` y `equipment.png` en
`src/leak_tester/assets/products/`. Las imágenes de controles de Sondas van en
`src/leak_tester/assets/checks/probes/` y las de Sensores en
`src/leak_tester/assets/checks/sensors/`. Cuando una imagen falta o es inválida,
la interfaz muestra un placeholder del mismo tamaño.

## Pruebas

```sh
python -m pytest -q
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

Para ejecutar solo las pruebas de dominio y simulador sin dependencias:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p test_trial.py -v
```

Las pruebas offscreen verifican el comportamiento de la interfaz. La revisión
visual comprueba las cuatro pantallas y sus controles a 1024 × 600.

## Raspberry Pi 3 Model B

El [documento de hardware](HARDWARE.md) reúne el pinout de referencia y las
definiciones pendientes para integrar el control físico.

Verificar en destino la versión y arquitectura de Raspberry Pi OS
(`cat /etc/os-release`, `dpkg --print-architecture`), la versión de Python
y la disponibilidad de `python3-pyqt5` y `python3-setuptools` en el sistema.
Para evitar compilar PyQt5 en la Pi, usar los paquetes de la distribución.
Si están disponibles, instalar esos paquetes y `python3-venv` antes de crear
el entorno. Confirmar setuptools 64 o posterior para la instalación editable.

```sh
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install --no-build-isolation --no-deps -e .
python -m leak_tester --fullscreen
```

La ejecución en la Pi, la escala efectiva y la interacción táctil
quedan pendientes de comprobar en el equipo.

### Interfaz del banco experimental

Con la instalación editable anterior, SPI0 habilitado y acceso a GPIO,
instalar también los paquetes del sistema `python3-gpiozero` y `python3-spidev`.
Desde la raíz del repositorio con el entorno activo, ejecutar

```sh
PYTHONPATH=src python3 -m leak_tester --fullscreen
```

La aplicación reconoce la Raspberry Pi por `/proc/device-tree/model`.
`--simulate` fuerza simulación en toda la interfaz. Se conserva `--bench`
para habilitar explícitamente los mismos tres modelos en Linux.
Abrir la interfaz no inicia el motor. En Sondas, elegir BA-A-SEMI
(Fr8, 85 % PWM), BA-006-SEMI (Fr6, 45 % PWM) o BA-012-SEMI (Fr12, 75 % PWM). En
Preparación, verificar la cabecera **BANCO REAL** y
ajustar el inicio de la segunda media desde el cierre de V1.
Los botones permiten variar el valor en 1 s o 0,05 s. El valor inicial
es 15 s y el mínimo 1,05 s. Se conserva al repetir el mismo ensayo.

**Iniciar ensayo físico** ejecuta el modo `--probe` sin pedir confirmaciones
en consola. El banco descrito no tiene P0 ni venteo común y este modo no
tiene corte fijo por sobrepresión. La interfaz permite solicitar cancelación
y espera el fin del proceso antes de admitir otro ensayo.

La inspección visual sigue siendo demo e independiente de la medición.
La pantalla final muestra ambas medias y la caída en cmH₂O, sin dictamen de
aceptación. El CSV se guarda en `~/pruebas fugas/` con modelo, fecha, hora
e identificador de sesión. El lote solo se muestra hasta salir del resultado. Las respuestas visuales quedan en memoria.

Tras una medición física completa, responder **¿Fugó?** según la observación
del operador. La respuesta se guarda en la columna `leak_observed` de la
última fila de registro, junto con `comparison_s`, `initial_mean_cmh2o`,
`final_mean_cmh2o` y `drop_cmh2o`. Usar `1` para fuga observada y `0` para
ausencia de fuga. **Sin etiqueta** deja el campo vacío. Si falla el guardado,
se puede reintentar antes de salir del resultado.

Para estudiar umbrales, seleccionar solo filas con `leak_observed` igual a
`0` o `1` y agrupar por `probe` y `comparison_s`. Los CSV anteriores sin esa
columna, los registros incompletos y las respuestas omitidas quedan fuera.

## Registrador de presión de banco

En la Pi, con SPI habilitado y `spidev` disponible en el Python que ejecuta
el script, conectar el sensor de prueba a SPI0/CE0 según `HARDWARE.md` y ejecutar:

```sh
python3 scripts/record_pressure.py ensayo-puerto-1.csv
```

El registrador crea un CSV nuevo con tiempo transcurrido en segundos, presión
en cmH₂O, conteo crudo y estado. Si el estado es distinto de cero, guarda los
datos crudos y deja vacía la presión. Detener con Ctrl+C. Si el archivo ya
existe, elegir otro nombre. El script usa la escala del ensayo de banco
documentada en `HARDWARE.md`, pendiente de contrastar con la ficha del sensor.

Para registrar P1 en SPI0/CE0 sin controlar la bomba ni V1:

```sh
python3 scripts/record_pressure.py --v1-passive p1.csv
```

Guarda también el llenado. La primera lectura de estado cero de al menos
35 cmH₂O inicia la ventana. El archivo incluye la primera lectura a los 20 s
o después. El registrador desconoce el instante de cierre de V1. Si no se
detecta el umbral, sigue registrando hasta Ctrl+C.

### Simulación del banco con V1 y P1

```sh
python3 scripts/bench_v1.py simulacion-v1.csv
```

Usa solo la biblioteca estándar. El controlador virtual abre V1 y espera
20 ms para encender la bomba. Cuenta desde la primera lectura, cada 10 ms.
Con seis lecturas consecutivas ≥ 35 cmH₂O, el primer corte posible ocurre
unos 50 ms después de la primera lectura.
El límite instantáneo de 80 cmH₂O tiene prioridad incluso en la primera
lectura. El tiempo máximo virtual es de 8 s. Al alcanzar el objetivo,
simula apagar la bomba y cerrar V1.
El CSV nuevo incluye los eventos y
2001 muestras ficticias desde el cierre hasta los 20 s inclusive, cada 10 ms
de reloj virtual. No accede a GPIO ni SPI y no requiere P0 ni V5.

### Identificación de planta

`scripts/identify_plant.py` ofrece tres modos excluyentes. Solo
`--experimental` acciona GPIO. En simulación genera una
curva ficticia con 20 ms desde V1 hasta la bomba, un pulso de hasta 10 s
sin control por objetivo, corte virtual a partir de 160 cmH₂O y 20 s
de registro posterior. El CSV identifica la causa en `stop_reason`.
La curva sirve para probar la lógica y no caracteriza la sonda.

```sh
python3 scripts/identify_plant.py --simulate normal escalon.csv
python3 scripts/identify_plant.py --simulate sobrepresion pico.csv
python3 -m pytest -q tests/test_identify_plant.py
```

En Raspberry Pi con SPI0/CE0 y `spidev`, el modo de lectura pasiva registra
P1 cada 10 ms nominales en un archivo nuevo hasta Ctrl+C. Conserva los
conteos y el estado del sensor. No mide el instante de encendido ni aplica
cortes físicos por tiempo o presión.

```sh
python3 scripts/identify_plant.py --passive p1-pasivo.csv
```

## Ensayos experimentales

**Cableado de ambos modos físicos.** V1 usa el pin físico 15 (BCM 22) y
V2 el 16 (BCM 23), con los canales I1 e I2 del driver.
Ver el [mapa completo](HARDWARE.md).

Esta categoría incluye el registro pasivo de P1, el ciclo con V1 y la
identificación de planta. No requiere un protocolo de producción.
Los CSV experimentales se usan para estudiar el comportamiento
del montaje. La simulación con reloj virtual genera datos ficticios.

### Escalón físico de identificación

El modo `--experimental` de `scripts/identify_plant.py` usa las conexiones,
dependencias y controlador del ciclo con P1. Solo la variante con objetivo
(`--controlled`) pide confirmaciones `P`, `I` y `C`.

`python3 scripts/identify_plant.py --experimental planta.csv`

Antes de preparar el banco, ingresar el PWM (mayor que 0 y hasta 100 %)
y el corte instantáneo de P1 (mayor que 0 y hasta 160 cmH₂O). Ambos valores
son obligatorios y admiten coma o punto decimal. El CSV los guarda en
`pump_pwm_percent` y `peak_cmh2o`. Al 100 % la alimentación es continua.
Para porcentajes inferiores se solicita PWM a 100 Hz. El escalón arranca
automáticamente tras ingresar ambos valores y superar los controles previos.
Al terminar o interrumpirse se liberan los GPIO sin esperar confirmación.

La identificación conserva las comprobaciones de presión residual previas
al arranque. Espera al menos 20 ms desde la orden de abrir V1. Aplica un
único pulso de bomba de hasta 10 s nominales, sin corte por objetivo ni filtro
de control. Si P1 alcanza o supera el corte ingresado se interrumpe el ensayo.
Se registra P1 cada 10 ms nominales. Al terminar por tiempo se ordena apagar la bomba, cerrar V1
y registrar 20 s más. Un fallo o cancelación interrumpe la medición, intenta
apagar la bomba y abrir V1–V4, y guarda el registro parcial.

El CSV físico identifica el modo en `mode` (`ESCALON_P1` o `CICLO_P1`).
Usar las marcas de las órdenes de encendido y apagado para calcular la
duración observada. `stop_reason` indica la causa del corte de la bomba.
Comprobar también la última fila por si ocurrió un fallo posterior.
En el escalón `median3_cmh2o` queda vacía. La presión instantánea y los
conteos crudos se conservan.

### Planta con objetivo configurable para sondas

`python3 scripts/identify_plant.py --experimental --controlled planta.csv`

Antes de reservar GPIO pide objetivo, límite instantáneo absoluto y cantidad de lecturas
consecutivas. Enter acepta 35 cmH₂O, 60 cmH₂O y 6 respectivamente. Admite coma
o punto decimal. El objetivo debe ser positivo, como máximo 35 y menor que el
límite, que admite hasta 60. La cantidad debe ser un entero positivo.

El contador empieza al encender la bomba y se reinicia por debajo del objetivo.
Si se agotan los 3 s sin alcanzarlo se aplica la respuesta de fallo.
El CSV identifica este modo como `PLANTA_CONTROLADA_P1` y guarda
`target_cmh2o`, `peak_cmh2o` y `required_samples`. Sin `--controlled` se
mantiene el escalón original.

### Ciclo automático experimental con P1

El script acciona las salidas del [banco con P1](HARDWARE.md#banco-con-p1).
En Raspberry Pi OS
se necesita SPI0 habilitado, acceso a GPIO y SPI, y los paquetes de Python
`gpiozero` y `spidev` (paquetes del sistema `python3-gpiozero` y `python3-spidev`).

#### Sondas con referencia inicial de P1

Elegir un solo comando y un CSV nuevo. El ciclo inicia automáticamente
tras ingresar el tiempo de comparación y comprobar P1. El PWM depende de la sonda.

```sh
python3 scripts/run_bench_v1.py --experimental --probe fr6 fr6.csv
python3 scripts/run_bench_v1.py --experimental --probe fr8 fr8.csv
python3 scripts/run_bench_v1.py --experimental --probe fr12 fr12.csv
```

| Sonda | PWM | Incremento para cerrar V1 |
|---|---:|---:|
| Fr6 | 45 % | 40 cmH₂O |
| Fr8 | 85 % | 40 cmH₂O |
| Fr12 | 75 % | 35 cmH₂O |

El modo `RELATIVO_P1` calcula una sola
media con las lecturas desde el encendido hasta antes de 100 ms. Desde
los 100 ms exige tres muestras consecutivas estrictamente superiores a
esa media más el incremento del perfil. Una lectura igual o inferior reinicia la cuenta.
Se apaga la bomba, se cierra V1 y se registra P1 durante al menos 20 s.

El tiempo ingresado indica el inicio de la segunda media, en segundos desde
el cierre de V1. Enter selecciona 15 s. El mínimo es 1,05 s para evitar que
las ventanas se superpongan. Se admite coma o punto decimal.

- La primera media usa P1 desde 0,050 s hasta antes de 1,050 s.
- La segunda usa un segundo desde el tiempo elegido. Si supera el intervalo
  de registro habitual, el programa prolonga el registro hasta completarla.
- La caída es la media inicial menos la final, en cmH₂O. Un resultado
  negativo indica un aumento de presión.

El CSV guarda el tiempo elegido en `comparison_s`. La última fila de registro
del ciclo completo incluye `initial_mean_cmh2o`, `final_mean_cmh2o`,
`drop_cmh2o`, `initial_samples` y `final_samples`. La consola muestra
ambas medias y la diferencia. Queda pendiente definir la caída admisible.

Este modo no aplica los umbrales fijos de 35 y 80 cmH₂O ni admite `--pauses`.
No hay corte independiente por presión en este modo. Conserva los 8 s de
llenado y la validación de P1. Si falta la referencia o el objetivo es
inalcanzable dentro del rango configurado de P1, interrumpe el ciclo.
El CSV incluye `probe`, `baseline_cmh2o`, `baseline_samples`, `target_cmh2o`
y `consecutive_samples`. La causa de corte normal es `objetivo_relativo`.

#### Ciclo con objetivo fijo y PWM manual

```sh
python3 scripts/run_bench_v1.py --experimental ensayo01.csv
```

El comando usa `--product sondas` por defecto. Las opciones `sensores` y
`equipos` se rechazan antes de reservar GPIO o SPI hasta definir sus perfiles.

En una terminal presencial, ingresar el porcentaje de PWM de la bomba.
Se admite un número mayor que 0 y hasta 100, con punto o coma decimal.
Enter sin valor cancela con error. **Tras ingresar el porcentaje, el ensayo
físico comienza automáticamente** si pasan los controles previos.
Con 100 se usa salida digital continua. Con valores menores se pide PWM a
100 Hz en BCM 27 mediante GPIO Zero. El backend debe admitir PWM.
El porcentaje indica ciclo útil, no caudal medido.

1. Tras ingresar los parámetros se reserva SPI0/CE0, se configuran las salidas
   inactivas y se lee P1 automáticamente. El CSV debe ser nuevo.
2. Si la lectura inicial es válida y está por debajo del objetivo, el ciclo comienza automáticamente.
3. Se ordena abrir V1. Tras la espera y los controles previos, se enciende
   la bomba. Desde la primera muestra, cada lectura de P1 ≥ 35 cmH₂O
   suma una al contador. Una inferior lo reinicia. Al llegar a seis
   consecutivas se ordena apagar la bomba y
   cerrar V1. El registro posterior dura al menos 20 s. Ctrl+C solicita cancelar.
   Ante cancelación o fallo del ciclo (incluidos 8 s de llenado, P1 inválida o
   P1 ≥ 80 cmH₂O), se intenta apagar la bomba y abrir V1–V4.
4. Al terminar, incluso tras un fallo o cancelación, el script libera GPIO
   sin esperar el corte de alimentación. Las órdenes de apertura de V1–V4
   no se mantienen por software tras liberar los pines.

#### Llenado con pausas opcionales

`python3 scripts/run_bench_v1.py --experimental --pauses ensayo.csv`

Después del PWM, ingresar un umbral opcional de pausa instantánea en cmH₂O
(desde 35 inclusive hasta 80 exclusivo, Enter lo desactiva). Una sola lectura
que alcance ese valor durante el bombeo interrumpe el pulso y pasa al reposo.
El CSV registra `pause_trigger_cmh2o` y la orden `pausar_bomba_por_pico`.
Si la muestra ya alcanza 80 cmH₂O, prevalece el fallo y no hay reintento.

Luego ingresar duración máxima del pulso en ms (mínimo 10),
espera positiva en ms y objetivo en reposo en cmH₂O (mayor que 0 y hasta 35).
El pulso termina al cumplir su duración o al reunir seis lecturas ≥ 35 cmH₂O,
lo que ocurra primero. En cada pausa se apaga la bomba y se cierra V1.
La espera comienza al finalizar la orden de cierre. V2–V4 siguen cerradas.

El CSV usa el modo `PAUSAS_P1`. Cada `pausar_bomba` inicia una espera
(`pausa`) seguida de medición (`reposo`). Seis muestras seguidas ≥ objetivo
de reposo terminan el llenado. Seis inferiores permiten otro pulso si queda
tiempo. Antes de cada nuevo pulso se abre V1 y se comprueba P1 durante
al menos 20 ms (o la espera mayor de `--opening-ms`, fase `reapertura`).
Con lecturas alternantes la bomba permanece apagada. Se conserva
el límite instantáneo de 80 cmH₂O y los 8 s incluyen pausas y reaperturas.
Al confirmar el objetivo se mantiene V1 cerrada y se registran otros 20 s.
`since_close_s` se refiere al último cierre de V1.

`pulse_ms`, `settle_ms` y `rest_target_cmh2o` guardan la configuración.
`since_pump_on_s` se reinicia con cada pulso. P1 por sí sola no determina el volumen del globo.

Pruebas de escritorio con dispositivos ficticios:
`python -m pytest -q tests/test_bench_v1.py`.

El controlador comprueba P1 durante el llenado y los 20 s tras la orden de
cierre. El CSV distingue el tiempo total y el transcurrido desde esa orden.

- El ciclo usa un período nominal de 10 ms, compensando el tiempo de lectura.
  El CSV guarda la consigna de llenado en `pump_pwm_percent` y la frecuencia
  solicitada en `pump_pwm_hz` (vacía para salida continua), incluso en las
  filas de registro posterior con la bomba apagada.
  El controlador físico comprueba P1 durante al menos 20 ms tras abrir V1.
  Antes de encender la bomba espera hasta completar 10 ms desde la última
  lectura de apertura (unos 30 ms desde V1 con los ajustes predeterminados).
  También espacia las lecturas al pasar a pausa o registro. Los errores de
  P1 indican la fase, el estado (`status`) y el conteo crudo (`raw`).
  Con `--opening-ms` se puede ampliar la espera. Durante ese intervalo se
  comprueba P1 sin alimentar la ventana de control. Una lectura de 35 cmH₂O
  o más antes del arranque impide encender la bomba.
  Los 20 ms no representan una especificación mecánica de V1.
- `--retry-stale` permite dos reintentos espaciados 20 ms solo en las etapas
  inicial y de apertura del ciclo. Usarlo únicamente tras confirmar que el
  estado 2 de P1 significa dato repetido. Por defecto todo estado inválido
  interrumpe el ciclo. El llenado y el registro conservan ese comportamiento.
- Las filas `orden` registran la llamada GPIO en `command`, con inicio y fin
  relativos al ciclo en `elapsed_s` y `command_end_s`. Una orden puede fallar.
  Filtrar por fase para analizar únicamente las muestras.
- `pressure_cmh2o` conserva la lectura instantánea. `median5_cmh2o` usa cinco
  muestras válidas consecutivas de cada fase y queda vacía hasta reunirlas.
  `since_pump_on_s` mide segundos desde el retorno de la orden de encendido,
  sin confirmar el arranque mecánico. `product` identifica el perfil y
  `consecutive_samples` registra el contador de llenado en cada lectura válida
  por debajo del límite de fallo. Ambos quedan vacíos en el escalón.
  Las medianas de tres y cinco muestras se conservan para análisis.
  El programa compara cada lectura con el umbral de 80 cmH₂O.

Acumula las muestras en memoria hasta terminar o capturar una excepción,
por lo que una pérdida de energía puede impedir guardar los datos.
El temporizador de software de 8 s depende del proceso y del sistema operativo.
