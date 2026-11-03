# Justificación de las decisiones de diseño de dIAra

## Propósito y alcance

Reorganicé el mockup para facilitar la consulta ciudadana de fotografías de obras públicas y reducir la sobrecarga de información. Mi objetivo fue mantener una secuencia comprensible: identificar la obra, elegir el período, observar las fotografías, leer su interpretación y abrir detalles cuando fueran necesarios.

Este documento deja constancia del razonamiento del diseño. Las heurísticas orientaron decisiones; no constituyen una certificación de accesibilidad ni demuestran que la nueva versión sea más usable. Las pruebas disponibles se realizaron sobre la versión anterior. El rediseño necesita una nueva validación.

La documentación es complementaria al informe académico de dos páginas: aquí puedo explicar decisiones concretas sin saturar ese informe. No es necesario justificar cada píxel ni cada ensayo de color.

## Evidencia que motivó la propuesta

Los reportes describen dos experiencias individuales, sin métricas suficientes para generalizar a toda la ciudadanía:

- **P1** valoró el resumen diario, las fechas y la navegación sin cambiar constantemente de página. También percibió demasiada información, lenguaje técnico y un porcentaje de accesibilidad cuyo significado no comprendió.
- **P2** encontró incómodo revisar día por día, pidió una visión mensual y detectó discordancia entre la actividad descrita y la fotografía. Solicitó presupuesto, plazos, responsables y explicaciones de términos; consideró importante la consulta móvil.

Fuentes: `resultados_prueba_usabilidad.md` y `resultados_otro_grupo.md`, entregados para el diagnóstico. Las decisiones de estilo, paletas e iconos surgieron además de iteraciones visuales del proyecto; no las atribuyo a estas personas participantes.

## Relación entre hallazgos y decisiones

| Hallazgo o necesidad | Decisión implementada | Intención y límite |
|---|---|---|
| P1 comprendía mejor el resumen y valoraba las fechas | Fotografía y resumen relacionados en la vista diaria | Mantener el contexto sin superponer texto a la fotografía |
| P1 percibía sobrecarga | Evidencias detalladas en ventanas y cobertura desplegable | Mostrar primero lo esencial; comprobar que los detalles se descubran |
| P2 debía recorrer muchas fechas | Vista mensual con síntesis y fotos representativas | Ofrecer una visión de la muestra, no un porcentaje oficial de avance |
| P2 necesitaba comparar momentos | Comparador con dos fechas y una toma por día | Facilitar inspección visual sin inferir automáticamente progreso |
| P2 detectó discordancia entre resumen y foto | Descripciones por imagen y observaciones independientes | Permitir contrastar afirmaciones; los análisis siguen pendientes de revisión |
| P1 no entendió el indicador de cumplimiento | Eliminación de métricas sin sustento y aclaraciones de alcance | Evitar interpretar ausencia de evidencia como incumplimiento |
| P2 pidió información financiera y temporal | Acceso visible a Presupuesto y plazos | Integración prevista; fuentes oficiales todavía pendientes |
| P2 señaló la importancia del móvil | Distribución adaptable y contenido apilado cuando falta ancho | Adaptación visual implementada; desempeño y tareas móviles pendientes |

## Por qué hay tres modos de consulta

**Un día** responde a qué se observa en una fecha concreta. El carrusel permite explorar las tomas de ese día y el resumen organiza la muestra disponible. Las flechas del filtro recorren días con análisis, no necesariamente días consecutivos del calendario.

**Un mes** permite consultar un período sin repetir la búsqueda diaria. El resumen combina los registros disponibles y las fotografías son representativas. La etiqueta de muestra parcial y la cobertura son importantes: tres días analizados no representan todos los días del mes.

**Comparar** permite elegir dos momentos y sus fotografías. Reemplazó temporalmente la consulta por rango para concentrar la funcionalidad en una tarea explícita. La fecha inicial debe ser anterior a la posterior y las opciones corresponden a días con fotos analizadas. Elegir una hora cambia la toma de ese día, no la fecha.

Esta separación organiza tres preguntas diferentes. No significa que una prueba haya demostrado que tres pestañas sean la solución óptima; su comprensión será parte de la siguiente evaluación.

## Filtros y coherencia de navegación

Mantuve los filtros de período y fechas en la parte superior, antes de la evidencia que modifican. Devolver las fechas del comparador a esa misma barra evitó tener reglas de ubicación distintas entre modos. Los selectores de hora quedaron sobre cada imagen porque modifican una toma concreta.

La selección activa es visible y los controles conservan nombres y estilos estables. Cambiar entre Deslizador y A la par mantiene las fotografías elegidas. El acceso al último registro permite recuperar un punto de partida, cuando corresponde.

Esta organización busca una secuencia estable y reduce la necesidad de recordar dónde se encuentra cada control.

## Fotografías y reproducción

Las flechas, reproducción, contador y ampliación del carrusel están dentro del visor. Los agrupé con la fotografía para mostrar qué contenido controlan y ahorrar altura. Los controles tienen fondo oscuro para distinguirse sobre imágenes variables.

Conservé el encuadre completo en proporción 4:3; recortar para rellenar podría ocultar elementos relevantes. Ajusté el ancho del contenedor para evitar franjas y controles fuera de la foto.

La reproducción se inicia manualmente, puede pausarse y cambia cada dos segundos; con preferencia de movimiento reducido, cada cinco. La rapidez actual requiere comprobarse con usuarios. La existencia de una pausa no garantiza por sí sola toda la accesibilidad de la reproducción.

## Comparador y distribución de las descripciones

En **Deslizador**, el escritorio amplio utiliza tres espacios: descripción inicial, visor central y descripción posterior. Aproveché las zonas laterales para evitar una columna larga debajo de una foto pequeña y mantener cada explicación cerca de la evidencia. En pantallas menores, las descripciones pasan debajo.

En **A la par**, las fotos se muestran simultáneamente y sus descripciones quedan debajo de cada una. Esta vista permite inspeccionar ambas completas sin arrastrar. El deslizador resulta especialmente útil cuando los encuadres son semejantes; si cambian, no debe sugerir una correspondencia exacta.

El círculo central permite arrastrar con puntero o tacto y también operar con teclado. La barra inferior ofrece una alternativa y mantiene el ancho del visor. La ampliación permanece en Deslizador y en el carrusel diario; se retiró de A la par.

Las etiquetas oscuras reúnen fecha y hora y permiten elegir la toma, eliminando selectores externos redundantes. Cada descripción tiene su propio botón de observaciones para consultar solo la foto relevante.

## Jerarquía de botones y detalles

Los controles de modo seleccionado usan el acento de la paleta; los botones de **Presupuesto y plazos** y **Observaciones** comparten una apariencia secundaria, con fondo claro y borde suave. No tienen estilos arbitrariamente distintos: se diferencian de la selección principal porque abren información complementaria.

La intención es que las fotos y los resúmenes sean el foco, manteniendo accesibles los detalles. Las iteraciones de bordes más oscuros fueron revertidas por resultar demasiado marcadas. Esa preferencia visual no sustituye comprobar contraste, foco y reconocimiento de los botones.

El título de la obra identifica el contexto. El acceso contractual se compactó y en móvil queda debajo, evitando comprimir el nombre. Las ventanas se ajustaron al contenido y mantienen fondo blanco; el efecto de vidrio probado se descartó.

## Minimalismo e identidad visual

Conservé una base clara, separadores discretos, una tipografía consistente y acentos limitados. El fondo arquitectónico es decorativo y generado; no representa una fotografía verificada ni evidencia de la obra. Su intensidad busca acompañar sin competir con el contenido. Las fotografías de análisis no se tiñen con las paletas.

La sección de comentarios simulados se retiró para cerrar la página de forma limpia y concentrarla en la consulta. No afirmo que esa retirada responda a un hallazgo de las pruebas. La aclaración sobre los límites de las fotografías y el footer permanecen visibles. El enlace de revisión de muestra se conserva temporalmente para pruebas.

## Principios utilizados como guía

Relacioné estas decisiones con las heurísticas de Nielsen [1]:

- **Visibilidad del estado**: modo activo, fecha, contador y cobertura visibles.
- **Correspondencia con el mundo real**: fechas y lenguaje ciudadano; simplificación técnica aún pendiente.
- **Control y libertad**: pausar, cambiar vista y cerrar ventanas.
- **Consistencia**: filtros arriba y acciones equivalentes con estilos comunes.
- **Prevención de errores**: ordenar las fechas y limitar opciones a evidencia disponible.
- **Reconocimiento**: etiquetas visibles en lugar de exigir recordar selecciones.
- **Flexibilidad**: dos formas de comparar y controles alternativos.
- **Minimalismo**: priorizar información útil para la tarea.

También apliqué **divulgación progresiva** [2]: las observaciones y la cobertura detallada se abren cuando se necesitan. La proximidad entre controles y contenido, la alineación y la jerarquía visual son criterios de composición que orientan el agrupamiento; no los presento como resultados experimentales.

## Accesibilidad y trazabilidad

Se incorporaron etiquetas accesibles, estados de selección, foco visible, controles de teclado para el deslizador y ventanas con cierre. Se realizaron comprobaciones puntuales y simulaciones visuales. Queda por auditar el recorrido completo con teclado y lector de pantalla, el contraste de todas las paletas, los tamaños táctiles, la adaptación móvil y los cambios de estado.

Una herramienta automática no debe ignorarse ni tomarse como certificación: cada aviso requiere verificar el elemento, su estado y los colores reales. Referencia para contraste de controles: W3C [3].

Las 36 imágenes originales inspeccionadas no contienen fecha EXIF detectada; la interfaz usa fecha y hora del nombre del archivo como referencia, con zona horaria no confirmada. Los 35 análisis válidos de la muestra continúan pendientes de revisión humana. La presencia de personas o maquinaria no demuestra operación, cumplimiento de seguridad ni avance físico.

## Qué falta comprobar

1. Revisar la precisión y el lenguaje de los resúmenes, agrupando contenidos cuando ayude a leerlos.
2. Validar accesibilidad en todas las vistas y paletas, sin cambiar la apariencia salvo un problema comprobado.
3. Repetir tareas de consulta diaria, mensual y comparación con usuarios; registrar éxito, errores, ayuda requerida y comprensión de los límites.
4. Incorporar presupuesto, plazos y responsables con documentos oficiales y fechas de actualización.
5. Actualizar el informe académico y sus anexos con la versión final: sus capturas anteriores no reflejan todos los cambios posteriores.

Doy por cerrada provisionalmente la fase visual. Mantengo el diseño aprobado y concentro el siguiente trabajo en información y validación funcional.

## Referencias

[1] Nielsen Norman Group. [10 Usability Heuristics for User Interface Design](https://www.nngroup.com/articles/ten-usability-heuristics/).

[2] Nielsen Norman Group. [Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/).

[3] W3C. [Understanding SC 1.4.11 Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).

Estas fuentes orientan el razonamiento; ninguna establece que esta distribución concreta sea obligatoria ni valida el mockup sin evaluación.
