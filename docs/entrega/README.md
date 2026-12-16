# dIAra · Guía de datos, análisis y operación

[Abrir la consulta pública](https://diara-consulta-de-obras.emeraldcharm.chatgpt.site) · [Instalar la aplicación](../../README.md) · [Acceso a Drive](../DRIVE.md) · [Protección de datos](../SECURITY.md)

La web muestra fotografías y resultados guardados. Para comprobar una descripción, abrir **Consultar evidencias** y elegir una etiqueta. Para generar o corregir resultados se usa la instalación de trabajo. La web y el repositorio se actualizan por separado.

[Calidad](#calidad) · [Selección e IA](#muestras) · [Operación](#operación) · [Publicación](#publicación) · [Pruebas](#pruebas)

## Alcance de la versión publicada

**Lectura rápida del corte del 16 de diciembre de 2026**

| Obra | Inventario local | Fotos en galería | Días con fotos | Diarios guardados | Mensuales vigentes | Pares guardados |
|---|---:|---:|---:|---:|---:|---:|
| Escuela de Limoncito | 2.158 | 2.143 | 77 | 77 | 4 de 4 | 6 |
| Puente María Aguilar | 1.336 | 984 | 156 | 53 | 5 de 7 | 6 |
| Total | 3.494 | 3.127 | 233 | 130 | 9 de 11 | 12 |

Los días se suman por obra. El inventario del puente es una muestra del origen. De los 3.494 registros locales, 363 quedaron fuera por revisión, 3 están pendientes por archivos vacíos y 1 es duplicado. Las 3.127 fotos disponibles no fueron todas enviadas a Gemini. La disponibilidad de fotos, la detección de actividad y el avance físico son tres cosas distintas.

## Calidad

```mermaid
flowchart LR
 A[Cámara ESP32] --> B[Apps Script]
 B --> C[Drive por proyecto y fecha]
 C --> D[Inventario y versiones]
 D --> E[Original local]
 E --> F{¿Se puede leer?}
 F -->|No| G[Recuperar otra copia]
 F -->|Sí| H[Medir, orientar copia y buscar duplicados]
 H --> I{¿Hay impedimento?}
 I -->|Sí| J[Revisión técnica]
 I -->|No| K[Galería]
 J -->|Válida y disponible| K
 J -->|No válida| L[Conservar fuera de galería]
 K --> M[Muestra para análisis]
```

**Procedencia.** Según las [respuestas de la Contraloría](../RESPUESTAS_CGR.md), la cámara transmite por WiFi a Apps Script, que dirige la foto a Drive. La frecuencia depende del proyecto. El nombre contiene la fecha de captura. En dIAra se guarda el proyecto, cámara si se conoce, archivo, origen, fecha de referencia, versión y estado. Una fecha de carpeta sirve de referencia cuando falta la del archivo, pero no inventa una hora. No se presupone la zona horaria de captura.

**Alcance real.** En Limoncito se trabajó con el inventario de 2.158 archivos del período. Para el puente, el inventario de origen tenía 21.644 fotos en 164 carpetas de fechas. Para cubrir siete meses sin descargar todo, en la preparación del piloto se tomaron hasta ocho posiciones espaciadas de cada día y se integraron tomas previamente revisadas. Quedaron 1.336 registros locales. El piloto del puente fue una preparación específica. Ejecutar la sincronización ordinaria del proyecto activo no reproduce por sí solo ese recorte.

## Qué mide cada control

Se mide la imagen completa del original antes de redimensionarla. Se usan Pillow para abrir y orientar, NumPy para las estadísticas de luminosidad y OpenCV para el Laplaciano. **El equipo definió las reglas de decisión.** Las bibliotecas aportan mediciones. Los umbrales son operativos, específicos de esta prueba, sin valor de norma oficial.

| Control | Qué se busca y criterio | Qué se hace y por qué |
|---|---|---|
| Integridad | Archivo de 0 bytes o error de lectura o decodificación | Se retiene. Solicitar otra copia. Una vista previa ausente por sí sola también puede deberse a que falta la copia local. |
| JPEG incompleto | El decodificador informó un segmento incompleto en la comprobación complementaria | Puede existir una copia visible. Revisar si la zona afectada oculta información útil. |
| Duplicado | Huella SHA-256 idéntica del contenido | Una sola copia elegible para evitar contar dos veces el mismo registro. Dos escenas parecidas no son necesariamente duplicados. |
| Fecha | Fecha inválida, ausente o discrepancia registrada con los datos internos EXIF | Resolver antes de ordenar una secuencia. Una hora de recepción no equivale necesariamente a la de captura. |
| Orientación | Giro fijo configurado, orientación EXIF o imagen ya preparada | Se elige un solo método sobre una copia. En estas cámaras se usó giro de 180° donde correspondía. Evita invertir dos veces. |
| Oscuridad intensa | Brillo medio **menor de 20** en escala de 0 a 255 **y** al menos **25 %** de píxeles entre 0 y 5 | Ambas condiciones activan revisión. Una toma nocturna con un frente iluminado aún puede servir. |
| Nitidez | Varianza del Laplaciano inferior a **60**. Estima cuán definidos se ven los bordes | Señal informativa. Una superficie lisa también puede arrojar un valor bajo. |
| Contraste y detalle | Desviación estándar del brillo igual a 0. Para el puente, también contraste menor de **25** y nitidez menor de **15** simultáneamente | Apartar para revisar si se reconoce el frente. La regla combinada depende del perfil del proyecto. |
| Resolución | Ancho menor de **640 píxeles** | Aviso informativo. El alto también se registra. |
| Luz extrema y regiones | Proporción de píxeles entre 250 y 255. Medición adicional de una zona de interés cuando se configura | Describe zonas muy claras. No hay umbral de rechazo automático para este porcentaje. No se configuraron regiones para este corte. |

Ejemplo de la regla de oscuridad del anexo histórico del puente. Una toma con 16,4 de brillo y 43,3 % de píxeles casi negros activó revisión. Otra con 25,6 y 8,7 % continuó. En el ensayo inicial se exploraron 48 casos y se comprobaron 15 adicionales con una revisora. Ese ensayo limitado no mide la precisión general de todos los filtros.

## Prueba complementaria de encuadre con OpenCV

Se trabajó con copias reducidas y referencias visuales de estos proyectos. Las sugerencias quedaron guardadas para su revisión. **Esta prueba retrospectiva no se vuelve a ejecutar automáticamente para toda foto que ingresa.** Sus scripts de experimentación están fuera del flujo estándar.

| Etiqueta | Criterio de la prueba | Interpretación |
|---|---|---|
| Imagen uniforme | Desviación del brillo menor de 1 en 320 × 240 | Posible superficie lisa u obstrucción. |
| Poca luz | Brillo medio menor de 40 en 320 × 240 | Aviso más sensible que oscuridad intensa. Puede aparecer incluso si la toma pasó el primer control. |
| Poco detalle | Menos de 1 % de píxeles con intensidad de borde superior a 45 después de suavizar la copia | Revisar si se reconoce la escena. |
| Vista sin reconocer | Mejor similitud con las referencias de bordes menor de 0,60 | Revisar si es otro ángulo válido. La similitud no representa una probabilidad. |
| Cambio de encuadre | Puntos comunes ORB y ajuste geométrico RANSAC sobre 640 × 480. Desplazamiento de al menos 15 píxeles que se mantiene en las dos tomas siguientes, con diferencias menores de 6 píxeles | Si faltan coincidencias, el resultado es indeterminado. Cambiar la cámara no significa que la obra se haya movido. |

En el puente se detectó un desplazamiento el 16 de enero. También se registró el regreso a otra vista del proyecto el 4 de marzo. Una vista puede servir individualmente y ser inadecuada para comparar con otra. La etiqueta «cielo raso» procede de una revisión de contenido guardada. Ver un interior puede ser pertinente en un edificio y ajeno al puente. Las limitaciones de **dos fotografías concretas** proceden de las comparaciones de Gemini.

Una misma imagen puede tener varias señales. Para que no aparezca varias veces en la bandeja se prioriza escena ajena, sugerencia complementaria, poco detalle, oscuridad intensa y otros casos. El conteo de avisos históricos incluye decisiones ya resueltas. Por eso 314 etiquetas de poca luz y 277 señales de oscuridad no son 591 fotos.

En **Calidad**, abrir el proyecto, filtrar, mirar la vista previa y las métricas, seleccionar una foto o todo el conjunto filtrado y comprobar el número en el diálogo. Solo al confirmar se guarda la decisión. Las copias sin contenido verificable no se pueden aprobar desde la bandeja. Una toma marcada como no válida deja de alimentar galería y muestras. Puede quedar un análisis pendiente si cambia su evidencia. Se puede deshacer la decisión. Si cambia la versión, se comprueba de nuevo su vigencia.

**Rastro en el código.** [Inventario](../../pipeline/inventory.py), [ingesta](../../pipeline/ingestion.py), [mediciones](../../pipeline/quality_core.py), [validación de escena](../../backend/scene_quality.py), [clasificación y decisiones](../../backend/frame_review.py) e [informe técnico](../../pipeline/quality_report.py). Las sugerencias y decisiones se conservan por separado en `data/analysis/frame-suggestions.json` y `data/analysis/frame-decisions.json`.


## Muestras

## Cómo se limita el consumo de Gemini

Un *token* es una unidad que el modelo usa para procesar texto o imágenes. La decisión de arquitectura fue separar la preparación, el análisis y la consulta pública.

- **Antes de enviar.** Se revisan los archivos en el equipo, se apartan los duplicados y las tomas que no cumplen los controles, y se preparan copias JPEG de hasta 1.600 píxeles por lado. Se seleccionan hasta 6 fotos por día y cámara.
- **Al consultar.** Una solicitud por período y cámara reúne las fotos, el resumen y las observaciones por toma. Para el mes se usan hasta 8 fotos y los textos diarios disponibles. Así se evita reenviar todas las imágenes del mes. Se pide un relato breve, con un formato de respuesta definido y un límite de salida.
- **Al volver.** Se reutilizan los resultados vigentes. Solo se solicita una comparación nueva para las dos fotos elegidas, sin generar todos los pares posibles. La web publicada lee lo guardado.

El plan previo y los límites por lote acotan las solicitudes. Espaciarlas ayuda con la cuota por minuto. Cada reintento puede consumir cuota. **No se midió un porcentaje de ahorro en tokens ni en dinero.** La reducción del tamaño de las fotos de la web sirve para la descarga del visitante.

La primera selección de hasta cuatro candidatas por día y cámara durante la preparación es distinta de la selección para IA. La galería diaria incluye todas las tomas disponibles. En la mensual se presenta una por día y cámara, con preferencia por la del análisis. Para ver otras horas, volver al día.

```mermaid
flowchart TD
 A[Fotos aptas del proyecto y cámara] --> B[Galería diaria completa]
 A --> C[Hasta 6 por jornada]
 C --> D[Una consulta diaria]
 D --> E[Texto diario y evidencias por foto]
 E --> F[Todos los textos diarios vigentes del mes]
 A --> G[Hasta 8 fechas del mes]
 E -->|Priorizar cambios y actividad| G
 F --> H[Una consulta mensual independiente]
 G --> H
 H --> I[Relato del mes y avance visible]
 B --> J[Elegir 2 tomas exactas]
 J --> K{¿Hay comparación guardada?}
 K -->|Sí| L[Leer el resultado]
 K -->|No| M[Comparar visualmente]
 M -->|Solo local y por solicitud| N[Enviar el par y guardar si es válido]
```

## Cómo elegimos cada toma

**Día.** Se ordenan las fotos aptas con hora de una misma cámara. Se buscan los extremos y las tomas más cercanas a intervalos iguales de tiempo entre ellos, sin repetir. Si hay seis o menos se aprovechan las disponibles que cumplen los filtros. Se descartan imágenes sin contraste útil. Es diferente del espaciado por índice de la preparación, que usa `round(i × (N − 1) / (k − 1))` cuando se eligen varias posiciones. Una hora con muchas capturas no debe dominar el resumen. Pueden perderse actividades breves entre tomas.

**Mes.** Se reservan los extremos del período disponible. Después se priorizan fechas con cambios constructivos identificados, luego jornadas con actividad y se completan los huecos temporales más grandes. Se prefiere una toma que sustente la observación o una cercana a las 13 horas. Además se agregan como contexto los textos diarios vigentes de ese mes y cámara, incluso de días sin foto mensual seleccionada. La cobertura depende de lo efectivamente procesado. Si faltan textos o fechas, la interpretación tiene ese límite.

**Ejemplo real de mayo en Limoncito.** 31 días × 6 fotos dieron 186 imágenes en las consultas diarias. Para el mes se adjuntaron 8 imágenes y los 31 textos diarios. Son 194 envíos de imagen contando repeticiones. Desde cero, sin errores ni reutilización, serían 31 consultas diarias y una mensual. Las 8 fotos del mes pueden provenir de las 186. No hay 194 fotos necesariamente distintas. El tamaño de muestra es una decisión práctica del piloto, sin garantía estadística de detectar cada evento.

## Qué se pregunta y por qué se separan las consultas

El modelo principal del piloto es **Gemini 3.5 Flash Lite**. Las instrucciones completas están en `prompts/`. Los ejemplos siguientes explican su intención y no son citas de respuestas.

| Vista y archivo | Pregunta | Cómo se evita exagerar |
|---|---|---|
| Diario · `diario.txt` | ¿Qué actividad se ve a lo largo de la jornada? | Si la excavadora cambia de posición se puede describir el desplazamiento aparente. Una toma aislada de la máquina solo demuestra presencia. |
| Mensual · `mensual.txt` | ¿Qué ocurrió al inicio, durante y al final del período? ¿Qué cambio permanece? | Distinguir una cuadrilla que aparece en un sector de una superficie que luego se observa cubierta. Evitar atribuir una técnica concreta o declarar la obra terminada sin evidencia. |
| Comparador · `comparacion.txt` | ¿De qué estado visible se pasó a cuál, en el mismo sector? | Comparar solo los elementos comunes. Si gira la cámara, lo que sale del cuadro no necesariamente desapareció de la obra. |

`avance.txt` y `materiales.txt` ayudan a distinguir cambios permanentes, elementos auxiliares y actividad temporal. La construcción guía el relato. Se mencionan materiales, equipos o circulación solo si ayudan a entender la intervención. Una fila de automóviles particulares no prueba trabajo de obra. La consigna reduce errores, pero las respuestas pueden mencionar tránsito irrelevante o confundir equipos.

**Por qué guardar un par aparte.** Dos resúmenes diarios pueden basarse en horas que no coinciden con las dos fotografías elegidas. El comparador abre los extremos disponibles, permite cambiar fecha y hora e incluso comparar el mismo día. Comprueba primero si existe un resultado para esas dos tomas. Solo en la aplicación local, con autorización y cuota, el botón de análisis envía las dos imágenes de un par pendiente. Mover el deslizador, navegar o volver a una pareja guardada no consume cuota. En la copia pública se mantiene la comparación visual y la lectura de los pares guardados.

## Cómo se conserva la evidencia

1. Se relacionan los identificadores de las tomas con las fechas reales y su orden. El modelo devuelve datos estructurados. Se comprueban formato y referencias antes de asociarlos. Esto no valida la exactitud de la interpretación.
2. Se guardan los períodos en `data/analysis/periods.json` y los pares en `data/comparisons.json` dentro del ámbito de datos correspondiente. El puente ampliado tiene su propio directorio. Los originales, intentos y detalles técnicos permanecen en el entorno de trabajo.
3. El sistema contrasta la muestra, contenido, proyecto, cámara, período, modelo, instrucciones y contexto según el tipo de análisis. La compatibilidad con versiones anteriores se registra en `prompts/compatibilidad.json`. Un cambio de foto o de contexto puede dejar un resultado pendiente. No se debe reutilizar un texto de otra muestra solo porque coincidan las fechas.
4. El visor permite abrir **Avance visible** y **Consultar evidencias**. Los números de las etiquetas cuentan fotos donde se identificó un elemento. No equivalen al número de máquinas distintas. El rango de personas corresponde a capturas individuales.

El plan se construye en [backend/period_analysis.py](../../backend/period_analysis.py) y la solicitud en [pipeline/period_analysis.py](../../pipeline/period_analysis.py). La muestra del repositorio conserva las respuestas que consume el visor y los conteos de uso. Los detalles de reintentos y las copias de trabajo se mantienen fuera de la entrega. Los identificadores de Drive siguen presentes en la muestra. Para divulgar la consulta usar la exportación web.

## Operación

## Para mostrar la aplicación sin alterar la carga

En la computadora que tiene los datos, abrir **PRESENTAR_DIARA.cmd** y dejar la consola abierta. El catálogo, la galería y las comparaciones guardadas se consultan con la información local. No hace falta sincronizar ni tener saldo de IA para leerlas. La alternativa con el entorno Python activo es `python -m backend.server --presentation --port 8765 --open-browser`.

Un clon del repositorio contiene ejemplos. Las carpetas de trabajo con miles de imágenes y resultados no viajan con Git. El puente ampliado se lee de `data/proyectos/puente-maria-aguilar/`. Si falta, se ve una muestra pequeña. Para reproducir la demostración exacta, usar la copia web del corte o su ZIP.

## Para operar desde la raíz del repositorio

Entorno Windows con Python 3.12. Hacer una copia de seguridad de la configuración, manifiestos, fotos, decisiones y análisis antes de cambiar la fuente o el alcance. Las claves, los permisos de Drive y la configuración de cuentas se gestionan fuera del código. Ver la [instalación del proyecto](../../README.md).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pipeline analyze-periods --status
.\.venv\Scripts\python.exe -m pipeline analyze-periods --project puente-maria-aguilar --camera "sin identificar" --status
.\.venv\Scripts\python.exe -m pipeline analyze-periods --day 2026-05-17 --month 2026-05 --plan
```

Para los comandos abreviados que empiezan por `python` en la tabla, usar `.\.venv\Scripts\python.exe` si el entorno no está activo. Para conectar la cuenta, consultar la [guía de Drive](../DRIVE.md).

Los dos estados y el plan leen lo disponible. El plan permite comprobar las fechas y el número de solicitudes antes de enviar fotos. Para operar otra cámara hay que usar la identificación real del inventario. «sin identificar» es el valor usado por esta carga del puente.

| Paso | Acción | Comprobación antes de seguir |
|---|---|---|
| 1. Origen | Configurar la carpeta del proyecto activo y los meses de ingesta. Ejecutar `python -m pipeline sync-drive --inventory-only` con el entorno activado. | Requiere acceso a Drive y actualiza el inventario local. Inspeccionar fechas, total, versiones y carpetas no leídas. No descarga todos los archivos. |
| 2. Preparar | `python -m pipeline sync-drive --max-images 50` para limitar la corrida. El inicio normal `INICIAR_DIARA.cmd` también prepara la fuente activa. | Comprueba descargas, reutilizaciones, errores, duplicados, fechas y copias listas. El límite de 50 no selecciona una muestra representativa de cada mes. |
| 3. Revisar | Abrir Calidad e Informe técnico del proyecto en el servidor local. | Resolver alertas con evidencia y confirmar la selección. Conservar originales. Revisar el conteo tras el cambio. |
| 4. Planificar | `.\ANALIZAR_IMAGENES.cmd --status` y luego `.\ANALIZAR_IMAGENES.cmd --plan`. | Verificar que las muestras coinciden con la cámara y el mes, y que la cuota alcanza. |
| 5. Analizar | Solo con autorización y clave operativa, comprobar el nivel de facturación en AI Studio y registrar `.\ANALIZAR_IMAGENES.cmd --confirm-free-tier`. Para una corrida limitada usar `.\ANALIZAR_IMAGENES.cmd --max-days 7 --max-requests 12`. | La confirmación local dura 24 horas. No consulta la facturación real. El ejecutable puede preparar la fuente antes de analizar. Revisar intentos, respuestas, consumo informado y pendientes. |
| 6. Verificar y publicar | Volver a consultar el estado, navegar por los días, meses y pares, y [generar otra copia de consulta](#publicación). | Conservar la última versión buena hasta comprobar que el nuevo corte abre y contiene las fotos y relatos correctos. |

Los comandos de Drive y análisis real son instrucciones de operación. No se necesitan para la exposición. `ingestion.months` vacío incluye todos los meses en alcance. El tamaño de lote interno de 50 no limita el total de una sincronización sin tope. No apuntar la configuración de una obra a la carpeta de otra. La carga ampliada del puente fue un recorte especial, no una segunda fuente programada.

## Cómo comprobamos que la limpieza es incremental

En una sincronización real de Limoncito se volvió a leer el inventario de Drive. Este es el resultado de esa ejecución, antes de decidir qué imágenes se muestran en la galería.

| Qué se contó | Resultado | Qué significa |
|---|---:|---|
| Archivos en el inventario | 2.158 | Se comprobó qué había en la fuente. |
| Evaluaciones reutilizadas | 2.147 | Seguían vigentes. No hizo falta medir de nuevo esas fotos. |
| Archivos procesados | 11 | Hubo 11 descargas. El registro no indica que los 11 fueran nuevos ni que todos fueran aptos. |
| Controles pendientes de ejecutar | 0 | Todos tenían un resultado, incluso los que requerían revisión. |
| Consultas a Gemini | 0 | La limpieza ordinaria se realiza en el equipo. |

El registro local `data/ingestion-report.json` incluye `quality_run.reused` (mediciones reutilizadas) y `quality_run.processed` (archivos procesados). Sumar ambos permite comprobar el total de esta ejecución. La prueba complementaria de OpenCV y el recorte del puente se hicieron por separado.

En las [pruebas de sincronización](../../tests/test_ingestion.py) se simula una primera carga de cinco imágenes, se repite sin cambios y se añade una sexta. Las descargas son **5, 0 y 1**. Otra prueba limita la preparación a dos fotos por ejecución y completa cinco en tres pasos de **2, 2 y 1**.

**Cuándo se vuelve a trabajar.** Se compara la versión de origen y se verifica la copia local mediante una huella digital, un código calculado a partir de su contenido. Si cambian las reglas de calidad, la orientación o la versión del archivo, se comprueba qué mediciones se pueden seguir usando. Si falta la copia preparada puede regenerarse desde un original local válido. Una incidencia de descarga se puede retomar al volver a ejecutar la sincronización.

El inventario guarda identidad y versión con datos como ID de Drive, modificación, tamaño y huella disponible. Puede volver a listar carpetas para descubrir cambios y aun así evitar descargar otra vez cada foto. Un listado incompleto no autoriza a borrar lo que faltó. Se distingue entre una ausencia observada y una que no pudo confirmarse. Una copia ausente puede requerir recuperación.

El análisis diario depende de su muestra. El mensual depende además de los textos de contexto. Si se invalida una foto, comprobar qué días, meses y pares quedaron pendientes. El flujo ordinario prioriza días pendientes recientes y prepara meses al completar los días disponibles con una muestra suficiente. La carga piloto contiene también síntesis parciales. Ante un error, el lote puede detenerse. Consultar el estado y volver a planificar permite continuar sin repetir lo vigente.

## Propuesta de automatización para la institución

**Hoy se reutiliza trabajo al ejecutar el proceso. La ejecución periódica y la publicación automática siguen pendientes.** Una persona inicia el proceso, confirma las decisiones, habilita el análisis y controla la publicación. No hay que mantener abierta la web para que un proceso externo haga esas tareas.

| Orden propuesto | Responsable | Condición y respuesta a fallos |
|---|---|---|
| Al cierre de cada jornada | Programador de tareas o servicio institucional | Conexión de solo lectura a Drive, una ejecución por proyecto y cámara, con bloqueo contra solapamientos. Registrar hora, lote y versiones. |
| Tras la descarga | Proceso de calidad | Apartar ilegibles, conservar evidencia y enviar las incidencias a la bandeja. Avisar si una cámara deja de aportar fotos o cambia de encuadre. |
| Tras la revisión | Personal responsable | Confirmar excepciones, registrar motivo y recuperar copias faltantes. No interpretar archivos faltantes como días sin trabajo. |
| Después de la aprobación | Servicio de análisis autorizado | Presupuesto por jornada, límites por minuto y día, y espera creciente con límite para errores temporales 429 o 503. No automatizar la confirmación manual de facturación. |
| Al cierre mensual y si llega una corrección | Servicio de análisis | Recalcular únicamente los períodos afectados. Los pares específicos continúan bajo demanda para evitar generar todas las combinaciones posibles. |
| Antes de difundir | Responsable de publicación | Revisar privacidad, cobertura y enlaces. Publicar una versión completa, registrar fecha y permitir volver a la anterior si falla. |

**Qué pedir al proveedor de datos.** Una carpeta por obra y cámara con ID estable, hora de captura y zona horaria documentadas, orientación definida y aviso de reubicación. Mantener acceso de lectura controlado, política de conservación y una copia de respaldo. Separar el permiso de descarga de la autorización de difusión. Solicitar cronogramas e hitos si en el futuro se pretende contrastar lo visible con avances contractuales.

Los registros se guardan en archivos JSON locales. La publicación puede servirse sin base de datos. Para operar desde varios equipos conviene centralizar versiones, decisiones y permisos, conservar las fotos en un almacenamiento privado y probar cómo recuperar la última versión estable.

## Publicación

## Qué se entrega en cada entorno

| Función | Web de consulta | Aplicación de trabajo |
|---|---|---|
| Buscar obra, filtrar fecha y hora, reproducir y ampliar fotos | Sí | Sí |
| Ver relatos, avance y etiquetas con evidencia disponible | Sí | Sí |
| Comparar dos tomas y abrir pares ya analizados | Sí | Sí |
| Generar una comparación nueva | Solo comparación visual | Por acción explícita con Gemini disponible |
| Cambiar validez, ver controles internos, importar y recalcular | Fuera de la publicación | Herramientas locales con acceso a los datos |

La publicación es **estática e interactiva**. El navegador recibe HTML, estilos, JavaScript, dos archivos JSON y copias WebP que carga al navegar. Funciona aunque la computadora del equipo esté apagada. No necesita Drive, una base de datos ni una clave de IA en el navegador. Una modificación local solo llega al público cuando se genera y publica otro corte.

## Cómo reproducir el sitio

Desde un directorio con la carga completa, el entorno Python del proyecto y una carpeta de destino nueva, ejecutar desde la raíz en PowerShell.

```powershell
.\.venv\Scripts\python.exe scripts/exportar_consulta.py ..\consulta-diara --width 480
.\.venv\Scripts\python.exe -m http.server 8766 --bind 127.0.0.1 --directory ..\consulta-diara
```

Abrir [la portada local](http://127.0.0.1:8766/). Si se usa el archivo **dIAra-consulta.zip**, extraerlo y servir la carpeta que contiene `index.html` con el segundo comando, ajustando la ruta. El ZIP de respaldo conserva copias de hasta 640 píxeles. Abrir el HTML con doble clic puede bloquear la carga del JSON. En el equipo de presentación también se puede usar **PRESENTAR_DIARA.cmd** sin descomprimir nada.

El [exportador](../../scripts/exportar_consulta.py) comprueba el proyecto, conteo, aprobación, duplicados y huella de cada copia. Sustituye los identificadores de imágenes por códigos locales al corte, omite los metadatos EXIF y separa las pantallas de administración. Si falla, no publicar una carpeta incompleta. Se redujo el lado mayor de las copias web a 480 píxeles para conservar todas las fotos dentro del límite de transferencia. Esto reduce detalle al ampliar. Las medidas de calidad se hicieron antes de esa reducción.

Para actualizar el alojamiento, revisar primero que exista permiso para divulgar el contenido, incluidos rostros, placas y textos. Quitar EXIF no oculta lo que aparece en la imagen. Publicar **solo** el contenido de la carpeta generada en un alojamiento estático con `index.html` en la raíz. Mantener la estructura de archivos y conservar el ZIP anterior para reversión. No subir `.secrets`, `data`, credenciales, directorios de trabajo ni registros internos. Probar el enlace sin sesión, revisar ambas obras y registrar la fecha y el responsable del nuevo corte.

**Acceso para la evaluación.** El enlace público permite consultar el corte con un navegador. Para publicar cambios hace falta acceso de administración al alojamiento. El profesor puede revisar el sitio sin tener acceso al repositorio. Para revisar también el código, compartir el repositorio con permiso de lectura o entregar una copia de las fuentes.

**Cómo conservar el sitio al pasar el proyecto al equipo.** Mantener una cuenta de alojamiento administrada por el grupo, un responsable de publicación y una copia de la última exportación estable. El directorio exportado se puede publicar en un alojamiento estático distinto. Si se usa [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits), conviene separar los archivos públicos del código de trabajo. En [Cloudflare Pages](https://developers.cloudflare.com/pages/get-started/direct-upload/) usar Wrangler para este volumen de archivos. Cambiar de alojamiento no programa la ingesta ni activa el análisis en línea.

## Pruebas

Desde la raíz de una copia limpia, con el entorno instalado, ejecutar las pruebas sin usar credenciales reales.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B scripts/check_secrets.py
```

La revisión posterior a la limpieza pasó 134 pruebas. La muestra exportada debe contener 44 fotos de Limoncito y 4 del puente con 2 comparaciones. Estos controles comprueban el software. La exactitud visual del modelo y las pruebas con personas se evalúan por separado.

## Cómo mostrarlo en dos minutos

1. Abrir Escuela de Limoncito, el 2 de julio de 2026. Mostrar la diferencia entre las fotos del día y las que fundamentan el relato. Abrir una etiqueta para ir a las tomas correspondientes.
2. Cambiar al mes de mayo de 2026. Mostrar los 31 días y explicar por qué se enviaron 8 fotos con 31 textos. Abrir **Avance visible**.
3. En Puente María Aguilar, consultar noviembre de 2025. Recorrer momentos de la calzada y contrastar con el relato. La presencia de equipos no prueba por sí sola qué tarea ejecutaron.
4. Comparar las fechas extremas del puente. Explicar la limitación cuando la cámara cambia de encuadre. Elegir otro par guardado y mover el deslizador. Un par inédito se puede contrastar visualmente.
5. Si preguntan por automatización, mostrar el [flujo operativo](#operación) y señalar quién resuelve las excepciones.

[Volver al inicio](../../README.md)
