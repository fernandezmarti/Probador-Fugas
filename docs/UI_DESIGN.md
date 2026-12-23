# Leak Tester — Diseño de interfaz (UI/UX)

## Variante experimental de banco

La navegación por familia y modelo es común a ambos modos. Al elegir BA-A-SEMI,
BA-006-SEMI o BA-012-SEMI en Raspberry Pi, la cabecera indica **BANCO REAL** desde
Preparación hasta Resultado. Preparación sustituye el escenario simulado por
controles táctiles para el tiempo de comparación. El botón **Iniciar ensayo físico**
activa el ciclo. La barra de estado muestra la etapa y P1 en vivo. La inspección
es demo. Resultado separa la caída medida del estado visual e identifica el CSV.
Los modelos simulados se identifican con **SIMULACIÓN**.
El resultado físico completo presenta «¿Fugó?» con las opciones «Sí»,
«No» y «Sin etiqueta». Ninguna está preseleccionada. Las acciones de
navegación se habilitan al guardar u omitir la respuesta.

Estado: propuesta inicial para implementar en simulación. Complementa AGENTS.md; no define protocolos físicos ni criterios de liberación.

## 1. Reglas generales
- Python + PyQt5 Qt Widgets, QStackedWidget, QSS centralizado y componentes reutilizables.
- Raspberry Pi 3B, pantalla capacitiva de 7 pulgadas, resolución de 1024 × 600. Verificar la escala lógica en destino.
- Textos en español, código en inglés. Estética de instrumental moderno, tema oscuro inicial, alto contraste y botones de acción de 62 px lógicos de alto como mínimo.
- Fullscreen en dispositivo; ventana configurable en escritorio. Sin scroll en pantallas operativas, hover ni teclado físico obligatorio.
- Mantener estado del sistema y etiqueta SIMULACIÓN visibles. No comunicar estados solamente por color.
- La GUI no controla directamente bomba ni válvulas. No bloquear el hilo GUI. El motor de ensayo y la inspección visual avanzan independientemente.

## 2. Menú principal
- Encabezado: nombre Leak Tester y estado del sistema.
- Tres tarjetas táctiles de igual tamaño, horizontalmente: Sondas, Sensores, Equipos.
- Cada tarjeta incluye una zona de imagen grande, preferentemente en los dos tercios superiores, y el nombre del producto debajo. Toda la tarjeta es pulsable.
- Usar placeholders neutros con borde y texto «Imagen de sondas», «Imagen de sensores» o «Imagen de equipos» hasta disponer de fotografías.
- Cargar imágenes desde `assets/products/` (relativo al paquete de aplicación): `probes.png`, `sensors.png`, `equipment.png`. Centralizar las referencias para admitir otro formato posteriormente. Mantener relación de aspecto, sin deformar ni recortar elementos relevantes.
- Si la imagen no existe o es inválida, mostrar placeholder del mismo tamaño; no provocar excepciones ni cambios de layout.
- Pie: Historial y Configuración (placeholders explícitos si aún no están implementados).

Sondas y Equipos abren un menú de modelos con las mismas tarjetas táctiles y un botón para volver al inicio. En Equipos las opciones son Gr/GrH, GrE y GrT/GrE Plus. El modelo elegido se muestra en la preparación, ejecución y resultado.

## 3. Preparación del ensayo
- Mostrar como texto la familia elegida en Inicio y el modelo cuando corresponda. Mostrar también el lote opcional (10) del Data Matrix, el protocolo de demostración y las instrucciones de conexión.
- Enfocar el campo de lote al entrar para recibir el código de un lector en modo teclado. Permitir borrarlo con un toque. Enter valida el Data Matrix y muestra solo el lote. Permitir iniciar sin lectura. Ante una lectura parcial o inválida, volver a escanear o tocar Borrar lote para continuar sin código.
- Botones Volver e Iniciar ensayo. Evitar doble inicio y bloquear acciones incompatibles.
- Para Sondas y Sensores, cargar y validar previamente la secuencia de inspección visual. Un error de configuración debe impedir iniciar el flujo correspondiente y mostrar un mensaje comprensible.

## 4. Ejecución de Sondas y Sensores: inspección visual guiada Point & Call
El ensayo de fugas comienza al iniciar la prueba. Durante su ejecución, mostrar una inspección visual guiada, un control por pantalla (slide), con confirmación explícita del operador. La inspección es complementaria a la prueba de fugas; no lo sustituye.

### Composición de pantalla
- Franja superior compacta: «Sondas | Ensayo en curso» o «Sensores | Ensayo en curso», etapa de la prueba de fugas, tiempo/progreso y medición simulada si está disponible.
- Encabezado de control: «Control 1 de N» y título del control.
- Imagen a la izquierda, con toda la altura disponible debajo del título y un recuadro de reemplazo si falta el archivo. Las fotos horizontales o verticales conservan su proporción.
- En Sondas, la foto ocupa el 90 % del ancho del recuadro con su proporción original. Si excede la altura disponible, se recorta verticalmente desde el centro.
- Título del control de 29 px. Instrucción y criterio visual de 23 px junto a la imagen. Si el contenido supera la altura disponible, se puede desplazar con el dedo.
- En la columna derecha, debajo del texto, mostrar «Conforme» y «No conforme» juntos sobre «Cancelar ensayo». Los tres botones quedan visibles al desplazar el texto. A 1024 × 600, reservar espacio para dos renglones adicionales en los controles actuales.
- No mostrar varios controles simultáneamente, ni permitir saltar hacia adelante, navegación por swipe, avance por temporizador o confirmación implícita.

### Interacción Point & Call
1. Presentar el primer control automáticamente al iniciar un ensayo de Sondas o Sensores.
2. El operador observa el elemento indicado, verifica el criterio y confirma explícitamente que realizó el control y que cumple el criterio mostrado. Si el criterio no se cumple, el operador selecciona «No conforme».
3. Registrar la respuesta para el ID del control y su timestamp. Solo entonces mostrar el control siguiente.
4. Proteger contra doble toque: un toque no debe confirmar dos slides. Cada nueva slide requiere una nueva acción deliberada.
5. Tras el último control, mostrar «Inspección visual completada»; si la prueba de fugas continúa, presentar la pantalla normal de progreso y mantener cancelación disponible.
6. Si la prueba de fugas finaliza normalmente antes que la inspección, mantener los controles pendientes y mostrar «Prueba de fugas finalizada · Inspección pendiente». No prolongar ni reiniciar el ciclo físico para esperar confirmaciones. En hardware futuro el controlador ejecutará su finalización segura independientemente de la GUI.
7. Si la prueba de fugas falla por error de ejecución o se cancela, interrumpir las slides, mostrar el estado correspondiente y conservar registros parciales. No exigir completar la inspección para cancelar.
8. No mostrar aprobación global mientras falten controles obligatorios. Una no conformidad visual no debe convertirse en aprobación. La política definitiva de continuación/rechazo ante anomalías se definirá con el usuario; en demo mostrar resultado visual separado y bloquear aprobación global si existe una anomalía.

### Fuente de los controles
- Leer `docs/PROBE_VISUAL_CHECKS.md` y `docs/SENSOR_VISUAL_CHECKS.md` como fuentes editables de los controles.
- Propuesta: convertir ese Markdown a una configuración estructurada mediante un script de validación/exportación antes de ejecutar la app (JSON incluido en el paquete). Documentar un comando reproducible para regenerarla. No duplicar a mano los textos en código.
- Validar IDs únicos, orden, título, instrucción, criterio cuando se especifica, referencia de imagen y versión. Mostrar errores de contenido explícitos. No aceptar rutas fuera del directorio de assets.
- Las imágenes viven en `assets/checks/probes/` o `assets/checks/sensors/` según el producto, relativo al paquete de aplicación. Si faltan, mostrar placeholders grandes en demo.
- Mantener la secuencia genérica y reutilizable para futuros productos. Equipos conserva el flujo de ejecución normal.
- No inventar controles reales; los ejemplos del archivo son solo demostrativos. No habilitar liberación real de productos con controles demo, imágenes requeridas faltantes o configuración no aprobada.

## 5. Ejecución normal
- Producto, etapa, tiempo, progreso, mediciones y gráfico opcional; botón Cancelar ensayo siempre visible.
- Mantener la aplicación reactiva mientras se ejecuta el ensayo o se responde a controles visuales.

## 6. Resultado
- Mostrar por separado resultado de la prueba de fugas y estado de inspección visual (completa, pendiente, no conforme, interrumpida o no aplicable).
- Diferenciar aprobado, rechazado, cancelado y error. En simulación todos los resultados deben identificarse como demo.
- Mostrar cantidad de controles confirmados sobre total, anomalías si se habilitan y resumen de mediciones. Acciones Nuevo ensayo y Volver al inicio.
- Conservar en memoria de sesión al menos ID de ensayo, producto, versión de lista, ID de cada control, respuesta y timestamp. Persistencia definitiva fuera de esta etapa.

## 7. Criterios de aceptación y pruebas
- Menú con tres tarjetas y placeholders grandes; agregar o quitar una foto no rompe el layout.
- El flujo de Sondas y Sensores inicia simultáneamente simulación e inspección. Solo se muestra un control por vez y no avanza sin respuesta explícita.
- Doble toque no salta controles; cancelar funciona desde cualquier slide.
- Probar finalización automática antes y después de la inspección, error/cancelación durante una slide, configuración inválida y ausencia de imágenes.
- Probar que no hay aprobación global con controles pendientes o no conformes.
- Verificar que Equipos conserva su flujo normal.
- Revisar capturas a 1024 × 600, sin clipping y con botones accesibles. Si no se dispone de entorno gráfico, documentar la validación pendiente.
- No modificar HAL real, parámetros neumáticos ni criterios de aceptación físicos en esta tarea.

## Espera del ensayo automático

Durante la espera tras completar la inspección visual, una escena polar de 8 s
se repite a 20 FPS con el progreso y la cancelación visibles. El temporizador
se detiene al ocultar la escena. Los ensayos sin inspección mantienen su vista.
