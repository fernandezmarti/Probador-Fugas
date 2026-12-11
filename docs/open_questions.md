# Decisiones y preguntas abiertas

El pinout de referencia y los datos que faltan para cerrar el esquema se
registran en [HARDWARE.md](../HARDWARE.md).

- Pantalla confirmada de 1024 × 600.
- Los tres perfiles comparten un protocolo ilustrativo. Las lecturas simuladas se muestran en cmH₂O.
- Preparación ofrece escenarios deterministas y un campo opcional de lote que se puede completar con un lector en modo teclado. El resultado actual vive en memoria. Historial y Configuración quedan pendientes.
- En destino falta verificar versión, arquitectura y escala de Raspberry Pi OS, disponibilidad de PyQt5 y funcionamiento offline en pantalla táctil.
- Para una fase física quedan por definir tipos de válvula, integración de los sensores, unidades, límites, secuencias, protecciones independientes, watchdog y estado seguro ante fallos y pérdida de energía.
- Confirmar el canal del TBD62083APG conectado al motor. La quinta válvula queda en reserva.
- La prueba de un 160MDSA3 usó SPI0 y CE0 sin MOSI. Definir en el esquema el pin de alimentación de 3,3 V y las líneas de selección para los cuatro sensores.
- Evaluar una alimentación de 5 V para el motor y las electroválvulas, ambos nominales de 6 V. Verificar con el TBD62083APG la tensión efectiva en las cargas, el arranque del motor, el accionamiento de las válvulas y la corriente durante el funcionamiento.
- Falta definir cuándo aplica el control PROBE-001. En simulación se presenta en todos los ensayos de Sondas.
- Quedan por definir formatos y flujos de lectura NFC o códigos de barras.

## Propuesta de ensayo físico por caída de presión

La propuesta contempla una bomba compartida y cuatro puertos, cada uno con una válvula y un sensor de presión. En todas las familias, los puertos que correspondan al modelo se presurizan de a uno y cada puerto se mide de forma independiente. Detectar la conexión automáticamente queda sujeto a viabilidad. Sensores usaría dos puertos y Equipos usaría dos, tres o cuatro según el modelo.

El ciclo propuesto por puerto consiste en presurizar hasta alcanzar una presión inicial de 30 a 35 cmH₂O, aislar el puerto, esperar la estabilización y medir la caída de presión durante una ventana definida. El puerto pasa si la caída se mantiene dentro del límite de aceptación, que queda por definir.

- Definir por modelo los puertos obligatorios, qué conecta cada uno y el orden de presurización. Acordar cómo verificar la conexión y qué hacer si falta un puerto requerido.
- Definir si la estabilización o la medición de un puerto ya aislado puede coincidir con el llenado del siguiente, o si se completa el ciclo de cada puerto antes de iniciar el siguiente.
- Confirmar en qué etapa se verifica el rango inicial de 30 a 35 cmH₂O. Definir el tiempo máximo de llenado, el tiempo de estabilización, la ventana de medición y la caída admisible. Establecer cómo distinguir un rechazo por fuga de un ensayo inválido por conexión, fallo de sensor o problema del banco.
- Comprobar la estanqueidad del banco con la válvula cerrada y el sensor del lado de la carga. Definir el rango, la resolución y la calibración requeridos.
- En el montaje actual, la carga se despresuriza al desconectarla. Para automatizar ese paso, comparar el venteo a la atmósfera con la opción de una bomba de vacío y definir si se requiere presión negativa. Definir qué ocurre al cancelar, ante un fallo o ante pérdida de energía. Aprobar los esquemas y las protecciones antes de implementar control físico.
