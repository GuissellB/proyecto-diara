# Análisis con Gemini

El adaptador activo es `pipeline/gemini.py`. `prompts/actual.txt` contiene las instrucciones y `schemas/observations.json` define la respuesta estructurada. No se instala ni se descarga un modelo local.

La aplicación muestra resultados guardados y nunca llama al modelo por navegar. El análisis se ejecuta explícitamente con `ANALIZAR_IMAGENES.cmd` o `python -m pipeline analyze`. Consulta [PRUEBAS_PROMPT.md](../README.md) para configurar una clave propia y seleccionar imágenes de la entrada activa.

## Fuente preparada

Con `data_source.type=prepared`, el comando lee las imágenes de la carpeta configurada, analiza una foto por solicitud y guarda respuestas e historial en `data/resultados/<entrada>/`. La versión se calcula con el prompt, esquema y modelo. Las respuestas válidas se muestran al recargar la misma interfaz y permanecen pendientes de revisión.

## Fuente del pipeline

Con `data_source.type=pipeline`, el comando utiliza el inventario y las selecciones de `data/manifest.json`. Se mantienen los controles de calidad, duplicados, privacidad y autorización por imagen, así como `model.agreed` y el registro `data/gemini-authorization.json`. El piloto de este origen sigue limitado a una foto por ejecución con `analyze --limit 1`; no es todavía un procesamiento diario desatendido.

## Evidencia y límites

Se conservan respuestas originales, intentos, consumo reportado y validación JSON. No se reintenta automáticamente ni se inventa información cuando falla una solicitud. La confirmación local de nivel gratuito no consulta la facturación de Google ni garantiza un límite monetario.

La validación del JSON comprueba el contrato, no la veracidad de las observaciones. La revisión debe contrastar la respuesta con la imagen. Los conteos son por captura, la presencia no prueba operación o actividad continua y las fotografías no determinan porcentajes de avance físico. Los resúmenes se construyen localmente a partir de los campos guardados.
