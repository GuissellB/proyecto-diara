# dIAra | Base de trabajo del Grupo 1

Propuesta de rediseño de la interfaz de dIAra y base para explorar la automatización. La demo interna usa una muestra de fotografías de la Escuela de Limoncito con análisis precargados. Los análisis de muestra no son resultados oficiales.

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

## Dependencias y comandos

`requirements.txt` es la única lista de bibliotecas y fija las versiones para reproducir el entorno. Solo se necesita instalarla para trabajar en el piloto o ejecutar sus pruebas; la demo no requiere paquetes adicionales.

- Demo: `python -m backend.demo` o `INICIAR_DEMO.cmd`.
- Servidor del piloto: `python -m pipeline serve`.
- Comandos de inventario, calidad y análisis: `python -m pipeline --help`.

## Flujo existente con Drive y Gemini

Instala las dependencias con `python -m pip install -r requirements.txt`. Sigue [la guía de Drive](docs/DRIVE.md) y [la guía de Gemini](docs/MODEL.md) para configurar el acceso local. El flujo se ejecuta desde la raíz con `python -m pipeline`: inventario (`inventory`), muestra (`sample`), calidad (`quality`), revisión, análisis (`analyze`) y resúmenes (`aggregate`). Consulta `python -m pipeline --help` para ver los comandos y sus opciones. La demo precargada se puede abrir independientemente de este flujo.

Para ejecutar las pruebas existentes: `python -m unittest discover -s tests`.

## Cómo trabajamos en dos parejas

- **Prompt e interfaz:** una persona lidera prompts y pruebas de respuesta; la otra, frontend, diseño y flujo de revisión. Pueden avanzar con la muestra sin depender del servicio definitivo.
- **Arquitectura y datos:** una persona lidera backend, despliegue y hosting; la otra, catálogo de proyectos, preparación y disponibilidad de datos y configuración del pipeline.
- **Acuerdo común:** antes de cambiar un campo, revisen juntos los esquemas y snapshot.json. Mantengan el vínculo foto–análisis y distingan estados de selección, análisis y revisión. La interfaz muestra las decisiones; el backend y los datos las conservan.

## Puntos de partida para la siguiente etapa

Según las respuestas de la CGR, la cámara envía fotos a Drive mediante Apps Script; proyecto y cámara se vinculan por carpeta y nombre. La frecuencia varía por proyecto y hoy se analiza una muestra sin criterio estándar. Los resultados se guardan como JSON aparte y se incorporan manualmente. El catálogo del piloto puede relacionar proyecto, cámara y carpeta, con coordenadas cuando se confirmen. Registrar por separado el estado de monitoreo y el de la obra: retirar una cámara no significa que la obra haya terminado. Las observaciones visuales no acreditan avance físico. La automatización, los umbrales y la estimación de costos son decisiones de la siguiente etapa.

Comparte esta base internamente con el equipo. No incluyas credenciales, descargas completas, entornos virtuales ni corridas locales al incorporar cambios al repositorio.
