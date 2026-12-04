# Decisiones y preguntas abiertas

- Pantalla confirmada de 800 × 480.
- Los tres perfiles comparten un protocolo ilustrativo. Las lecturas usan unidades arbitrarias (u.a.). 
- Preparación ofrece escenarios deterministas y un identificador opcional generado por toque. El resultado actual vive en memoria. Historial y Configuración quedan pendientes.
- En destino falta verificar versión, arquitectura y escala de Raspberry Pi OS, disponibilidad de PyQt5 y funcionamiento offline en pantalla táctil.
- Para una fase física quedan por definir topología neumática y eléctrica, tipos de válvula, sensores, GPIO, unidades, límites, secuencias, protecciones independientes, watchdog y estado seguro ante fallos y pérdida de energía.
- El diseño físico prevé una bomba y cinco válvulas accionadas con relés.
- Falta definir cuándo aplica el control PROBE-001. En simulación se presenta en todos los ensayos de Sondas.
- Quedan por definir formatos y flujos de lectura NFC o códigos de barras.
