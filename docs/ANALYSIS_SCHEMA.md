# Qué observará el análisis ampliado

El contrato 1.2 permite describir la construcción además de personas y maquinaria:

- Elementos constructivos visibles: columnas, vigas, losas, muros, armaduras, encofrados y otros elementos.
- Materiales visibles: concreto, acero, bloques, madera y otros materiales identificables.
- Procesos aparentes: preparación de encofrados o armaduras, posible colocación de concreto, movimiento de tierras y otras tareas.

Cada observación incluye evidencia visual, ubicación cuando se puede determinar, grado de certeza y limitaciones. Los procesos se registran como posibles o no determinables; una fotografía aislada no confirma una jornada de trabajo ni cuánto avanzó la obra.

La presencia de una persona o máquina no basta para declarar actividad observada: se exige evidencia de una acción visible. No se concluye cumplimiento de seguridad ni porcentaje de avance físico a partir de estas imágenes.

Los agregados diarios y mensuales conservan las referencias a las imágenes y la incertidumbre. Solo incorporan resultados vigentes aprobados por una persona. Las descripciones observadas y las interpretaciones posibles permanecen diferenciadas.

## Primera prueba y siguiente paso

La primera prueba real conserva su formato 1.0 y su respuesta original. No se le añaden observaciones que el modelo no produjo. Los agregados pueden reconocer resultados antiguos e indicar que esos detalles no fueron extraídos.

Las instrucciones actuales se identifican como visual-v7-sample-descriptive. El cambio no envía fotografías automáticamente: antes de otra prueba con Gemini debe actualizarse la autorización para estas instrucciones.

## Límites de extensión

El esquema y las instrucciones limitan la descripción a 650 caracteres; etiquetas a 90; evidencia a 180; ubicación a 80; etapa a 120 y clima a 80. Cada evidencia debe ser una frase concreta, sin razonamientos ni autocorrecciones.

Máximos por foto: 4 tipos de maquinaria, 4 actividades, 6 elementos constructivos, 4 materiales y 3 procesos aparentes. Se priorizan observaciones relevantes sin duplicados. Cada lista de limitaciones u observaciones inciertas admite hasta 3 frases de 160 caracteres. Las limitaciones comunes se escriben una sola vez; las específicas permanecen junto al elemento correspondiente.

Gemini tiene un margen máximo de 4096 tokens de salida, frente a los 1800 de la prueba truncada. Es un techo, no un objetivo de consumo ni garantía de finalización. Los caracteres del esquema y los tokens del modelo son medidas diferentes. Los límites se validan localmente; una respuesta fuera de límites, incompleta o inválida no se publica ni se recorta para simular un análisis válido. Tampoco se reintenta automáticamente. La revisión humana sigue siendo necesaria para detectar contradicciones semánticas.

## Prueba experimental de evidencias como listas

El contrato experimental 1.2 usa de una a cinco evidencias por elemento, con un máximo de 100 caracteres por frase. Solo se incluyen detalles distintos y útiles, sin rellenar la lista. Interpretaciones y certeza permanecen separadas. En la primera prueba válida se obtuvieron 8 evidencias, de hasta 61 caracteres, con 774 tokens de salida. Ver [registro de la prueba](../data/PRUEBA_GEMINI_V4.md).

La API aceptó un esquema de transporte simplificado en responseSchema. El contrato completo se valida localmente después de guardar la respuesta original. Los anteriores errores HTTP 400 no identificaron un campo concreto; no se atribuyen al número de evidencias. El formato de listas se integró posteriormente al contrato activo 1.2. La vista /?preview=1 permite revisar los resultados sin aprobarlos ni publicarlos. El resultado queda pendiente de revisión humana, incluida la diferencia entre presencia de maquinaria y estar estacionada.
