# Probador de fugas

Interfaz táctil en español para ensayos simulados de Sondas, Sensores y Equipos.
La aplicación funciona localmente y la cabecera muestra **SIMULACIÓN** en todo
el recorrido. Los resultados demo son ilustrativos y quedan en memoria.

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
**Rechazado** o **Error**. Para cargar el lote, escaneá el código en Preparación
con un lector configurado como teclado (HID). Si el lector envía Enter al final,
el código queda seleccionado para poder reemplazarlo con otro escaneo.
Para corregirlo también podés tocar **Borrar lote** y volver a escanear.
El campo es opcional y el ensayo comienza al tocar **Iniciar ensayo**. Para ver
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
quedan pendientes de comprobar en el equipo. La demo no está validada para
liberación de productos ni uso clínico.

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
detecta el umbral, sigue registrando hasta Ctrl+C. No aporta protección
contra sobrepresión.

### Simulación del banco con V1 y P1

```sh
python3 scripts/bench_v1.py simulacion-v1.csv
```

Usa solo la biblioteca estándar. El controlador virtual abre V1 y espera
20 ms para encender la bomba. Desde el encendido mide cada 10 ms. A los
100 ms de bombeo empieza a reunir tres muestras para la mediana móvil.
El primer corte posible por objetivo (35 cmH₂O) ocurre a los 120 ms de bombeo.
El límite instantáneo de 60 cmH₂O tiene prioridad incluso en la primera
lectura. El tiempo máximo virtual es de 5 s. Al alcanzar el objetivo,
simula apagar la bomba y cerrar V1.
El CSV nuevo incluye los eventos y
2001 muestras ficticias desde el cierre hasta los 20 s inclusive, cada 10 ms
de reloj virtual. No accede a GPIO ni SPI y no requiere P0 ni V5.

### Identificación de planta

`scripts/identify_plant.py` ofrece tres modos excluyentes. Solo
`--experimental` acciona GPIO. En simulación genera una
curva ficticia con 20 ms desde V1 hasta la bomba, un pulso de hasta 3 s
sin control por objetivo, corte virtual a partir de 110 cmH₂O y 20 s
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

## Ensayos experimentales supervisados

**Cambio de cableado para ambos modos físicos.** Con la Raspberry Pi y los
actuadores sin alimentación, mover V1 del pin físico 3 al 15 (BCM 22) y
V2 del 5 al 16 (BCM 23). Mantener los canales I1 e I2 del driver.
Verificar las salidas con la fuente de actuadores desconectada, también
al arrancar y después de confirmar C. Ver el [mapa completo](HARDWARE.md).

Esta categoría incluye el registro pasivo de P1, el ciclo con V1 y la
identificación de planta. No requiere un protocolo de producción.
Los CSV experimentales se usan para estudiar el comportamiento
del montaje. No acreditan la conformidad de un producto. La simulación con
reloj virtual genera datos ficticios y se mantiene separada.

### Escalón físico de identificación

El modo `--experimental` de `scripts/identify_plant.py` usa las conexiones,
dependencias y confirmaciones del ciclo con P1. Exclusivo para banco sin
paciente. Ambos modos físicos usan la misma secuencia de preparación,
inicio y cierre (`P`, `I`, `C`). La verificación de la protección se
confirma en la preparación. El banco descrito en
[HARDWARE.md](HARDWARE.md#banco-supervisado-con-p1) aún no cuenta con esa
protección. La confirmación es manual y no verifica el circuito.

La identificación conserva las comprobaciones de presión residual previas
al arranque. Espera al menos 20 ms desde la orden de abrir V1. Aplica un
único pulso de bomba de hasta 3 s nominales, sin corte por objetivo ni filtro
de control. El umbral de fallo sobre P1 instantánea es 110 cmH₂O. No es una
presión objetivo ni garantiza un máximo físico. Se registra P1 cada 10 ms
nominales. Al terminar por tiempo se ordena apagar la bomba, cerrar V1
y registrar 20 s más. Un fallo o cancelación interrumpe la medición, intenta
apagar la bomba y abrir V1–V4, y guarda el registro parcial.

El CSV físico identifica el modo en `mode` (`ESCALON_P1` o `CICLO_P1`).
Usar las marcas de las órdenes de encendido y apagado para calcular la
duración observada. `stop_reason` indica la causa del corte de la bomba.
Comprobar también la última fila por si ocurrió un fallo posterior.
En el escalón `median3_cmh2o` queda vacía. La presión instantánea y los
conteos crudos se conservan.

### Ciclo automático experimental con P1

En el [montaje de la FA0520E](HARDWARE.md#banco-supervisado-con-p1), el puerto
metálico está tapado. Verificar la estanqueidad de esa conexión y la retención
de la rama. El script no verifica la posición de V1.

Solo para el [banco con P1](HARDWARE.md#banco-supervisado-con-p1) y con supervisión
presencial. Acciona salidas reales. La GUI sigue en simulación. En Raspberry Pi OS
se necesita SPI0 habilitado, acceso a GPIO y SPI, y los paquetes de Python
`gpiozero` y `spidev` (paquetes del sistema `python3-gpiozero` y `python3-spidev`).
Verificar en destino la protección independiente, el estado de arranque y el
comportamiento ante fallos antes de presurizar. P1 no detecta presión aguas
arriba de V1 cerrada. El corte manual no garantiza la descarga.

```sh
python3 scripts/run_bench_v1.py --experimental ensayo01.csv
```

Las confirmaciones aceptan mayúsculas y minúsculas. Pulsar Enter después de cada letra.

1. Con `P` se confirma que la alimentación de actuadores está cortada y que
   se verificaron la protección independiente y la respuesta ante fallos.
   Si falta una comprobación, Enter cancela antes de reservar GPIO. Al confirmar, el script
   reserva SPI0/CE0, configura las salidas inactivas y lee P1. Usar un CSV nuevo.
2. Verificar P1, el estado de las ramas y el corte independiente. Solo con el
   banco listo y alimentado, escribir `I` para iniciar. Se ejecuta un único ciclo.
3. Se ordena abrir V1. Tras la espera y los controles previos, se enciende
   la bomba. Cuando la mediana de las tres últimas lecturas de llenado
   alcanza 35 cmH₂O, se ordena apagar la bomba y
   cerrar V1. El registro posterior dura al menos 20 s. Ctrl+C solicita cancelar.
   Ante cancelación o fallo del ciclo (incluidos 5 s de llenado, P1 inválida o
   P1 ≥ 60 cmH₂O), se intenta apagar la bomba y abrir V1–V4. Esto comunica
   las ramas y puede transferir presión entre cargas.
4. Al finalizar o interrumpir, cortar alimentación de actuadores y escribir
   `C` para confirmar el corte antes de liberar GPIO. Verificar presión residual por separado.
   Mantener la terminal abierta durante todo el proceso.

Pruebas de escritorio con dispositivos ficticios:
`python -m pytest -q tests/test_bench_v1.py`.

El controlador comprueba P1 durante el llenado y los 20 s tras la orden de
cierre. El CSV distingue el tiempo total y el transcurrido desde esa orden.

- El ciclo usa un período nominal de 10 ms, compensando el tiempo de lectura.
  La bomba espera al menos 20 ms desde el fin de la orden de abrir V1.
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
  sin confirmar el arranque mecánico. Durante los primeros 100 ms se registra
  P1 sin incorporar esas muestras a la mediana de control. A partir de 100 ms
  se reúnen tres muestras. El primer valor de `median3_cmh2o` aparece hacia
  los 120 ms. El temporizador de 5 s incluye la espera inicial de bombeo.
  El umbral instantáneo de 60 cmH₂O se verifica en cada lectura y supera el
  rango de trabajo informado de la sonda. No garantiza un máximo físico.

Acumula las muestras en memoria hasta terminar o capturar una excepción,
por lo que una pérdida de energía puede impedir guardar los datos.
El temporizador de software de 5 s depende del proceso y del sistema operativo.
Quedan pendientes la protección independiente y la validación del estado seguro.
