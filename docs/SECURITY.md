# Credenciales y posible publicación en GitHub

OAuth se guarda exclusivamente en `.secrets/credentials.json` y `.secrets/token.json`. No pegar claves en config.json, documentos, código, capturas ni mensajes. El backend no sirve esa carpeta; los errores OAuth/HTTP no imprimen sus respuestas completas. Las credenciales, resultados locales y caché quedan fuera de Git. La excepción explícita es `data/entrada/`, que contiene las fotos y respuestas de muestra compartidas con el equipo.

`.gitignore` excluye .secrets, data, entornos, archivos .env, credenciales/token JSON, claves privadas, logs, ZIP y config.local.json. Esto protege archivos nuevos; **no retira archivos ya registrados ni limpia el historial**. `git add -f` también puede saltarse las exclusiones.

Antes de un commit, desde la carpeta del proyecto:

```powershell
python scripts/check_secrets.py
git add .
python scripts/check_secrets.py --staged
git diff --cached --stat
```

El control --staged inspecciona los bytes exactos del índice, incluidos secretos añadidos por fuerza. No imprime valores. Antes de publicar un repositorio existente, ejecuta además `python scripts/check_secrets.py --tracked` y revisa el historial; este escáner no audita commits anteriores ni detecta todas las posibles formas de un secreto. Activa la detección de secretos/protección de push de GitHub si tu repositorio/cuenta la ofrece. No se creó repositorio, commit, remoto ni push en este encargo.

Si un secreto ya fue comprometido, no basta con borrarlo o cambiar .gitignore: revoca/rota la credencial y limpia el historial antes de publicar. No incluyas valores secretos en logs de esa operación.

Para compartir el código utiliza el repositorio Git y revisa los archivos que incluyes. No empaquetes toda la carpeta con `.venv`, resultados locales o `.secrets`. No hay un exportador adicional en esta versión.

Los IDs/enlaces de la carpeta Drive no son claves de autenticación, pero pueden revelar referencias privadas. El código y documentación actuales incluyen el identificador de Limoncito por la especificación recibida. Antes de hacer el repositorio público, revisa si quieres retirar también ese identificador, nombres y enlaces del proyecto. Que no haya credenciales no autoriza publicar fotografías ni resultados institucionales.
