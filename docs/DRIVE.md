# Acceso a Drive

Las instrucciones de uso están reunidas en el [README](../README.md). Cada equipo necesita su cliente OAuth de escritorio en `.secrets/credentials.json`, con Drive API habilitada y acceso de solo lectura. `CONECTAR_DRIVE.cmd` solicita la autorización de la cuenta; los tokens quedan fuera de Git.

La configuración actual usa fotografías locales. Cambiar a Drive requiere elegir esa fuente en `config.json` y autorizar una cuenta con acceso a la carpeta. El programa consulta raíz y subcarpetas, conserva los originales y no modifica archivos ni permisos de Drive.
