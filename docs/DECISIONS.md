# Decisiones técnicas

- El Markdown de controles es la fuente editable. El JSON validado y
  empaquetado permite ejecutar la aplicación instalada sin el repositorio.
- En la demo, una anomalía cuenta como respuesta individual y permite
  continuar la inspección. El resultado visual queda como no conforme. Si
  la sesión termina normalmente con una anomalía, el resultado global es
  rechazado y conserva el resultado automático por separado.
- Una cancelación durante la inspección, después de finalizar el automático,
  conserva el resultado automático y marca la sesión como cancelada.
- La resolución de diseño y verificación es 800 × 480. La escala efectiva y
  la interacción táctil se verificarán en la Raspberry Pi 3B.
