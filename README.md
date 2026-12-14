# dIAra

## Abrir la aplicación

Ejecuta **INICIAR_DIARA.cmd**. El programa prepara las fotografías disponibles y abre la aplicación en tu navegador.

- Corrige la orientación configurada sobre una copia y conserva el original.
- Separa las alertas de oscuridad o lectura para revisión.
- Muestra las fotos listas en las vistas diaria, mensual y comparativa, y en el reporte de limpieza.
- Reutiliza el trabajo de las fotos que siguen iguales.

Si ya conectaste tu cuenta, utiliza las fotografías de Drive. En equipos sin conexión configurada, abre las 36 fotografías locales de Limoncito incluidas en el proyecto e identifica esa fuente en el reporte. No se llama a Gemini al iniciar.

El visor conserva el diseño de UX/UI y utiliza las fotos que aprobaron calidad. Se abre en el último día con fotos listas; el calendario, los meses y el comparador permiten recorrerlas sin Gemini. Las observaciones y los contadores de análisis se muestran por separado: una foto preparada no equivale a una foto analizada. El comparador permite inspeccionar dos momentos; todavía no genera un análisis automático de los cambios.

## Ver cómo se limpiaron las fotos

Entra a la pantalla de revisión desde la aplicación y abre **Reporte de limpieza**. También puedes visitar `http://127.0.0.1:8765/calidad`. Incluye resultados del conjunto cargado, criterios, mediciones y ejemplos reales antes y después. También se guarda una copia en `data/reporte_limpieza.html`.

En la pantalla de revisión selecciona **Alertas pendientes**, o visita `http://127.0.0.1:8765/review.html?filter=alerts`. Una alerta no elimina el original. El brillo y la nitidez no certifican por sí solos que una imagen sirva para cualquier tarea.

El reporte se actualiza al iniciar y reemplaza la copia anterior. Las alertas muestran las decisiones pendientes de todo el conjunto, incluidas las de días anteriores. Recargar el navegador consulta el estado local; para buscar nuevas fotos hay que volver a ejecutar el programa. Todavía no hay una ejecución diaria programada.

## Drive

Ejecuta **CONECTAR_DRIVE.cmd** una vez y autoriza la lectura de la cuenta que tiene acceso a las fotos. Después abre **INICIAR_DIARA.cmd**. La autorización queda guardada en tu equipo y se reutiliza. Si Google la invalida, el programa lo indica y conserva la preparación anterior.

En la primera carga registra la carpeta y sus subcarpetas, salvo `imagenes_tratadas`, excluida por corresponder a otro contenido. Prepara el período configurado en **lotes de 50**, continuando automáticamente hasta terminar. La ventana muestra el avance. Un archivo con error no detiene las demás fotos; queda pendiente para la siguiente ejecución.

Mostrar seis o doce meses exige cargar fotografías de ese período y pasarlas por calidad. La selección de hasta **4 fotos útiles por día y cámara** es una propuesta para analizar la obra después: no limita las fotos que pasan por calidad ni las que pueden mostrarse. Gemini no recibe automáticamente las fotos al abrir.

Las siguientes ejecuciones consultan las novedades y reutilizan las fotos que siguen iguales. Si amplías el período, preparan lo que falta. El reporte muestra los meses, cantidades y días disponibles.

## Preparar otro equipo una vez

Instala Python 3.12 y ejecuta desde la carpeta del proyecto:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Después utiliza únicamente `INICIAR_DIARA.cmd` para el uso habitual. Cierra la ventana del servidor para detenerlo.

<details>
<summary>Para el equipo: configuración y análisis de obra</summary>

`config.json` define la fuente y la orientación. `data_source.type=auto` utiliza Drive cuando existe autorización local y la muestra cuando aún no se ha conectado una cuenta. `prepared` permite fijar la muestra para el trabajo visual del equipo; `pipeline` fija Drive. La muestra está en `data/entrada`, con fotografías y metadatos en `snapshot.json`.

`ingestion.months` define los meses que se preparan y muestran: una lista vacía incluye todos; por ejemplo, `["2026-04", "2026-05"]` prepara abril y mayo. El inventario conserva la cantidad total de Drive. `ingestion.batch_size=50` es el tamaño de cada lote, no un límite total de fotografías. Una fecha desconocida se inspecciona sin atribuirla a un mes.

El prompt de obra sigue en `prompts/actual.txt`. El análisis se ejecuta expresamente con `ANALIZAR_IMAGENES.cmd`; abrir la aplicación o el reporte nunca lo ejecuta. La clave y autorizaciones de Google pertenecen a cada equipo y se guardan en `.secrets/`, fuera de Git. La confirmación local de nivel gratuito no consulta la facturación de Google.

Para configurar Gemini, guarda la clave en `.secrets/gemini_api_key.txt` y, después de verificar el nivel gratuito de tu proyecto en AI Studio, ejecuta:

```powershell
.\ANALIZAR_IMAGENES.cmd --setup --project-id ID_REAL_DEL_PROYECTO --confirm-free-tier
.\ANALIZAR_IMAGENES.cmd --image foto-001
```

Las observaciones nuevas quedan pendientes de revisión. Las validaciones del programa comprueban funcionamiento y formato; no certifican que una respuesta de IA sea verdadera.

Las decisiones de calidad se guardan con motivo, fecha y persona revisora mediante `python -m pipeline quality-review ID ESTADO --reason "Motivo" --reviewer "Nombre"`. Para una alerta de Drive, añade `--drive`. La página de alertas permite inspeccionar las fotografías; todavía no guarda decisiones con botones.

El registro operativo y las copias preparadas están en `data/`, fuera de Git salvo la muestra inicial. El historial de limpieza se acumula en un registro de eventos; no se crea un documento nuevo por cada revisión. La documentación de diseño y usabilidad del grupo se conserva en `docs/`.

</details>
