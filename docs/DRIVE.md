# Cómo conectar la fuente de fotografías

Para leer la web o probar la muestra del repositorio basta con la [guía de inicio](../README.md). La conexión a Drive se usa para incorporar fotografías.

1. Usar una cuenta autorizada para leer la carpeta del proyecto y un cliente OAuth de escritorio con la API de Drive habilitada. OAuth permite autorizar la lectura desde el navegador sin poner la contraseña en dIAra.
2. En el equipo de trabajo, guardar la configuración del cliente en `.secrets/credentials.json`. Ejecutar `CONECTAR_DRIVE.cmd` y comprobar la cuenta antes de aceptar. La autorización se guarda en `.secrets/token.json`. Si caduca y no se puede renovar, repetir este paso.
3. Comprobar en `config.json` la obra, la carpeta de Drive, la cámara y los meses de `ingestion.months`. Una lista vacía incluye todos los meses. Hacer una copia de los datos de trabajo antes de cambiar el alcance.
4. Seguir la [operación por pasos](entrega/README.md#operación). Empezar por el inventario y un lote pequeño. Verificar que las fechas y la orientación corresponden al proyecto antes de ampliar la descarga.

Con `data_source.type` en `auto`, el programa elige la fuente sincronizada cuando existe el archivo de autorización. Sin él usa los ejemplos preparados. `INICIAR_DIARA.cmd` puede preparar la fuente al abrir. `PRESENTAR_DIARA.cmd` sirve para mostrar lo disponible sin sincronizar.

El [conector](../pipeline/drive.py) pide acceso de lectura. Descarga copias y conserva los originales en Drive. La autorización de Drive es privada y diferente de la clave de Gemini y de las unidades de consumo de IA.
