# Decisiones técnicas

- El menú de Sondas identifica los modelos BA-A-SEMI, BA-006-SEMI y
  BA-012-SEMI. Los tres usan el mismo protocolo y la misma lista de controles
  de Sondas en simulación. El modelo se registra en la sesión demo.

- El Markdown de controles es la fuente editable. El JSON validado y
  empaquetado permite ejecutar la aplicación instalada sin el repositorio.
- En la demo, una anomalía cuenta como respuesta individual y permite
  continuar la inspección. El resultado visual queda como no conforme. Si
  la sesión termina normalmente con una anomalía, el resultado global es
  rechazado y conserva el resultado automático por separado.
- Una cancelación durante la inspección, después de finalizar el automático,
  conserva el resultado automático y marca la sesión como cancelada.
- La resolución de diseño y verificación es 1024 × 600. La escala efectiva y
  la interacción táctil se verificarán en la Raspberry Pi 3B.
- Para el futuro ensayo físico, los puertos se presurizan de a uno. La
  medición de cada puerto es individual e independiente de los demás.
- Para el control físico del motor de la bomba y las cinco válvulas se eligió
  el TBD62083APG. La conexión a las cargas y las protecciones se definirán en
  el esquema eléctrico.
- El sensor de presión 160MDSA3 se alimentará desde un pin de 3,3 V de la
  Raspberry Pi y se comunicará por SPI.
- El motor de la bomba y las cinco electroválvulas tienen una tensión
  nominal de 6 V.
- Se trasladan V1 y V2 de BCM 2 y 3 a BCM 22 y 23 para evitar las resistencias
  pull-up de I²C tras liberar GPIO. V1 a V4 usan BCM 22, 23, 4 y 17,
  respectivamente, a través de los canales 1 a 4 del TBD62083APG. Cada
  sensor de presión queda entre la válvula de su rama y la carga. El
  [mapa de hardware](../HARDWARE.md) registra el cableado.
- Se acuerda evaluar [P0 y V5 en el colector común](../HARDWARE.md#propuesta-de-supervisión-y-venteo-del-colector)
  para supervisar la salida de la bomba y descargar la presión residual.
  P1–P4 mantienen la medición individual. La propuesta queda pendiente de
  validación en banco y de aprobación de los esquemas y las protecciones.

## Ensayos experimentales supervisados

El banco con P1 pertenece a esta categoría de desarrollo. La clasificación
no añade requisitos de seguridad ni requiere un protocolo de producción.
Las mediciones sirven para caracterizar el banco y evaluar el ciclo.
La habilitación física se evalúa por separado según [AGENTS.md](../AGENTS.md).

Por autorización del operador, el ciclo automático está disponible únicamente
desde el script experimental con confirmación presencial. La GUI conserva
el simulador. La disponibilidad del script no acredita la validación del banco.

Para el ciclo experimental, el objetivo de llenado usa una mediana móvil
de tres muestras con período nominal de 10 ms. Se esperan como mínimo 20 ms
tras abrir V1. La ventana de control comienza vacía a los 100 ms de la orden
de encendido. Se conservan todas las lecturas y la mediana de cinco para
análisis. Los controles previos y el umbral de fallo de 60 cmH₂O usan P1
instantánea. La espera afecta únicamente al objetivo de llenado.
El temporizador de cinco segundos se arma antes de ordenar el
encendido. Los tiempos de las órdenes GPIO no confirman el movimiento físico.

La identificación de planta dispone de una entrada independiente en
`scripts/identify_plant.py`. En modo experimental reutiliza el controlador
de banco, su bloqueo de SPI, el registro de eventos y la respuesta a fallos.
Durante el pulso de identificación, la mediana no regula el llenado.
Se registran el modo y la causa de apagado para distinguir el escalón
de un ciclo por objetivo. La GUI permanece en simulación.

Los dos ciclos físicos comparten las confirmaciones P, I y C. La verificación
del banco queda en el paso P. El escalón no agrega una pregunta separada.
