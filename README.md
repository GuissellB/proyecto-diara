# dIAra · Consulta ciudadana de obras públicas

**[Abrir la aplicación](https://diara-consulta-de-obras.emeraldcharm.chatgpt.site) · [Arquitectura, flujos y decisiones](docs/entrega/README.md)**

dIAra reúne fotos de una obra tomadas en distintos momentos. Permite ver qué actividad quedó registrada durante el día, cómo cambió la obra durante el mes y qué diferencias se aprecian entre dos fotos. Cada persona puede contrastar las descripciones de inteligencia artificial con las imágenes disponibles.

## Elegir la versión adecuada

| Necesidad | Acceso | Contenido |
|---|---|---|
| Mostrar el proyecto al jurado | [Consulta pública](https://diara-consulta-de-obras.emeraldcharm.chatgpt.site) | 3.127 fotos, 130 resúmenes diarios, 9 mensuales y 12 comparaciones guardadas. Solo hace falta un navegador con conexión. |
| Presentar desde el equipo con los datos ya preparados | `PRESENTAR_DIARA.cmd` | Abre los datos locales sin buscar novedades en Drive. Mantener la consola abierta. |
| Probar el código en otra computadora | Instalar como se indica abajo y ejecutar `PRESENTAR_DIARA.cmd` | La muestra incluida tiene 44 fotos de la escuela y 4 del puente. No se necesitan claves para verlas. |
| Revisar alertas o incorporar fotos | [Instrucciones de operación](docs/entrega/README.md#operación) | La revisión, la conexión a Drive y las consultas nuevas a Gemini se manejan desde el equipo de trabajo. |

**¿Por qué la instalación contiene 48 fotos?** El repositorio incluye una muestra para poder probarlo sin depender de cuentas externas. El conjunto ampliado se guarda por separado. Para ver las 3.127 fotos usar la web o el [respaldo de consulta](docs/entrega/README.md#publicación).

## Cómo funciona

![Arquitectura de dIAra desde la cámara hasta la consulta pública](docs/entrega/diagramas/arquitectura.svg)

La sincronización revisa el inventario de Drive y reutiliza los controles vigentes. La aplicación de trabajo prepara las imágenes, permite resolver alertas y guarda los análisis autorizados. La página pública lee una copia de esos resultados. La actualización se inicia desde el equipo de trabajo.

La [guía del equipo](docs/entrega/README.md) explica con diagramas cómo se decide qué imágenes se conservan, cuáles se envían a Gemini y cuándo se reutiliza una respuesta. El [manual técnico](docs/operacion/MANUAL.md) contiene los umbrales, las instrucciones de ejecución y las pruebas.

## Instalar y abrir la muestra en Windows

Descomprimir el código. Abrir PowerShell en la carpeta que contiene `requirements.txt`. Se necesita Python 3.12 y conexión para instalar las bibliotecas la primera vez.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\PRESENTAR_DIARA.cmd
```

El navegador abre el catálogo de ambas obras. Si no se abre, copiar la dirección que imprime la consola. El número de puerto puede cambiar. Para detener la aplicación, cerrar esa consola. Abrir los HTML con doble clic no inicia el servicio de datos.

## Dónde buscar

- [Calidad y criterios](docs/entrega/README.md#calidad) explica los controles y las alertas que requieren revisión.
- [Selección e inteligencia artificial](docs/entrega/README.md#muestras) explica cómo se eligen las fotografías y se evita repetir consultas.
- [Operación](docs/entrega/README.md#operación), [publicación](docs/entrega/README.md#publicación) y [pruebas](docs/entrega/README.md#pruebas) explican cómo actualizar y verificar la aplicación.
- [Acceso a Drive](docs/operacion/DRIVE.md) y [protección de datos](docs/operacion/SECURITY.md) orientan a quien administra el proyecto.
- [Respuestas institucionales](docs/entrega/RESPUESTAS_CGR.md) y [decisiones de diseño](docs/entrega/DECISIONES_UX_UI.md) conservan el contexto. Para instalar y ejecutar la versión actual, se recomienda la guía de entrega.

Para trabajar en equipo basta con el repositorio actualizado. La guía y los diagramas se pueden leer sin instalar la aplicación.

Las observaciones de IA son preliminares. Una fotografía cubre un instante y un ángulo. Para certificar cumplimiento, avance contractual o pagos se necesita información técnica adicional.
