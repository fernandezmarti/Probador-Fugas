# Sensores — Controles visuales Point & Call

Fuente editable de la secuencia de inspección de Sensores en simulación.

## Metadatos

- Product: sensors
- Version: 0.1-demo
- Status: demo

## Formato

Cada encabezado de nivel 3 identifica un control. Usá IDs únicos y estables.
El orden de aparición determina la secuencia. Si la instrucción incluye la
condición que se debe verificar, se puede omitir `Acceptance`.
El título admite hasta 60 caracteres y la instrucción y el criterio hasta 100
cada uno. Indicá la imagen con un nombre de archivo simple con extensión,
relativo a `assets/checks/sensors/`.

## Controles

### SENSOR-001
- Title: Integridad del transductor.
- Instruction: Verificar que el transductor no esté rajado.
- Image: sensor_001.png

### SENSOR-002
- Title: Polaridad de las mangueras.
- Instruction: Verificar: manguera azul del lado marcado "UP" y manguera transparente del lado opuesto.
- Image: sensor_002.png

### SENSOR-003
- Title: Polaridad de las terminales luer.
- Instruction: Verificar que el luer macho esté conectado a la manguera transparente y el hembra, a la azul.
- Image: sensor_003.png
