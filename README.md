# dIAra | Rediseño y piloto local

dIAra es una plataforma de seguimiento ciudadano de proyectos de obra pública que cuentan con cámaras. Este repositorio reúne una propuesta de rediseño para consultar fotografías y resúmenes por día o mes y comparar dos momentos de una obra. También incluye el pipeline local de inventario, muestreo, revisión de calidad y análisis con Gemini. La demo utiliza una muestra de fotografías de la Escuela de Limoncito con análisis precargados. Las observaciones de la muestra no son resultados oficiales ni acreditan avance físico.

## Abrir la demo

1. Instala Python 3.12 si no lo tienes.
2. En Windows, ejecuta **INICIAR_DEMO.cmd** desde esta carpeta. También puedes ejecutar `python -m backend.demo` desde la raíz.
3. Abre **http://127.0.0.1:8765/?preview=1**. Para revisar la muestra, abre **http://127.0.0.1:8765/review**. Detén el servidor con Ctrl+C.

No requiere instalar paquetes, iniciar sesión en Drive ni llamar a Gemini. Si el puerto está ocupado, ejecuta `python -m backend.demo --port 8766` y abre la dirección que imprima. El servidor solo escucha en tu equipo.

## Dónde está cada cosa

| Carpeta | Qué contiene |
|---|---|
| frontend/ | HTML, CSS y JavaScript del mockup y de la revisión. Para verlo, inicia la demo en la raíz; abrir index.html directamente no carga los datos. |
| backend/ | Servidor de la demo y servidor del piloto. Entrega fotos y resultados a la interfaz. Contiene también las funciones comunes para leer y guardar datos. |
| pipeline/ | Inventario de Drive, calidad, selección, análisis con Gemini y resúmenes. Se ejecuta aparte; navegar por la web no procesa fotos ni llama al modelo. |
| prompts/ | Prompts históricos por versión, como punto de partida para las pruebas. |
| schemas/ | Contratos JSON del piloto. El ejemplo que consume el frontend está en data/demo/snapshot.json. |
| data/demo/ | Muestra local de 36 imágenes derivadas y respuestas precargadas. Usa identificadores locales. |
| docs/ | Diseño (DECISIONES_UX_UI.md, INTERFACE.md), respuestas de la CGR (RESPUESTAS_CGR.md) y documentación histórica del piloto. |
| tests/ | Código que verifica el comportamiento esperado. Por ejemplo, que los resultados respeten el esquema esperado. |
| runs/ | Lugar reservado para reportes de ejecuciones futuras. |

Backend y pipeline tienen responsabilidades diferentes, pero siguen en un mismo proyecto Python. No requieren desplegar dos servicios.

## Preparar el entorno para el pipeline y las pruebas

La demo precargada solo requiere Python. Para trabajar con Drive y Gemini o ejecutar las pruebas, crea un entorno virtual local. Después de clonar el repositorio, abre su carpeta en VS Code y ejecuta desde la raíz, en PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Si no tienes el lanzador `py`, usa `python -m venv .venv` después de comprobar con `python --version` que estás usando Python 3.12. Cada integrante crea su propio entorno una vez. Los comandos siguientes usan su ejecutable directamente, así que no hace falta activarlo. La carpeta `.venv` queda fuera de Git.

## Ejecutar el pipeline con Drive y Gemini

Configura estos accesos solo si vas a ejecutar el flujo real. La demo y las pruebas no los necesitan.

### Google Drive

1. Confirma que tu cuenta tiene acceso de lectura a la carpeta de fotografías y coloca su ID en `drive_folder_id` en `config.json`.
2. Crea la carpeta `.secrets` en la raíz. Descarga el JSON del cliente OAuth de escritorio siguiendo la [guía de Drive](docs/DRIVE.md) y guárdalo como `.secrets/credentials.json`.
3. Desde la raíz, ejecuta:

   ```powershell
   .\.venv\Scripts\python.exe -m pipeline auth
   ```

   Al autorizar el acceso de lectura en el navegador se genera `.secrets/token.json`. No necesitas crear ese archivo a mano.

### Gemini

Guarda tu clave de API en `.secrets/gemini_api_key.txt`. El adaptador también requiere un modelo acordado en `config.json` y un registro local `data/gemini-authorization.json` que corresponda a tu clave, al modelo, a la versión del prompt y a las imágenes autorizadas. El registro requiere una confirmación reciente del nivel gratuito; el código no consulta la facturación por sí solo. Consulta las [notas del piloto con Gemini](docs/GEMINI_FREE.md) antes de ejecutar `analyze`. Una clave sola no activa el análisis.

Mantén las credenciales y el registro de autorización en tu equipo. Git excluye `.secrets/` y los datos locales fuera de la muestra de demo. Revisa también que no subas cambios de configuración propios de tu cuenta.

### Comandos

```powershell
.\.venv\Scripts\python.exe -m pipeline --help
```


El flujo comprende inventario (`inventory`), muestreo (`sample`), calidad (`quality`), revisión, análisis (`analyze`) y resúmenes (`aggregate`). Para iniciar el servidor del piloto, usa `.\.venv\Scripts\python.exe -m pipeline serve`.

## Ejecutar las pruebas

Desde la raíz, con las dependencias instaladas:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Las pruebas usan datos de prueba y no requieren acceso a Drive ni a Gemini.


## Contexto del piloto

Según las respuestas de la CGR, la cámara envía fotos a Drive mediante Apps Script; proyecto y cámara se vinculan por carpeta y nombre. La frecuencia varía por proyecto y hoy se analiza una muestra sin criterio estándar. Los resultados se guardan como JSON aparte y se incorporan manualmente. El catálogo del piloto puede relacionar proyecto, cámara y carpeta, con coordenadas cuando se confirmen. Registrar por separado el estado de monitoreo y el de la obra: retirar una cámara no significa que la obra haya terminado. Las observaciones visuales no acreditan avance físico. La automatización, los umbrales y la estimación de costos son decisiones de la siguiente etapa.

Comparte esta base internamente con el equipo. No incluyas credenciales, descargas completas, entornos virtuales ni corridas locales al incorporar cambios al repositorio.
