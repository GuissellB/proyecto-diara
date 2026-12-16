# Cómo funciona dIAra

dIAra organiza fotografías de obras públicas para responder tres preguntas. **¿Qué actividad se observó durante el día? ¿Cómo evolucionó la obra durante el mes? ¿Qué cambió entre dos momentos concretos?** Cada descripción puede contrastarse con las fotografías que la sustentan.

[Abrir la aplicación](https://diara-consulta-de-obras.emeraldcharm.chatgpt.site) · [Consultar los controles técnicos](../operacion/MANUAL.md#calidad) · [Ver las decisiones de diseño](DECISIONES_UX_UI.md)

## Arquitectura

![La cámara envía fotos a Drive. El equipo local prepara los datos, realiza los análisis autorizados y exporta una copia para la web.](diagramas/arquitectura.svg)

La solución separa tres tareas para que el público pueda consultar la obra aunque el equipo que procesa las fotos esté apagado o el servicio de inteligencia artificial esté temporalmente fuera de servicio.

| Parte | Función | Motivo de la decisión |
|---|---|---|
| Captura y origen | Una cámara toma fotografías. Un programa de Google llamado Apps Script las organiza en Drive. | Se aprovecha la fuente que ya utiliza la institución y se conserva el origen de cada toma. |
| Aplicación de trabajo | Un programa en Python prepara las imágenes, registra controles y permite revisar alertas. Las consultas autorizadas a Gemini se realizan desde este entorno. | El equipo conserva el control de las imágenes, las decisiones y el consumo de IA. |
| Consulta ciudadana | El navegador muestra una copia publicada con fotografías, fechas y análisis guardados. | Las personas pueden explorar la información sin credenciales de Drive ni de Gemini. |

**Dónde queda la información.** Cada proyecto tiene sus fotografías y sus archivos de datos. El inventario relaciona cada foto con su procedencia y versión. Las mediciones, las decisiones humanas y los análisis se guardan en registros separados en formato JSON, un archivo de texto organizado por campos. Esta solución permite operar el prototipo en un equipo sin administrar una base de datos.

**Cómo se consulta.** En la instalación local, el navegador pide los datos de la obra al servidor de esa computadora. En la web pública, lee los archivos que se prepararon para la publicación. En ambas versiones, cambiar de fecha recupera información disponible sin generar un análisis nuevo.

## Calidad

![La sincronización reutiliza los controles vigentes, procesa las novedades y dirige las alertas a revisión.](diagramas/calidad.svg)

**La limpieza es incremental.** Cada vez que se inicia la sincronización se revisa el inventario de Drive. Se puede volver a leer la lista completa y descargar únicamente lo que haga falta. Para decidir qué se aprovecha se comprueban la versión de origen, el contenido de la copia y las reglas aplicadas. Si falta una copia preparada, se intenta regenerarla desde el original disponible.

| Decisión | Criterio | Consecuencia |
|---|---|---|
| ¿Se puede utilizar el archivo? | Se comprueba que tenga contenido, se pueda abrir y tenga una referencia de fecha útil. | Un archivo ilegible queda pendiente de recuperación. Una vista previa ausente también puede deberse a que falta la copia local. |
| ¿Aporta una toma distinta? | Se compara la huella digital, un código calculado a partir del contenido. | Entre copias idénticas se conserva una para la galería. Se corrige la orientación sobre una copia para mantener intacto el original. |
| ¿Se distingue la obra? | Se miden luz, contraste, nitidez y resolución. Algunas señales son informativas y otras requieren revisión. | El equipo puede inspeccionar la imagen y confirmar si debe permanecer en la galería. |
| ¿Sirve para comparar? | Se revisa si ambas fotografías muestran el mismo sector. | Dos fotos válidas por separado pueden permitir solo una comparación parcial. |

**Quién decide.** Las herramientas de imagen, entre ellas OpenCV, aportan mediciones. El equipo definió los umbrales de alerta. La prueba adicional de encuadre se aplicó por separado al material del piloto. Gemini también puede advertir limitaciones al comparar un par. Las decisiones manuales se guardan al confirmar la selección en Calidad.

Una foto excluida deja de participar en la galería y en futuras muestras. Si era parte de un análisis, se comprueba si ese resultado sigue siendo válido. La falta de evidencia puede dejar un resumen pendiente y por sí sola no permite concluir que la obra estuvo inactiva.

[Tabla de umbrales, origen de las alertas y tratamiento de cada caso](../operacion/MANUAL.md#calidad)

## Muestras

![El día usa hasta seis fotos, el mes hasta ocho más los textos diarios vigentes y la comparación dos fotografías exactas.](diagramas/muestras.svg)

**La galería y el análisis tienen alcances distintos.** En la vista diaria se pueden recorrer todas las fotos disponibles de la jornada. En la mensual se presenta una toma representativa por día y cámara. Para redactar cada resumen se selecciona una cantidad limitada de imágenes. La cifra que aparece junto al resumen indica cuántas se utilizaron realmente.

### Cómo se seleccionan las fotos

1. **Día.** Se agrupan las fotografías aptas de la misma cámara y se ordenan por hora. Se conservan los extremos y se buscan las tomas más cercanas a intervalos iguales hasta completar seis. Si hay menos, se aprovechan las aptas disponibles. Así se evita que una hora con muchas fotos domine el relato.
2. **Mes.** Se reservan la primera y la última fecha disponibles. Se priorizan los días con cambios visibles, luego los que muestran actividad y después los intervalos con menos cobertura. Se elige una toma por fecha hasta completar ocho. Se añaden **todos los textos diarios vigentes** de esa cámara y ese mes, incluso los de días sin una foto seleccionada para el resumen mensual.
3. **Comparación.** Se utilizan las dos tomas elegidas por fecha y hora, aunque no hayan formado parte de las muestras diarias. Los dos resúmenes del día podrían referirse a otras horas y por eso se requiere una consulta independiente.

Los límites de seis y ocho equilibran cobertura y consumo. Una actividad breve puede ocurrir entre tomas. También puede haber períodos con análisis anteriores de menor tamaño o cobertura parcial. La aplicación permite volver a las fotos para comprobar lo que se describe.

### Qué se pide a la inteligencia artificial

Las instrucciones de cada consulta se denominan *prompts*. El modelo principal del piloto fue Gemini 3.5 Flash Lite. Se solicita una narración breve en lenguaje cotidiano, vinculada a las fotografías que aportan evidencia.

| Consulta | Prioridad del relato | Límite de interpretación |
|---|---|---|
| [Diaria](../../prompts/diario.txt) | Describir las tareas observables, en qué sector ocurren y cómo varían durante el día. | La presencia de una máquina por sí sola no demuestra que estuviera trabajando. |
| [Mensual](../../prompts/mensual.txt) | Explicar la secuencia de actividades y qué cambios permanecen al cierre del período. | Se distingue el trabajo temporal de una modificación visible de la construcción. |
| [Entre dos fotos](../../prompts/comparacion.txt) | Explicar el estado inicial y el posterior del mismo sector. | Si cambia el ángulo, solo se describen las zonas que pueden contrastarse. |

La obra es el tema principal. Materiales, equipos y circulación se mencionan cuando ayudan a explicar una intervención. La revisión del formato de respuesta comprueba que las referencias sean utilizables. La exactitud de la interpretación requiere contraste con las imágenes. El avance visible no certifica un porcentaje de ejecución contractual.

### Por qué se guardan las comparaciones

![Si el par ya existe se recupera la respuesta. Si falta se puede comparar visualmente y en local solicitar un análisis nuevo.](diagramas/comparacion.svg)

El comparador abre los extremos disponibles. Al cambiar una fecha u hora se busca una coincidencia para esas dos fotografías y sus versiones. Solo en la aplicación de trabajo se ofrece **Analizar cambios con IA** para un par pendiente. Si hay un error, la comparación visual sigue disponible. El resultado válido se conserva para consultas posteriores.

**Cómo se limita el consumo.** La limpieza se realiza localmente. Se eliminan duplicados de la selección, se preparan copias de tamaño limitado y se agrupan las tomas de cada período en una solicitud por cámara. Se reutilizan resultados vigentes, se limita la extensión de la respuesta y se evitan todas las combinaciones posibles de pares. Cada reintento puede consumir cuota. El ahorro exacto en dinero o unidades de procesamiento no se midió.

## Operación

El flujo se inicia desde la computadora de trabajo. La reutilización incremental ya funciona. La ejecución periódica sin intervención y la publicación automática son propuestas para una siguiente etapa.

| Etapa | Funcionamiento actual | Automatización propuesta |
|---|---|---|
| Incorporación | Se inicia la sincronización de la obra configurada. | Programar una ejecución por obra y cámara al cierre del día. Evitar que dos ejecuciones se superpongan. |
| Calidad | Se calculan controles y se confirman las decisiones de revisión. | Notificar archivos faltantes, cambios de encuadre y alertas sin resolver. Mantener la decisión humana en casos dudosos. |
| Análisis | Se revisan las solicitudes previstas y se autorizan los lotes. | Establecer cuotas, reintentos limitados y recuperación de pendientes. Al cierre del mes, comprobar la cobertura diaria antes de resumir. |
| Difusión | Se revisa y publica una copia de consulta. | Generar una versión candidata, verificar enlaces y permisos y conservar la versión anterior para recuperarla si hay fallos. |

Para una operación con varias personas convendría centralizar los registros y permisos en una base de datos y mantener las imágenes en almacenamiento privado. La institución debería identificar cada cámara, documentar la zona horaria, avisar de reubicaciones y separar el permiso de lectura del permiso de publicación.

[Procedimiento de ejecución y recuperación de pendientes](../operacion/MANUAL.md#operación) · [Conexión a Drive](../operacion/DRIVE.md)

## Publicación

La web es **estática e interactiva**. El público puede cambiar fechas, reproducir fotos y consultar comparaciones guardadas. Lo publicado corresponde al momento en que se generó la copia. Los cambios locales llegan al público después de una nueva exportación y publicación.

El repositorio incluye una muestra pequeña para probar el código sin credenciales. El conjunto ampliado se conserva en el equipo de trabajo. La publicación incluye copias de consulta y los datos necesarios para navegar. Las claves y las herramientas internas de revisión quedan fuera.

[Cómo exportar y publicar](../operacion/MANUAL.md#publicación) · [Protección de datos](../operacion/SECURITY.md)

## Pruebas

Se comprueban por separado el funcionamiento del programa, la cobertura de datos y la interpretación de la evidencia. Las pruebas automáticas verifican reglas del sistema. El recorrido en navegador permite comprobar las vistas y sus controles. La calidad narrativa debe revisarse frente a las fotografías. Estas comprobaciones técnicas no sustituyen una prueba de usabilidad con personas.

[Resultados y cobertura por obra](../operacion/MANUAL.md#cobertura) · [Pruebas reproducibles](../operacion/MANUAL.md#pruebas) · [Contexto institucional](RESPUESTAS_CGR.md)

## Un ejemplo de principio a fin

En mayo de 2026, en la Escuela de Limoncito, se seleccionaron seis fotos de cada uno de los 31 días. Las consultas diarias utilizaron 186 imágenes en total. Para el mes se hizo una consulta independiente con **ocho fotos y los 31 textos diarios**. Las ocho fotografías podían coincidir con las ya utilizadas. El relato mensual quedó guardado para su lectura sin repetir la consulta. Si se eligen dos horas concretas en el comparador, se busca el resultado de ese par por separado.

[Volver al inicio](../../README.md)
