# Acceso de solo lectura a Drive

No hay credenciales aportadas ni inventario real ejecutado todavía. Google AI Pro no sustituye la autenticación de Drive. El conector de la app es opcional; el pipeline usa OAuth propio.

1. Abre [Google Cloud Console](https://console.cloud.google.com/) con la cuenta que puede abrir la carpeta de Limoncito. Crea o selecciona un proyecto para el piloto.
2. En **APIs y servicios → Biblioteca**, habilita **Google Drive API**.
3. En **Google Auth Platform**, configura Branding (nombre dIAra piloto y correo). En Audience usa Internal si pertenece a una organización que lo permite; si usas cuenta personal, External y añade tu cuenta a Test users mientras esté en Testing. Si hay restricciones institucionales, solicita acceso al administrador; no cambies permisos de la carpeta.
4. En Data Access añade `https://www.googleapis.com/auth/drive.readonly`. Permite leer contenido además de metadatos; `drive.metadata.readonly` no permite leer fotografías. Este scope puede leer los archivos accesibles por la cuenta, aunque el código restringe el recorrido a la carpeta configurada. Revisa el consentimiento.
5. En Clients crea **Desktop app**, descarga su JSON y guárdalo como `.secrets/credentials.json` dentro del proyecto. No lo pegues en el chat ni en el frontend.
6. Ejecuta `python -m pipeline auth` desde el proyecto con el entorno activado. Se abrirá el navegador para que inicies sesión y aceptes el acceso de lectura. El callback usa loopback y el token queda en `.secrets/token.json`.
7. Ejecuta `python -m pipeline inventory`. Si recibes 403/404, verifica que la cuenta autorizada puede acceder a la carpeta, que Drive API está habilitada y que las políticas institucionales permiten el piloto.

Si el navegador no se abre automáticamente, ejecuta `CONECTAR_DRIVE.cmd`. Mostrará un enlace temporal en tu consola para abrirlo tú en el navegador habitual. Mantén la consola abierta hasta ver «OAuth de lectura guardado localmente». El programa espera sin límite local de cinco minutos y el retorno usa 127.0.0.1 para evitar diferencias de resolución de localhost. Google puede expirar su propio enlace; en ese caso vuelve a ejecutar el iniciador y utiliza el nuevo. No compartas el enlace ni la dirección de retorno que contiene el código. Que la carpeta sea pública no sustituye la autenticación de este cliente de la API oficial.

Los tokens no se sirven desde el backend, no se imprimen ni se incluyen en entregables comprimidos. La carpeta `.secrets` está excluida de Git; protégela con permisos de tu cuenta de Windows. Para revocar el acceso usa las conexiones de tu cuenta Google y retira el token local.

El EXIF de fecha, si es válido, se registra como `captured_at` con fuente `exif_unverified_camera_clock` y sin zona horaria. Esto registra lo declarado por la cámara, sin verificar su reloj. Discrepancias de día con nombre/carpeta impiden aprobación automática; la interfaz sigue mostrando fecha de referencia con su fuente.

El inventario recorre metadatos con paginación, conserva ID/versiones y excluye `imagenes_tratadas`. Después `sample` limita la lectura a candidatas de tres meses. `quality` recupera bytes en memoria, calcula SHA-256, calidad y EXIF disponible, y guarda únicamente un derivado JPEG orientado de hasta 1600 píxeles. No elimina, mueve ni sobrescribe nada en Drive.

Para reanudar: `inventory → sample → quality`. Archivos sin cambios y con caché vigente no se transfieren otra vez en quality. Un cambio de versión invalida calidad y análisis. La caché es acotada por `cache_max_mb`; si un derivado fue expulsado, quality lo restaura. La navegación del mockup solo lee derivados locales y nunca llama al modelo ni vuelve a Drive. No hay recuperación automática por visita.

Fuentes: [Quickstart oficial Python](https://developers.google.com/workspace/drive/api/quickstart/python), [files.list y paginación](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list).
