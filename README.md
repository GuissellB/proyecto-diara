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
| pipeline/ | Inventario de Drive, calidad, selección, análisis con Gemini y resúmenes. Incluye la evaluación de la muestra. Se ejecuta aparte; navegar por la web no procesa fotos ni llama al modelo. |
| prompts/ | Prompts históricos por versión, como punto de partida para las pruebas. |
| schemas/ | Contratos JSON del piloto. El ejemplo que consume el frontend está en data/demo/snapshot.json. |
| data/demo/ | Muestra local de 36 imágenes derivadas y respuestas precargadas. Usa identificadores locales. |
| docs/ | Diseño (DECISIONES_UX_UI.md, INTERFACE.md), respuestas de la CGR (RESPUESTAS_CGR.md) y documentación histórica del piloto. |
| tests/ | Código que verifica el comportamiento esperado. Por ejemplo, que una regla registre un motivo cuando excluye una foto. |
| runs/ | Resultados de ejecutar reglas sobre una muestra: métricas, decisiones y evidencia. Sirven para evaluar si la regla es útil. |

Backend y pipeline tienen responsabilidades diferentes, pero siguen en un mismo proyecto Python. No requieren desplegar dos servicios.

## Dependencias y comandos

`requirements.txt` es la única lista de bibliotecas y fija las versiones para reproducir el entorno. Solo se necesita instalarla para trabajar en el piloto o ejecutar sus pruebas; la demo no requiere paquetes adicionales.

- Demo: `python -m backend.demo` o `INICIAR_DEMO.cmd`.
- Servidor del piloto: `python -m pipeline serve`.
- Comandos de inventario, calidad y análisis: `python -m pipeline --help`.

## Evaluar una muestra

Instala Pillow en tu entorno: `python -m pip install "Pillow>=10,<13"`. Desde la raíz:

- `python -m pipeline.evaluar`: mide luminosidad de la muestra sin excluir fotos.
- `python -m pipeline.evaluar --desde 07:00 --hasta 16:00 --luminosidad-minima 65`: ejemplo de ensayo, no una regla acordada. Las horas son las de referencia del archivo; la prueba no convierte zonas horarias.

Cada ejecución crea una carpeta en runs/ con resumen.json (reglas, totales y cobertura por día), fotos.csv (métrica y motivo por foto) y evidencia.html (galería para revisar las decisiones). Abre evidencia.html en el navegador. Se miden derivados locales; no se modifican las fotos ni los datos de la demo. Excluir en una corrida significa omitir de esa selección, no borrar.

Para ejecutar las pruebas existentes del piloto, instala `python -m pip install -r requirements.txt` y usa `python -m unittest discover -s tests`. Para integrar Drive o Gemini revisa docs/DRIVE.md y docs/MODEL.md; config.json viene sin carpeta de Drive configurada y sin activar el modelo.

## Cómo trabajamos en dos parejas

- **Prompt e interfaz:** una persona lidera prompts y pruebas de respuesta; la otra, frontend, diseño y flujo de revisión. Pueden avanzar con la muestra sin depender del servicio definitivo.
- **Arquitectura y datos:** una persona lidera backend, despliegue y hosting; la otra, catálogo de proyectos, preparación y disponibilidad de datos, reglas y reportes del pipeline.
- **Acuerdo común:** antes de cambiar un campo, revisen juntos los esquemas y snapshot.json. Mantengan el vínculo foto–análisis y distingan estados de selección, análisis y revisión. La interfaz muestra las decisiones; el backend y los datos las conservan.

## Puntos de partida para la siguiente etapa

Según las respuestas de la CGR, la cámara envía fotos a Drive mediante Apps Script; proyecto y cámara se vinculan por carpeta y nombre. La frecuencia varía por proyecto y hoy se analiza una muestra sin criterio estándar. Los resultados se guardan como JSON aparte y se incorporan manualmente. El catálogo del piloto puede relacionar proyecto, cámara y carpeta, con coordenadas cuando se confirmen. Registrar por separado el estado de monitoreo y el de la obra: retirar una cámara no significa que la obra haya terminado. Las observaciones visuales no acreditan avance físico. La automatización, los umbrales y la estimación de costos son decisiones de la siguiente etapa.

Comparte esta base internamente con el equipo. No incluyas credenciales, descargas completas, entornos virtuales ni corridas locales al incorporar cambios al repositorio.
