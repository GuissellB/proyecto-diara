"""Solo files.get y files.list. Nunca modifica permisos ni originales."""
import io
from backend.storage import ROOT

SCOPES = ['https://www.googleapis.com/auth/drive.readonly']
FIELDS = 'id,name,mimeType,parents,size,modifiedTime,version,md5Checksum'

class Drive:
    def __init__(self, authenticate=False, open_browser=True):
        from google.auth.transport.requests import Request
        from google.auth.exceptions import RefreshError
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        secret = ROOT / '.secrets'
        token = secret / 'token.json'
        creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError:
                if not authenticate:
                    raise RuntimeError('La autorización de Drive ya no es válida. Ejecuta CONECTAR_DRIVE.cmd para renovarla.') from None
                creds = None
        if not creds or not creds.valid:
            if not authenticate:
                raise RuntimeError('Drive no autenticado. Ejecuta: python -m pipeline auth')
            client = secret / 'credentials.json'
            if not client.exists():
                raise RuntimeError('Falta .secrets/credentials.json. Consulta docs/operacion/DRIVE.md')
            creds = InstalledAppFlow.from_client_secrets_file(str(client), SCOPES).run_local_server(
                host='127.0.0.1', bind_addr='127.0.0.1', port=0,
                open_browser=open_browser, timeout_seconds=None,
                authorization_prompt_message='Abre este enlace en tu navegador habitual para autorizar solo lectura:\n{url}',
                success_message='Autorización recibida. Puedes cerrar esta pestaña y volver a dIAra.')
        secret.mkdir(exist_ok=True)
        token.write_text(creds.to_json(), encoding='utf-8')
        self.service = build('drive', 'v3', credentials=creds, cache_discovery=False)

    def children(self, folder):
        token = None
        while True:
            result = self.service.files().list(
                q=f"'{folder}' in parents and trashed = false", fields=f'nextPageToken,incompleteSearch,files({FIELDS})',
                pageSize=1000, pageToken=token, supportsAllDrives=True, includeItemsFromAllDrives=True
            ).execute(num_retries=3)
            if result.get('incompleteSearch'):
                raise RuntimeError('Inventario incompleto informado por Drive; no publicar el inventario como completo.')
            yield from result.get('files', [])
            token = result.get('nextPageToken')
            if not token:
                break

    def metadata(self, file_id):
        return self.service.files().get(fileId=file_id, fields=FIELDS, supportsAllDrives=True).execute(num_retries=3)

    def content(self, file_id):
        from googleapiclient.http import MediaIoBaseDownload
        buffer = io.BytesIO()
        download = MediaIoBaseDownload(buffer, self.service.files().get_media(fileId=file_id, supportsAllDrives=True))
        done = False
        while not done:
            _, done = download.next_chunk(num_retries=3)
        return buffer.getvalue()
