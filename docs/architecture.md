# Arquitectura de la fase 1

La ventana muestra cuatro vistas dentro de un QStackedWidget. Preparación
reutiliza el mismo formulario para los tres perfiles de config.py. El estilo
se aplica desde theme.qss.

El controlador recibe un escenario e inicia una instancia de Trial.
Un QTimer pide muestras al simulador usando el tiempo monotónico transcurrido
y publica por señales las muestras y el resultado final. El dominio valida
las transiciones. Cancelar termina el ensayo activo y detiene el temporizador.
El simulador es determinista en función del escenario y del tiempo.

La sesión conserva únicamente los datos necesarios para mostrar el resultado
actual. La fase 1 usa lecturas y etapas ficticias, sin acceso a hardware.
