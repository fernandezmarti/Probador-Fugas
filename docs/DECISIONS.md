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
  el TBD62083APG. La conexión a las cargas se definirá en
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
  validación en banco y de aprobación de los esquemas.

## Ensayos experimentales

Las mediciones de P1 sirven para caracterizar el banco y evaluar el ciclo.
El ciclo automático se ejecuta desde el script experimental. La GUI conserva
el simulador.

El banco experimental y su simulador comparten el criterio de llenado
de `scripts/pressure_profiles.py`. Para sondas se requieren seis muestras
consecutivas ≥ 35 cmH₂O para descartar picos breves. Se espera un mínimo
de 20 ms tras abrir V1 y se cuenta desde el encendido cada 10 ms nominales.
El fallo instantáneo a 80 cmH₂O tiene prioridad. Las medianas son diagnósticas.
Para sensores y equipos queda pendiente comparar una, dos y tres muestras
con registros propios y definir objetivo y límite antes de habilitar el perfil.
El temporizador de ocho segundos se arma antes de ordenar el
encendido. Los tiempos de las órdenes GPIO no confirman el movimiento físico.

La identificación de planta dispone de una entrada independiente en
`scripts/identify_plant.py`. En modo experimental reutiliza el controlador
de banco, su bloqueo de SPI, el registro de eventos y la respuesta a fallos.
Durante el pulso de identificación, la mediana no regula el llenado.
Se registran el modo y la causa de apagado para distinguir el escalón
de un ciclo por objetivo. La GUI permanece en simulación.

El ciclo automático solicita el ciclo útil de la bomba antes de reservar GPIO.
Se mantiene constante durante el llenado. Al 100 % conserva la salida digital
original. Para valores menores se usa PWM a 100 Hz, frecuencia inicial de
GPIO Zero pendiente de caracterización. El ciclo inicia y libera GPIO sin
confirmaciones adicionales. El escalón a lazo abierto dura hasta 10 s y
solicita solo PWM y corte instantáneo (máximo 160 cmH₂O). La variante
con objetivo mantiene 3 s, salida continua y confirmaciones P, I y C.
El escalón simulado dura hasta 10 s con el corte fijo en 160 cmH₂O.

Con `--pauses`, el ciclo automático separa el corte de cada pulso de la
evaluación de P1 con la bomba detenida y V1 cerrada. La espera de
estabilización empieza tras el cierre. Cada reapertura cuenta dentro
de los 8 s globales y respeta la espera inicial de V1. El operador define la duración
máxima de pulso, la espera y la consigna en reposo. El plazo global de
llenado se mantiene entre pulsos. Sin esa opción se conserva el ciclo continuo.
Se admite una pausa anticipada por una sola muestra durante el pulso.
El corte instantáneo de 80 cmH₂O tiene prioridad incluso si la lectura cruza
ambos umbrales a la vez.

En el ensayo 20 hubo dos lecturas separadas por 0,50 ms al pasar de
llenado a registro. La segunda devolvió estado 2. En los ensayos 120, 121
y 122 apareció el mismo estado en la primera lectura de llenado tras
reabrir V1, a 0,263, 0,175 y 0,154 ms de la anterior. Se conserva el período
nominal de 10 ms al cambiar de fase y se completa la espera de apertura
con la bomba apagada. El significado del estado 2 sigue pendiente de
confirmación para la referencia completa de P1.

## Referencia inicial por sonda

Para `--probe` se eligió la media aritmética en [0, 100 ms) desde el
encendido. Al reproducir los escalones con el PWM solicitado, los cortes
por tres muestras superiores a la referencia más 40 cmH₂O fueron los siguientes.

| CSV | Sonda | PWM | Referencia media | Corte con media | Corte con mediana |
|---|---|---:|---:|---:|---:|
| planta108 | Fr6 | 45 % | 22,23 cmH₂O | 0,151 s | 0,151 s |
| planta121 | Fr8 | 85 % | 24,68 cmH₂O | 1,319 s | Sin cruce triple |
| planta122 | Fr8 | 85 % | 25,27 cmH₂O | 2,175 s | 2,175 s |

La prueba 121 terminó por el límite anterior. No se conoce el comportamiento
posterior. Las tres reproducciones estiman cuándo se ordenaría el corte,
sin confirmar volumen ni presión retenida. Los modos anteriores mantienen
sus parámetros para comparar estrategias.

## Comparación de presión tras el cierre de V1

En `--probe` se usan dos medias aritméticas de un segundo de P1 instantánea.
La primera comienza a los 50 ms y la segunda a los 15 s por defecto.
Ambas ventanas se referencian al fin de la orden de cierre y excluyen el
extremo derecho. Se usan las marcas reales de tiempo porque la cantidad
de lecturas puede variar. Se conserva el signo de la caída (inicial menos
final) y el registro mínimo de 20 s. No se clasifica la sonda por este valor.

El menú original selecciona automáticamente el banco en Raspberry Pi para
BA-A-SEMI (Fr8) y BA-006-SEMI (Fr6). Se puede forzar la simulación con
`--simulate`. Se reutiliza el proceso de ensayo
fuera del hilo gráfico. Los controles visuales demo no determinan la
conformidad de la medición física. Los demás productos siguen en simulación.

La observación manual de fuga queda en la fila de resumen del CSV de cada
ensayo físico completo. `leak_observed` toma 1 para sí, 0 para no y queda
vacío sin observación. La etiqueta es independiente de las respuestas de
inspección visual y de la caída calculada. Se conserva el conjunto de muestras
original y se excluyen simulaciones, errores y cancelaciones del etiquetado.

## Perfil experimental Fr12

Se incorpora BA-012-SEMI al banco con PWM del 75 % e incremento de inflado
de 35 cmH₂O según los parámetros indicados por el operador. Cada perfil
agrupa el PWM y el incremento. Se conservan la media inicial de 100 ms y
las tres muestras consecutivas. La validación física de Fr12 queda pendiente.

## 2026-12-23 · Data Matrix por ensayo

Guardar solo el lote descartaba datos necesarios para la futura escritura NFC.
Se conserva una secuencia de pares de texto para mantener ceros, orden y campos
repetidos. Se exige un único (10) para que el lote mostrado sea inequívoco.
El escaneo es opcional. Cada ensayo comienza sin lectura heredada.
Para evitar acumular datos en jornadas largas, descartar los campos al confirmar
la futura escritura NFC. Mientras esté pendiente esa integración, liberarlos al
finalizar, cancelar o fallar el ensayo, antes de incorporarlo al historial.

El GM65 entregó una lectura sin paréntesis ni separador visible. Para el orden
01, 10, 11, 17 se delimitan las fechas desde el final en lugar de buscar el
primer 11, que podría ser parte del lote. Mantener los paréntesis como opción.
