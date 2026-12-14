> Antecedente de la implementación inicial. Describe el estado de esa etapa; para ejecutar la versión actual consulta [README](../README.md).

# Verificación del prototipo · 2026-10-11

## Ejecutado

- Entorno Python 3.12 aislado en .venv. Dependencias instaladas desde PyPI, sin caché global. Versiones exactas en requirements.txt.
- 11 pruebas unittest: fecha inválida/discrepancia de nombre/carpeta/EXIF, inventario incompleto, exclusión de imagénes_tratadas, corrupción/oscuridad, duplicados exactos, caché sin segunda descarga, cambio de fuente, muestreo de tres meses, modelo deshabilitado, esquema null/0 y rechazo de avance físico, agregación parcial/invalidation/revisión, día rechazado y datos vacíos. Fixtures sintéticas aisladas en temporales; no cargadas en el proyecto real.
- Sintaxis de ambos JavaScript comprobada con Node por stdin. Compilación de módulos Python.
- HTTP 200 para página, revisión y API local. Estado real actual: analysis_pending, cero fotos inventariadas, cero meses.
- Navegador: estado vacío real, apertura de Detalles, sección técnica, cierre con Escape y retorno de foco, comentarios explícitamente simulados sin envío.
- Navegación de tres meses probada con un servidor temporal de metadatos **SINTÉTICOS**, sin fotos ni inferencias: junio→día→mayo limpia selección anterior; calendario de mayo tiene 31 días; un solo contenedor del visualizador histórico; «Ver todo el mes» restaura mes; días sin registro muestran límites correctos. Servidor y fixtures QA se retiran al terminar.
- Inspección visual del estado vacío del historial. Frontend responsive por CSS; no certificación de accesibilidad ni validación con usuarios.

## No verificado todavía

- OAuth y Drive real: no hay credentials.json/token ni sesión autorizada.
- Meses/cámaras reales, número de fotos, calidad, umbrales calibrados, derechos de publicación o pertinencia de cada fotografía.
- Inferencia real: no hay modelo acordado. Adaptador local implementado, no instalado ni probado contra un modelo de visión.
- Reproductor con fotografías reales y comparabilidad de representativas.
- Síntesis mensual contrastada contra evidencia real; rangos opcionales fuera de esta etapa.

El piloto completo sigue pendiente de autenticación, revisión de muestras y acuerdo/procesamiento del modelo. Los JSON vacíos generados localmente no son resultados de análisis de la obra.
