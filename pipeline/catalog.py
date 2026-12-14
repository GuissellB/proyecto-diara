"""Historial de registros y utilidades del catálogo local de Drive."""
import json
from backend.storage import digest


def append_event(path,event):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8') as stream:
        stream.write(json.dumps({'id':digest(event),**event},ensure_ascii=False)+'\n')


def archive_asset(data, row):
    # El nombre procede del ID de Drive, pero nunca se usa como ruta sin comprobarlo.
    image_id = row['imagen_id']
    if not image_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in image_id):
        raise RuntimeError('ID no válido en el catálogo.')
    append_event(data/'history/events.jsonl',{'kind':'image_version','record':row})


def current_source(row):
    return row.get('source_status', 'present') == 'present'
