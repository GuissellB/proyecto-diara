# Decisiones de diseño de dIAra

[Guía del equipo](README.md) · [Criterios de calidad](../operacion/MANUAL.md#calidad)

La interfaz organiza la consulta alrededor de la fotografía. Primero se identifica la obra y se elige un período. Después se observa la imagen y se lee una descripción breve. Los detalles se abren cuando surge una pregunta sobre la evidencia o su alcance.

## Qué motivó las decisiones

Los registros de dos experiencias con una versión anterior señalaron sobrecarga de información, dificultad para recorrer muchos días y dudas sobre la relación entre el texto y la foto. También se valoraron la navegación por fechas y el resumen diario. Son observaciones cualitativas de alcance limitado. Los documentos de origen fueron `resultados_prueba_usabilidad.md` y `resultados_otro_grupo.md`.

| Necesidad | Decisión de diseño | Motivo |
|---|---|---|
| Ubicar la consulta | El proyecto, los filtros y el modo activo permanecen cerca del visor. | Se puede reconocer qué obra y período se están consultando. |
| Ver la obra con suficiente detalle | La foto ocupa el espacio principal, con miniaturas, reproducción, hora, contador y ampliación. | Los controles se agrupan con el contenido que modifican. El fondo decorativo queda separado de la evidencia. |
| Consultar períodos largos | Se ofrecen consultas diaria, mensual y entre dos momentos. | Cada modo responde a una pregunta diferente y evita recorrer todos los días para entender el mes. |
| Evitar una lectura excesiva | La descripción breve precede a los apartados desplegables de avance, evidencia y cobertura. | La información se presenta por niveles de detalle. |
| Comprobar una afirmación | Las etiquetas de evidencia permiten localizar las tomas relacionadas cuando están disponibles. | Se distingue la muestra utilizada por el modelo de la foto seleccionada en la galería. |
| Interpretar la incertidumbre | Se indican cobertura, límites de encuadre y análisis pendientes. | Se evita convertir un vacío de información en una afirmación sobre la obra. |
| Consultar desde distintos tamaños de pantalla | Las columnas se apilan cuando falta espacio. Se conserva la jerarquía entre foto y resumen. | La navegación y la lectura se adaptan al ancho disponible. |

## Cómo se conserva el contexto

En la consulta diaria, las flechas recorren fechas con fotografías disponibles. En la mensual se muestra una toma representativa por día y cámara. El comparador permite elegir las fechas y las horas, incluso dentro de una misma jornada si existe una toma posterior. Cambiar de **Deslizador** a **A la par** conserva las dos tomas.

Las fechas y el contador dan contexto a la imagen. El color identifica controles activos y se acompaña de nombres, posición y estados de selección. Las anotaciones se sitúan cerca de los datos que explican. El resumen conserva un lenguaje descriptivo y las etiquetas enlazan con las fotografías disponibles. Los números de las etiquetas cuentan fotos, no máquinas distintas.

## Criterios y límites

Se aplicaron principios de consistencia, proximidad, jerarquía visual, control de la navegación y divulgación progresiva. Las paletas y los ajustes de composición surgieron de iteraciones de diseño. La incorporación de presupuesto y plazos requiere fuentes oficiales actualizadas.

El recorrido técnico comprueba los controles y la adaptación a distintos anchos. Una evaluación de accesibilidad completa requiere revisar contraste, navegación por teclado, lectores de pantalla, tamaños táctiles y cambios de estado. Los hallazgos con personas y su interpretación corresponden al trabajo de evaluación del equipo.

## Referencias

[1] Nielsen Norman Group. [10 Usability Heuristics for User Interface Design](https://www.nngroup.com/articles/ten-usability-heuristics/).

[2] Nielsen Norman Group. [Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/).

[3] W3C. [Understanding SC 1.4.11 Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).
