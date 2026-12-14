> Antecedente de la implementación inicial. Describe el estado de esa etapa; para ejecutar la versión actual consulta [README](../README.md).

# Decisiones y estado

## Confirmado por el encargo

- Prevalece DIARA_PIPELINE_Y_MOCKUP_CODEX.md 1.2 sobre el documento 1.0.
- Piloto local Limoncito, tres meses parciales. Sin publicar ni desplegar.
- Drive original de solo lectura; no hay descargas manuales de carpetas.
- JSON por imagen, diario y mensual. Timeline y visualizador reutilizable en historial. Rangos opcionales no incluidos en esta etapa; comparación no requerida.
- Modelo pendiente; no enviar a proveedor externo ni elegir servicio de pago sin acuerdo.
- `imagenes_tratadas` no corresponde a la obra según la usuaria: excluir sin modificar.

## Implementado y por verificar con datos reales

- OAuth oficial Drive, paginación, inventario completo/parcial y errores por carpeta, muestreo determinístico.
- Calidad heurística de luminosidad/desenfoque/resolución, hashes, duplicados exactos, revisión manual y caché de derivados acotada.
- Esquemas estrictos y validación, adaptador local opcional deshabilitado, revisión de inferencias.
- Agregados determinísticos con cobertura mensual y de muestra, referencias de evidencia, omisiones y versiones.
- Mockup con estados vacíos reales, detalles accesibles, calendario real y comentarios simulados sin almacenamiento.

## Propuestas ajustables

- Tres días y cuatro fotos por día, cámara CAM_01, horas de referencia 06:00–17:59. Son candidatas diurnas probables: no confirma luz ni zona horaria. Antes de ejecutar quality revisa sample_policy y config.
- Primeros umbrales orientativos dark_mean=35, blur_variance=60, min_width=640; calibrar con fotografías reales. No prueban calidad por tarea.
- Representativa mensual: toma media de la secuencia de cada día analizado por defecto. Configurable con visualization.representative_policy (first/middle/last) y overrides por fecha→imagen_id tras revisión. Si un override no es válido, se registra missing_representatives sin sustituirlo por otra fecha. Separada de selección de análisis; revisar ángulo y comparabilidad visual. No hay detección automática de cámara movida/pertenencia ni anonimización de rostros/placas.
- Resúmenes por plantilla: concatena hasta tres descripciones revisadas, con límites y evidencia consultable. No es una síntesis generativa mensual evaluada.

## Pendiente

Actualización de orientación: en fotos examinadas de abril, mayo y junio de CAM_01 se observó inversión de 180°, también reportada por la usuaria en la muestra. `rotation_by_camera.CAM_01=180` corrige derivados y futuras lecturas de esa cámara. `orient-cache` reutiliza caché, conserva hash del original y registra cambios en data/orientation-history.json; no mejora nitidez ni modifica Drive. Se habilitó filtro «Posiblemente borrosas» en revisión. La marca probable_blur sigue siendo una heurística pendiente de calibración.

- Crear OAuth, inventariar Drive y confirmar meses/cámaras/fechas/cobertura. No validar los conteos preliminares de los documentos como datos reales.
- Calibrar calidad y revisar candidatas, privacidad y representativas.
- Acordar modelo y procesar/revisar primeras fotos. No hay inferencias reales disponibles aún.
- Contratos oficiales, permiso institucional y cualquier futura publicación.
- Probar la experiencia con usuarios; la accesibilidad implementada no equivale a certificación WCAG.
- Robustecer concurrencia/escalamiento si deja de ser piloto local de un solo operador. Backend serial evita descargas simultáneas; CLI no debe ejecutarse en paralelo sobre el mismo proyecto.
