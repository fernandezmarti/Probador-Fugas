# Arquitectura de la fase 1

La ventana usa un QStackedWidget con Inicio, Selección de modelo,
Preparación, Ejecución y Resultado. Los perfiles de config.py comparten las pantallas. La vista de
Ejecución presenta un control visual o un resumen de progreso, con una franja
de estado automático y cancelación comunes. ProductCard, AssetImage e
InspectionSlide se reutilizan mediante los perfiles y la lista de controles.
Un worker lee y decodifica las imágenes, y la interfaz conserva el placeholder
mientras recibe la imagen de la solicitud vigente. El estilo se aplica desde
theme.qss.

El controlador mantiene una sesión de ensayo. Un QTimer toma muestras
deterministas usando tiempo monotónico. El operador responde al control activo
por señal y cada respuesta se guarda con ID y fecha UTC. Una breve pausa,
según el intervalo de doble clic de Qt, protege los botones de respuesta al
cambiar de control. El temporizador del automático se detiene al emitir su
resultado y la sesión espera las respuestas restantes. Un error automático
o una cancelación finalizan la sesión y conservan las respuestas parciales.

El JSON empaquetado se regenera desde la fuente Markdown y se valida
antes de habilitar el inicio. Los resultados automáticos y visuales se
conservan en memoria con el identificador de sesión y la versión de la lista.
El lote opcional se captura en Preparación como texto de un lector en modo
teclado y se copia a la sesión al iniciar el ensayo.
Toda la ejecución usa mediciones, etapas y controles de demostración.

El controlador admite recibir un simulador por constructor para probar el
flujo con muestras controladas. El punto de entrada usa el simulador
determinista. La preparación de la integración física y el pinout de
referencia están en [HARDWARE.md](../HARDWARE.md).
