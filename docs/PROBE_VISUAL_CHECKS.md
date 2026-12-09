# Sondas — Controles visuales Point & Call

Este archivo es la fuente editable de la secuencia de inspección. Los controles de esta lista se usan en simulación.

## Metadatos

- Product: probes
- Version: 0.2-demo
- Status: demo

## Formato

Cada encabezado de nivel 3 identifica un control. El orden de aparición determina el orden de las slides. Usar IDs únicos y estables. Mantener los nombres de campo siguientes para que el exportador pueda validar el documento. Las rutas de imagen son relativas a `assets/checks/probes/` del paquete de aplicación. Si todavía no existe la imagen, mantener el nombre previsto; el software mostrará un placeholder en demo. Si la instrucción incluye la condición que se debe verificar, se puede omitir `Acceptance`. No agregar valores técnicos ficticios.

`Model` es opcional. Si se omite, el control se muestra para todos los modelos. BA-006-SEMI comienza con el control de ubicación del globo.

## Controles

### PROBE-001
- Model: BA-A-SEMI
- Title: Control sobre la punta
- Instruction: Verificar que la punta radiopaca contenga 7 bolitas.
- Image: probe_001.png

### PROBE-004
- Model: BA-012-SEMI
- Title: Control sobre la punta
- Instruction: Verificar que la punta radiopaca contenga 5 bolitas.
- Image: probe_004.png

### PROBE-002
- Title: Ubicación del globo
- Instruction: Verificar que el globo esté centrado con respecto a los orificios.
- Acceptance: Todos los orificios están dentro del globo y la sonda no se curva dentro del globo.
- Image: probe_002.png

### PROBE-003
- Title: Estado de los tails
- Instruction: Intentar mover los tails y verificar que estén agarrados correctamente.
- Acceptance: Los tails no quedan abiertos ni se deslizan por la sonda.
- Image: probe_003.png
