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
Preparación recibe el Data Matrix en modo teclado y lo valida con Enter.
El formato compacto admite 01 (14 dígitos), 10 (lote), 11 y 17 (6 dígitos
cada uno), con prefijo ]d2 y separador GS después del lote opcionales.
Las demás secuencias requieren identificadores entre paréntesis.
El escaneo es opcional y vale para una sola prueba. Session.data_matrix.fields
conserva los pares en orden como texto durante el ensayo. La futura escritura
NFC deberá llamar a Session.release_scan() al confirmarse. Por ahora, al cerrar
el ensayo se descarta la lectura antes de agregarlo al historial, también si
se cancela o falla. Solo el lote sigue visible hasta salir del resultado.
El escritorio usa mediciones, etapas y controles de demostración por defecto.

El controlador admite recibir un simulador por constructor para probar el
flujo con muestras controladas. La integración física y el pinout de
referencia están en [HARDWARE.md](../HARDWARE.md).

## Banco físico experimental

En Raspberry Pi o con `--bench`, el controlador recibe un adaptador `Bench`.
`Controller.uses_bench` selecciona el origen por familia y modelo. La sesión
conserva esa decisión hasta finalizar, incluso al cancelar. El adaptador usa QProcess
para ejecutar `scripts/gui_probe.py` con el mismo intérprete, fuera del hilo
de Qt. La solicitud JSON incluye perfil, tiempo de comparación y ruta de
salida. El proceso utiliza el ciclo físico de `run_bench_v1.py`. Comunica
etapa, tiempo y P1 al cambiar de etapa y aproximadamente cada 100 ms.
El muestreo y el CSV permanecen a cargo del proceso de banco.

El resultado se obtiene del CSV al liberar las salidas. La sesión espera a
que terminen proceso e inspección antes de mostrar las medias. El estado de
medición completa no asigna conformidad. Cancelar solicita SIGTERM y cierra
el canal de entrada. El proceso comprueba el canal al adquirir muestras.
Cerrar la ventana durante el ciclo solicita cancelación y espera la salida.

Tras una medición completa, el controlador delega el guardado de la etiqueta
a `ObservationWriter` en otro hilo. Se valida la fila de resumen, se escribe
un temporal en el mismo directorio y se reemplaza el CSV de forma atómica.
Solo tras el reemplazo se confirma la respuesta en la sesión.
