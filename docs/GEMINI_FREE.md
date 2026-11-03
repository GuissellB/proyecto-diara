# Prueba de Gemini sin facturación

Modelo inicialmente acordado: Gemini 2.5 Flash-Lite. Proyecto diara-piloto-local confirmado en Nivel gratuito mediante captura de AI Studio enviada por la usuaria. Clave privada en .secrets; nunca en argumentos, URL, frontend ni exportación.

El 2026-10-12 se autorizó una sola fotografía (IMG_CAM_01_20260417_143002.jpg), corregida localmente, tras explicar condiciones del nivel gratuito. Se implementó el adaptador y se intentó una generación. Google respondió HTTP 404. No hay observaciones ni JSON de análisis generados.

Diagnóstico posterior, sin reenviar fotografía: aunque models.get/list informa el modelo, countTokens informa que Gemini 2.5 Flash-Lite ya no está disponible para nuevos usuarios y recomienda Gemini 3.5 Flash-Lite. No se cambió el modelo ni se reintentó la foto automáticamente.

Guardas del piloto: modelo explícito, allowlist de una imagen, autorización de transferencia, clave vinculada a la confirmación de proyecto mediante fingerprint privado, confirmación de nivel gratuito de menos de 24 horas, límite de una foto, registro de intentos sin reintentos automáticos. HTTP 429 detiene; no activa pagos ni usa un modelo alternativo. La API no dispone de un interruptor por llamada para garantizar free tier: el nivel de facturación se verifica en AI Studio y el código no puede detectar cambios externos de facturación con una API key. No declarar que esta política equivale a comprobación de facturación en vivo.

Salidas privadas: data/analysis/attempts, errors, responses y usage. La respuesta completa se cachea antes de validarla para evitar repetir una inferencia finalizada si falla el esquema local. El JSON válido por imagen queda con human_review=pending hasta revisión; no entra automáticamente en diarios o mensuales.

Actualización 2026-10-12: la usuaria autorizó Gemini 3.5 Flash-Lite para la misma foto. La generación tuvo éxito: 1.163 tokens de entrada (1.064 imagen, 99 texto), 391 de salida, 1.554 en total; 3,812 segundos. Observaciones: 1.337 bytes; JSON por imagen con trazabilidad: 2.597 bytes. La salida validó el esquema y permanece human_review=pending; requiere contrastar categoría de maquinaria y la confusión entre presencia y actividad. Ver data/PRUEBA_GEMINI_REAL.md. No se habilitó facturación ni canjearon créditos. El estado gratuito se basa en la captura de la usuaria, no en un comprobante de cargos de la API.
