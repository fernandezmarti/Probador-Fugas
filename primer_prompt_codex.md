# Primer prompt para Codex

Leé AGENTS.md completo y revisá el repositorio. Estamos iniciando el proyecto Leak Tester. Implementá exclusivamente la fase 1 de la interfaz gráfica en modo simulación, usando Python y PyQt5 Qt Widgets.

Primero presentá un plan breve y registrá las decisiones y preguntas abiertas en docs/open_questions.md. Después implementá una primera versión ejecutable, sin esperar una nueva confirmación salvo que una acción externa o destructiva la requiera.

Construí las cuatro pantallas principales: selección de producto, preparación, ensayo en curso y resultado. Usá un diseño industrial moderno, oscuro, táctil, consistente y adaptado a 1024×600. Agregá una navegación funcional con QStackedWidget, estilos QSS y componentes reutilizables. Usá un simulador separado de la GUI que produzca datos de demostración y permita probar aprobado, rechazado, cancelación y error. Identificá permanentemente el modo SIMULACIÓN. No inventes protocolos reales, GPIO, límites neumáticos ni control de hardware.

Incluí un README con comandos de instalación en un entorno virtual, lanzamiento en modo ventana y fullscreen, y ejecución de pruebas. Configurá el proyecto para poder instalarlo en modo editable. Elegí dependencias compatibles con la Raspberry Pi 3B, documentando qué debe comprobarse en destino. Agregá pruebas de la máquina de estados y, si el entorno lo permite, de navegación. Ejecutá las pruebas disponibles y verificá visualmente ambas resoluciones si es posible. No afirmes haber realizado validaciones que no pudiste ejecutar.

Priorizá una versión simple, funcional y fácil de modificar sobre una arquitectura excesivamente compleja. Al terminar, mostrame el resumen de cambios, los comandos exactos para ejecutar la GUI, los resultados de pruebas y las limitaciones pendientes. No hagas push ni implementes hardware real.
