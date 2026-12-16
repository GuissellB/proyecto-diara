# Qué compartir y qué mantener en el equipo de trabajo

| Destinatario | Qué necesita |
|---|---|
| Público | El enlace de consulta o la carpeta creada por el [exportador web](entrega/README.md#publicación), previa revisión de las fotos. |
| Equipo que prepara el informe | La [guía de entrega](entrega/README.md), sus cifras y los materiales de respaldo autorizados. |
| Equipo técnico | El código con `data/entrada/` como muestra, dependencias e instrucciones. Cada equipo configura sus propios accesos. |

Mantener fuera de los paquetes la carpeta `.secrets`, claves, permisos de Drive, registros de operación, originales privados y resultados de trabajo. Para análisis nuevos, la aplicación admite `GEMINI_API_KEY` o `.secrets/gemini_api_key.txt`. No copiar su valor al código, al navegador ni a capturas.

## Antes de compartir el código

Revisar los nombres y el contenido de los archivos que se van a compartir. Desde la raíz, con las dependencias instaladas, se pueden hacer estos controles.

```powershell
.\.venv\Scripts\python.exe scripts/check_secrets.py
.\.venv\Scripts\python.exe scripts/check_secrets.py --tracked
.\.venv\Scripts\python.exe scripts/check_secrets.py --staged
git diff --cached --stat
```

El primer control busca patrones conocidos. Los otros dos revisan los archivos registrados y los preparados para el siguiente commit. Ninguno audita todo el historial. `.gitignore` ayuda a evitar inclusiones accidentales de archivos nuevos. Si se expone una clave, revocarla y sustituirla.

El código contiene referencias de Drive y fotografías de muestra. Revisar su difusión por separado antes de hacer público el repositorio. En las imágenes revisar rostros, placas y textos incluso si se retiraron los metadatos.
