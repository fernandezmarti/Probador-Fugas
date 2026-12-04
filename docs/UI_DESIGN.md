# Leak Tester — Diseño de interfaz (UI/UX)

Estado: propuesta inicial para implementar en simulación. Complementa AGENTS.md; no define protocolos físicos ni criterios de liberación.

## 1. Reglas generales
- Python + PyQt5 Qt Widgets, QStackedWidget, QSS centralizado y componentes reutilizables.
- Raspberry Pi 3B, pantalla capacitiva de 7 pulgadas, resolucion: 800 x 480. Confirmar resolución física posteriormente.
- Textos en español, código en inglés. Estética de instrumental moderno, tema oscuro inicial, alto contraste y botones táctiles de al menos 48 px lógicos cuando sea viable.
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

## 3. Preparación del ensayo
- Mostrar producto seleccionado, identificación opcional en demo, protocolo de demostración e instrucciones de conexión.
- Botones Volver e Iniciar ensayo. Evitar doble inicio y bloquear acciones incompatibles.
- Para Sondas, cargar y validar previamente la secuencia de inspección visual. Un error de configuración debe impedir iniciar el flujo correspondiente y mostrar un mensaje comprensible.

## 4. Ejecución de sondas: inspección visual guiada Point & Call
El ensayo de fugas comienza al iniciar la prueba. Durante su ejecución, mostrar una inspección visual guiada, un control por pantalla (slide), con confirmación explícita del operador. La inspección es complementaria al ensayo automático; no lo sustituye.

### Composición de pantalla
- Franja superior compacta: «Sondas | Ensayo en curso», etapa del ensayo automático, tiempo/progreso y medición simulada si está disponible.
- Encabezado de control: «Control 1 de N» y título del control.
- Zona central dominante: imagen del elemento a inspeccionar, aproximadamente 60% del espacio útil central, con placeholder grande si falta la imagen. Debe poder mostrar fotos horizontales o verticales sin deformación.
- Instrucción breve y criterio visual claramente visibles junto a la imagen o debajo, según el espacio. Priorizar legibilidad; no truncar instrucciones. Validar longitud de contenido y adaptar composición a ambas resoluciones.
- Franja inferior: botón «Confirmar control» (principal) y «Cancelar ensayo» (siempre accesible). Propuesta adicional pendiente de aprobación: botón «Detecté una anomalía», para registrar un control no conforme sin forzar una confirmación positiva.
- No mostrar varios controles simultáneamente, ni permitir saltar hacia adelante, navegación por swipe, avance por temporizador o confirmación implícita.

### Interacción Point & Call
1. Presentar el primer control automáticamente al iniciar un ensayo de sondas.
2. El operador observa el elemento indicado, verifica el criterio y confirma explícitamente que realizó el control y que cumple el criterio mostrado. Si se aprueba la opción de anomalía, permitir registrar esa respuesta por separado.
3. Registrar la respuesta para el ID del control y su timestamp. Solo entonces mostrar el control siguiente.
4. Proteger contra doble toque: un toque no debe confirmar dos slides. Cada nueva slide requiere una nueva acción deliberada.
5. Tras el último control, mostrar «Inspección visual completada»; si el ensayo automático continúa, presentar la pantalla normal de progreso y mantener cancelación disponible.
6. Si el ensayo automático finaliza normalmente antes que la inspección, mantener los controles pendientes y mostrar «Ensayo automático finalizado · Inspección pendiente». No prolongar ni reiniciar el ciclo físico para esperar confirmaciones. En hardware futuro el controlador ejecutará su finalización segura independientemente de la GUI.
7. Si el ensayo automático falla por error de ejecución o es cancelado, interrumpir las slides, mostrar el estado correspondiente y conservar registros parciales. No exigir completar la inspección para cancelar.
8. No mostrar aprobación global mientras falten controles obligatorios. Una no conformidad visual no debe convertirse en aprobación. La política definitiva de continuación/rechazo ante anomalías se definirá con el usuario; en demo mostrar resultado visual separado y bloquear aprobación global si existe una anomalía.

### Fuente de los controles
- Leer `docs/PROBE_VISUAL_CHECKS.md` como fuente editable de definición de controles (formato documentado allí).
- Propuesta: convertir ese Markdown a una configuración estructurada mediante un script de validación/exportación antes de ejecutar la app (JSON incluido en el paquete). Documentar un comando reproducible para regenerarla. No duplicar a mano los textos en código.
- Validar IDs únicos, orden, título, instrucción, criterio, referencia de imagen y versión. Mostrar errores de contenido explícitos. No aceptar rutas fuera del directorio de assets.
- Las imágenes viven en `assets/checks/probes/` relativo al paquete de aplicación. Si faltan, mostrar placeholders grandes en demo.
- Mantener la secuencia genérica y reutilizable para futuros productos. Para Sensores y Equipos conservar el flujo de ejecución normal hasta que se definan sus propios controles.
- No inventar controles reales; los ejemplos del archivo son solo demostrativos. No habilitar liberación real de productos con controles demo, imágenes requeridas faltantes o configuración no aprobada.

## 5. Ejecución normal
- Producto, etapa, tiempo, progreso, mediciones y gráfico opcional; botón Cancelar ensayo siempre visible.
- Mantener la aplicación reactiva mientras se ejecuta el ensayo o se responde a controles visuales.

## 6. Resultado
- Mostrar por separado resultado automático y estado de inspección visual (completa, pendiente, no conforme, interrumpida o no aplicable).
- Diferenciar aprobado, rechazado, cancelado y error. En simulación todos los resultados deben identificarse como demo.
- Mostrar cantidad de controles confirmados sobre total, anomalías si se habilitan y resumen de mediciones. Acciones Nuevo ensayo y Volver al inicio.
- Conservar en memoria de sesión al menos ID de ensayo, producto, versión de lista, ID de cada control, respuesta y timestamp. Persistencia definitiva fuera de esta etapa.

## 7. Criterios de aceptación y pruebas
- Menú con tres tarjetas y placeholders grandes; agregar o quitar una foto no rompe el layout.
- Flujo de sondas inicia simultáneamente simulación e inspección. Solo se muestra un control por vez y no avanza sin respuesta explícita.
- Doble toque no salta controles; cancelar funciona desde cualquier slide.
- Probar finalización automática antes y después de la inspección, error/cancelación durante una slide, configuración inválida y ausencia de imágenes.
- Probar que no hay aprobación global con controles pendientes o no conformes.
- Verificar que Sensores y Equipos conservan su flujo normal.
- Revisar capturas a 800 × 480, sin clipping y con botones accesibles. Si no se dispone de entorno gráfico, documentar la validación pendiente.
- No modificar HAL real, parámetros neumáticos ni criterios de aceptación físicos en esta tarea.
