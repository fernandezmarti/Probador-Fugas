# Leak Tester — instrucciones permanentes para Codex

## Objetivo y alcance
Desarrollar un dispositivo de prueba de fugas para sondas, sensores y equipos. El objetivo inicial es una GUI funcional en simulación; no implementar control físico ni protocolos reales hasta contar con especificaciones aprobadas.

## Hardware y restricciones
- Raspberry Pi 3 Model B, 1 GB RAM, Raspberry Pi OS; versión y arquitectura a verificar en destino.
- Pantalla táctil capacitiva de 7 pulgadas, resolución 1024 × 600.
- Una bomba y cinco válvulas controladas mediante un TBD62083APG. Quedan por definir la topología neumática, el tipo de válvulas, los GPIO, los sensores, las unidades, los límites y las secuencias.
- Posibilidad de utilizar a futuro lectores NFC y/o de codigos de barra.
- Funcionamiento local y offline. No exigir Chromium, servicios cloud ni aceleración gráfica.

## Stack y arquitectura
- Python 3, PyQt5 Qt Widgets, QSS centralizado. PyQtGraph para gráficos solo si es necesario y compatible con destino. Pytest para lógica y pytest-qt para GUI cuando esté disponible.
- Separar GUI, controlador de aplicación, dominio de ensayos, HAL y persistencia. La GUI no importa GPIO ni ejecuta comandos de actuadores directamente.
- Usar QStackedWidget para navegación; layouts adaptativos, componentes reutilizables, señales/slots. No bloquear el hilo GUI con sleep, I/O o bucles largos. Usar QTimer para simulación y workers para operaciones bloqueantes futuras.
- Separar los perfiles de los tres productos de la implementación; no duplicar pantallas si el flujo es compartido. Configuración validada, unidades explícitas y versionado de protocolos cuando se definan.
- Usar nombres de código en inglés, textos de interfaz en español, type hints y documentación breve. Evitar dependencias innecesarias.

## Fase 1: GUI simulada
- Inicio: selección de Sondas, Sensores, Equipos; estado del sistema, acceso a historial/configuración (pueden ser placeholders explícitos).
- Preparación: selección de producto, identificador opcional de demostración, protocolo demo, instrucciones, botón iniciar y volver.
- Ejecución: etapa, tiempo, medición simulada, por ahora sin gráfico, progreso, cancelar. Las etapas son ejemplos, no especificaciones físicas.
- Resultado: aprobado/rechazado/cancelado/error de simulación claramente distinguibles; nuevo ensayo y volver.
- Simulador determinista o con semilla configurable para éxito, fallo y error; cancelación en cualquier etapa activa; no guardar resultados demo como resultados reales.
- No habilitar mantenimiento físico. Indicar siempre SIMULACIÓN de forma prominente.

## UX
- Estética de instrumento industrial/médico moderno, tema oscuro inicial, alto contraste, tipografía legible, unidades visibles.
- Objetivos táctiles de al menos 48 px lógicos cuando sea viable; evitar scroll en vistas principales; no depender de hover, clic derecho ni teclado físico. Si se requiere ingreso de ID, proporcionar teclado en pantalla o alternativa táctil.
- Fullscreen en dispositivo; modo ventana de tamaño configurable en escritorio. Resolucion de 1024×600, sin clipping. No asumir equivalencia entre píxel lógico y físico.
- Estados no comunicados solo por color; evitar animaciones pesadas. Deshabilitar doble inicio y acciones incompatibles durante ensayo.

## Ensayos experimentales supervisados
- Esta categoría reúne las pruebas de desarrollo del banco realizadas bajo supervisión presencial, incluidos los registros de P1 y la evaluación del ciclo con V1. No se exigen requisitos de seguridad adicionales para clasificar un ensayo como experimental.
- Los ensayos se documentan por separado de la GUI simulada y de los protocolos de producción. Sus resultados no autorizan la liberación de productos ni el uso clínico.
- Los ensayos supervisados no requieren el protocolo de producción. Para los ciclos físicos, integrar la verificación del banco en la preparación con P, sin pedir una confirmación adicional por modalidad. Mantener los límites del ensayo y la respuesta ante fallos.

## Seguridad y límites
- Nunca inventar presiones reales, tiempos de aceptación, mapeos de pines o combinaciones de válvulas. Los valores demo son exclusivamente ilustrativos y no se reutilizan para hardware.
- No implementar ni activar una HAL real hasta contar con esquema neumático, eléctrico, límites de operación, comportamiento ante fallos y autorización explícita.
- No asumir que apagar todas las válvulas es seguro: la estrategia de despresurización y estado seguro debe definirse según topología. No confundir cancelar en GUI con una parada de emergencia física.
- Para futura integración exigir protecciones independientes adecuadas, timeouts, manejo de fallos de sensor, pérdida de energía, watchdog y validación de estado seguro antes de ensayos reales. No reanudar automáticamente un ensayo interrumpido.
- La aplicación demo no constituye software validado para liberación de productos ni uso clínico.

## Estructura orientativa
```
AGENTS.md
README.md
pyproject.toml
src/leak_tester/
  __init__.py
  __main__.py
  app.py
  ui/
    screens/
    widgets/
    theme.qss
  application/
  domain/
  hardware/
    interfaces.py
    simulator.py
  config/
tests/
docs/
  architecture.md
  open_questions.md
```
No crear capas vacías o abstracciones complejas sin necesidad; ajustar estructura justificadamente.

## Forma de trabajar
1. Leer AGENTS.md y revisar repositorio antes de cambios. Proponer plan breve, identificar supuestos y registrar preguntas abiertas.
2. Implementar en incrementos pequeños, sin cambios ajenos a la tarea ni instalaciones globales sin autorización. No solicitar credenciales ni hacer push sin permiso.
3. Ejecutar pruebas y revisar diff. No declarar éxito de pruebas que no se ejecutaron. Documentar limitaciones, comandos reproducibles y dependencias para escritorio y Pi.
4. Mantener README con instrucciones de instalación, ejecución y pruebas. Actualizar documentación cuando cambie arquitectura. No alterar AGENTS.md sin solicitud.
5. Al finalizar informar archivos modificados, decisiones, pruebas ejecutadas, resultados, pendientes y siguiente paso sugerido.

## Criterios de aceptación de la fase 1
- Arranca en escritorio sin hardware con `python -m leak_tester` tras instalación documentada.
- Los tres productos recorren el flujo completo; existen escenarios demo de aprobado, rechazado, cancelado y error.
- La interfaz permanece reactiva, evita ensayos concurrentes, permite volver al inicio y no importa librerías GPIO.
- Pruebas de transiciones, cancelación, errores y navegación básica. Pruebas visuales a ambas resoluciones, si hay entorno gráfico; si no, indicar que falta validación visual.
- README explica cómo lanzar modo ventana, fullscreen y escenarios demo. La ejecución en Raspberry Pi real queda pendiente de comprobación física.

## Git and version control

- Do not commit, push, merge or switch branches
  without explicit user approval.
- Keep changes small, focused and atomic.
- Before proposing a commit:
  1. Run relevant tests.
  2. Review git diff and git status.
  3. Summarize the changes.
  4. Propose a commit message.
- Use Conventional Commits in English.
- Never commit unrelated user changes.
- Never use destructive Git commands without
  explicit approval.
- Maintain a proper .gitignore file.

## Project documentation

- Consult REQUIREMENTS.md for functional requirements.
- Consult ARCHITECTURE.md for software architecture.
- Consult HARDWARE.md when working with physical components.
- Consult UI_DESIGN.md when modifying the user interface.
- Consult ROADMAP.md when planning new features.
- Record significant technical decisions in DECISIONS.md.
- Always use the latest saved version of relevant documents.
- Keep documentation synchronized with implementation.
- Do not modify approved requirements without user approval.

## UI and visual inspection documentation

- Consult docs/UI_DESIGN.md before implementing
  or modifying any user interface component.
- Use docs/PROBE_VISUAL_CHECKS.md as the source
  of truth for probe visual inspection controls.
- Do not hardcode individual inspection slides.
- Support dynamic inspection sequences.
- Use image placeholders when assets are missing.
- Do not invent real inspection requirements.
- Keep automatic testing and visual inspection
  independent and non-blocking.
- Do not modify approved inspection criteria
  without explicit user approval.
