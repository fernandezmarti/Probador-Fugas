# Decisiones y preguntas abiertas

El pinout de referencia y los datos que faltan para cerrar el esquema se
registran en [HARDWARE.md](../HARDWARE.md).

- Pantalla confirmada de 1024 × 600.
- Los tres perfiles comparten un protocolo ilustrativo. Las lecturas simuladas se muestran en cmH₂O.
- Preparación ofrece escenarios deterministas y un campo opcional de lote que se puede completar con un lector en modo teclado. El resultado actual vive en memoria. Historial y Configuración quedan pendientes.
- En destino falta verificar versión, arquitectura y escala de Raspberry Pi OS, disponibilidad de PyQt5 y funcionamiento offline en pantalla táctil.
- Para una fase física quedan por definir tipos de válvula, integración de los sensores, unidades, límites, secuencias, protecciones independientes, watchdog y estado seguro ante fallos y pérdida de energía.
- Confirmar el canal del TBD62083APG conectado al motor BCM 27 y definir el canal y GPIO del futuro venteo común (V5 en el esquema, también mencionado como V0).
- Verificar la estanqueidad del tapón del puerto metálico de V1 y la retención de la rama con V1 sin alimentación. Medir el tiempo de apertura. Contrastar las oscilaciones de P1 durante el llenado con una referencia independiente y verificar la conexión de los puertos de presión del sensor.
- Identificar la familia completa de P1 además de la marca 160MDSA3 y verificar el significado del estado 2 y la frecuencia de actualización antes de habilitar reintentos.
- Para la sonda con globo, confirmar a qué presión corresponden los 15 ml y si son volumen de aire inyectado o volumen del globo. Contrastar P1 con una referencia junto al globo durante el llenado y tras el cierre para distinguir la caída de presión en la manguera de la respuesta elástica del globo.
- Antes de presurizar el [banco supervisado con P1](../HARDWARE.md#banco-supervisado-con-p1), validar la protección independiente ante salida bloqueada, el watchdog, la respuesta ante pérdida de energía y el efecto de comunicar las cuatro ramas. Verificar en la Pi las salidas al iniciar, esperar la confirmación del corte y liberar GPIO.
- La prueba de un 160MDSA3 usó SPI0 y CE0 sin MOSI. Definir en el esquema el pin de alimentación de 3,3 V y las líneas de selección para P1–P4 y, si usa SPI, P0.
- Evaluar una alimentación de 5 V para el motor y las electroválvulas, ambos nominales de 6 V. Verificar con el TBD62083APG la tensión efectiva en las cargas, el arranque del motor, el accionamiento de las válvulas y la corriente durante el funcionamiento.
- Falta definir cuándo aplica el control PROBE-001. En simulación se presenta en todos los ensayos de Sondas.
- Quedan por definir formatos y flujos de lectura NFC o códigos de barras.

## Propuesta de ensayo físico por caída de presión

La propuesta contempla una bomba compartida y cuatro puertos, cada uno con una válvula y un sensor de presión. En todas las familias, los puertos que correspondan al modelo se presurizan de a uno y cada puerto se mide de forma independiente. Detectar la conexión automáticamente queda sujeto a viabilidad. Sensores usaría dos puertos y Equipos usaría dos, tres o cuatro según el modelo.

El ciclo propuesto por puerto consiste en presurizar hasta alcanzar una presión inicial de 30 a 35 cmH₂O, aislar el puerto, esperar la estabilización y medir la caída de presión durante una ventana definida. Se eligió 35 cmH₂O como extremo superior del rango de ensayo para cuidar la carga probada. El puerto pasa si la caída se mantiene dentro del límite de aceptación, que queda por definir.

- Definir por modelo los puertos obligatorios, qué conecta cada uno y el orden de presurización. Acordar cómo verificar la conexión y qué hacer si falta un puerto requerido.
- Definir si la estabilización o la medición de un puerto ya aislado puede coincidir con el llenado del siguiente, o si se completa el ciclo de cada puerto antes de iniciar el siguiente.
- Confirmar en qué etapa se verifica el rango inicial de 30 a 35 cmH₂O. Definir el tiempo máximo de llenado, el tiempo de estabilización, la ventana de medición y la caída admisible. Establecer cómo distinguir un rechazo por fuga de un ensayo inválido por conexión, fallo de sensor o problema del banco.
- Comprobar la estanqueidad del banco con la válvula cerrada y el sensor del lado de la carga. Definir el rango, la resolución y la calibración requeridos.
- Ante un fallo se detiene el ensayo. Queda por definir la posición de cada válvula y el manejo de la presión residual al fallar, cancelar o perder energía. Aprobar los esquemas y las protecciones antes de implementar control físico.

## Supervisión y venteo del colector con P0 y V5

- **Selección de P0.** Contrastar la presión máxima de la bomba con salida bloqueada y la rapidez de subida con el rango, la sobrepresión admisible y la frecuencia de muestreo del 160MDSA3. Definir si es adecuado para P0.
- **Diagnóstico.** Validar cómo comparar P0 con el puerto durante el llenado. Definir límites, tiempos de respuesta y criterios para detener la bomba e invalidar el ensayo ante anomalías del banco. Evaluar una válvula mecánica de alivio independiente.
- **Venteo durante la medición.** Comprobar si descargar el colector evita que la presión residual enmascare una fuga. Cuantificar el riesgo de falso rechazo por fuga interna de V1–V4 hacia el colector venteado. Revisar la compatibilidad con el llenado del siguiente puerto.
- **Descarga y pérdida de energía.** Comparar V5 normalmente abierta y normalmente cerrada. Verificar qué cargas quedarían aisladas y cómo confirmar la descarga del colector y de cada puerto antes de desconectar o cambiar de producto.
- **Necesidad de vacío.** Medir los tiempos de descarga a la atmósfera con V5 y confirmar si algún producto requiere presión negativa antes de decidir sobre la bomba de vacío.
