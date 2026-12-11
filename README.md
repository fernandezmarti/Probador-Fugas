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
