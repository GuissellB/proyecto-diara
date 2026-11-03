# Modelo pendiente de acuerdo

Estado vigente: la usuaria acordó Gemini 3.5 Flash-Lite y se realizó una inferencia real de una foto en el proyecto confirmado gratuito. El resultado está pendiente de revisión; lote completo no autorizado. Ver GEMINI_FREE.md y data/PRUEBA_GEMINI_REAL.md. Las secciones siguientes conservan el contexto de configuración y del intento rechazado con 2.5.

Actualización 2026-10-12: se acordó y autorizó una foto con Gemini 2.5 Flash-Lite en nivel gratuito. Se implementó el adaptador externo de un solo intento. Google rechazó la generación con 404: ese modelo ya no admite nuevos usuarios, aunque figure en el catálogo. No hay análisis real generado; el cambio a Gemini 3.5 Flash-Lite queda pendiente de acuerdo. Ver [GEMINI_FREE.md](GEMINI_FREE.md). Las notas de adaptador inicialmente deshabilitado siguientes describen el estado anterior al acuerdo.

No se eligió proveedor, no se activó pago y no se enviaron fotografías a un modelo. Configuración inicial: `adapter=disabled`, `agreed=false`.

La usuaria indicó que tiene una licencia Pro de Google, sin confirmar el producto exacto. Google AI Pro da beneficios en productos Gemini; no se debe asumir que cubre llamadas automáticas a Gemini API. La API tiene sus propios niveles, cuotas y facturación. Verificar en la cuenta el producto, modelo disponible, nivel Free/Paid y condiciones de tratamiento de imágenes antes de acordar el uso. No añadir facturación ni claves todavía.

Fuentes consultadas el 2026-10-11: [Beneficios AI Pro](https://support.google.com/googleone/answer/16476811), [Facturación Gemini API](https://ai.google.dev/gemini-api/docs/billing/). La cuenta no se ha inspeccionado.

Hay un adaptador **opcional local** para Ollama en `127.0.0.1:11434`. No se instaló ni descargó ningún modelo. Para habilitarlo después de acordarlo:

1. Confirmar que el modelo elegido soporta imágenes y salida estructurada, y que corre localmente. Registrar el nombre exacto y digest real desde `http://127.0.0.1:11434/api/tags`. El adaptador comprueba nombre/digest instalado y rechaza nombres cloud.
2. En config.json establecer `model.adapter=ollama_local`, nombre, versión y `agreed=true`. Esto es configuración operativa después del acuerdo, no una elección automática de proveedor.
3. Aprobar calidad y privacidad de la foto desde la revisión local.
4. Ejecutar `python -m pipeline analyze --limit 1`. La entrada es el derivado, y se registra su transformación; no se presenta como análisis de resolución original.
5. Revisar el JSON y contrastarlo con la foto. `python -m pipeline review-analysis IMAGEN_ID approved --reason "Observaciones contrastadas con la fotografía"`.
6. Ejecutar aggregate. Ampliar el lote solo tras revisar las primeras inferencias.

Validación JSON Schema estricta. Errores quedan como pending en analysis/errors, sin completar hechos. Caché depende de hash/fuente, revisión de calidad, privacidad, transformación, modelo, prompt y versiones. Personas se agregan como rango por captura, nunca suma de individuos únicos. No se inventan scores de confianza.

Para Gemini u otra API, falta implementar el adaptador específico **tras acordar modelo, costos/cuota y autorización de transferencia**. La interfaz está desacoplada en analysis.py; los adaptadores externos se rechazan por defecto. No hay demo sintética en el mockup: sin inferencias revisadas muestra estados pendientes.

Contrato del adaptador local: [API generate de Ollama](https://docs.ollama.com/api/generate), entrada images y salida format con JSON Schema.
