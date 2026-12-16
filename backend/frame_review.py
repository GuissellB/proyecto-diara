"""Decisiones locales de encuadre. Nunca se modifica el inventario de origen."""
import hashlib
import re
from urllib.parse import quote
from backend.storage import ROOT, digest, now, read, write

SCENE_FLAGS = {'scene_out_of_scope', 'scene_low_detail', 'probable_severe_darkness'}
DECISIONS = {'valid', 'invalid', 'reset'}


def registry(root):
    return read(root/'data/analysis/frame-decisions.json', {'projects': {}, 'history': []})


def version(row):
    return digest([row.get('source_version'), row.get('prepared_sha256'),
                   row.get('camera_id'), row.get('reference_datetime')])


def eligible(row):
    q = row.get('quality') or {}
    return (row.get('source_status', 'present') == 'present' and not row.get('duplicate_of')
            and row.get('reference_date') and row.get('prepared_sha256')
            and (row.get('processing') or {}).get('status') not in
            ('source_error', 'invalid_file', 'pending', 'preparing')
            and (q.get('status') == 'approved' or
                 (q.get('status') == 'review' and q.get('flags')
                  and set(q['flags']) <= SCENE_FLAGS)))


def apply_decisions(snapshot, root):
    project = snapshot['project']['proyecto_id']
    decisions = registry(root)['projects'].get(project, {})
    for key, item in decisions.items():
        row = snapshot['images'].get(key)
        if not row:
            continue
        if not row.get('prepared_sha256'):
            from backend.period_analysis import media_input
            path = media_input(snapshot, key, root)
            if path:
                row['prepared_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        if not eligible(row) or version(row) != item['version']:
            continue
        row['frame_decision'] = item
        if item['action'] == 'reset':
            continue
        row['quality'] = dict(row['quality'], status='approved' if item['action']=='valid' else 'rejected')
        if item['action'] == 'invalid':
            row['selected'] = False


def token(row):
    return digest([version(row), row.get('frame_decision'), row['quality'].get('status'),
                   row['quality'].get('flags')])


def alert_category(quality, hint, url):
    """Misma categoría principal para la bandeja y el informe."""
    flags = quality.get('flags', [])
    if 'scene_out_of_scope' in flags:
        reason = (quality.get('scene_review') or {}).get('reason', '')
        ceiling = re.search('cielo raso|techo (interior|de interior)|paneles (blancos|de techo)', reason, re.I)
        return 'ceiling' if ceiling else 'outside'
    if hint.get('group'):
        return hint['group']
    if 'scene_low_detail' in flags:
        return 'detail'
    if 'probable_severe_darkness' in flags:
        return 'light'
    if quality.get('status') == 'review':
        return 'other' if url else 'missing'
    return ''


def review_data(snapshot, root=ROOT):
    from backend.dataset import project_media
    project = snapshot['project']['proyecto_id']
    hints = read(root/'data/analysis/frame-suggestions.json', {}).get(project, {})
    gallery = snapshot['gallery']
    available = {key for group in gallery['days'].values() for key in group}
    result = []
    for key in gallery.get('image_ids', snapshot['images']):
        row = snapshot['images'][key]
        q = row.get('quality') or {}
        hint = hints.get(key, {})
        if hint.get('sha') != row.get('prepared_sha256'):
            hint = {}
        url = row.get('media_url')
        if gallery.get('project_input') and not url and row.get('prepared_sha256'):
            if project_media(project, key, root, for_review=True):
                url = '/media/review/' + quote(project, safe='') + '/' + quote(key, safe='')
        decision = row.get('frame_decision', {})
        decided = decision.get('action') in ('valid','invalid')
        can_review = bool(url and (eligible(row) or decided))
        origin = (row.get('source_file') or {}).get('folder_url') or row.get('source_uri')
        if not origin and row.get('source_kind') == 'drive' and re.fullmatch(r'drive_[A-Za-z0-9_-]+', key):
            origin = 'https://drive.google.com/file/d/' + key[6:] + '/view'
        result.append(dict(id=key, date=row.get('reference_datetime') or row.get('reference_date',''),
            name=row.get('name') or key, camera=row.get('camera_id'), url=url,
            quality=q, category=alert_category(q, hint, url), decision=decision, hint=hint, ready=key in available, selected=row.get('selected'),
            token=token(row) if can_review else None, duplicate=bool(row.get('duplicate_of')),
            observation=(row.get('observations') or {}).get('description'),
            origin=origin))
    return dict(project=project, name=snapshot['project']['nombre'], counts=gallery['counts'], rows=result)


def confirm(snapshot, body, root=ROOT):
    """Validar todo el lote antes de escribir. El servidor mantiene el bloqueo de escritura."""
    from backend.period_analysis import media_input
    from backend.dataset import project_media
    project = snapshot['project']['proyecto_id']
    action, items = body.get('action'), body.get('items')
    if body.get('project') != project or action not in DECISIONS or not isinstance(items, list) or not 1 <= len(items) <= len(snapshot['images']):
        raise ValueError('Comprueba el proyecto y selecciona fotografías del inventario.')
    doc = registry(root)
    current = doc['projects'].setdefault(project, {})
    scope = set(snapshot['gallery'].get('image_ids', snapshot['images']))
    changes = {}
    stamp = now()
    for item in items:
        key = item.get('id') if isinstance(item, dict) else None
        if not isinstance(key, str) or key not in scope or key in changes:
            raise ValueError('La selección contiene una foto repetida o de otro proyecto.')
        row = snapshot['images'][key]
        before = row.get('frame_decision') or {}
        active = before.get('action') in ('valid','invalid')
        if ((not eligible(row) and not active) or (action=='reset' and not active)
                or token(row) != item.get('token')):
            raise ValueError('Cambió la selección o su estado. Recarga antes de confirmar.')
        path = (project_media(project, key, root, for_review=True)
                if snapshot['gallery'].get('project_input') else media_input(snapshot, key, root))
        if not path or hashlib.sha256(path.read_bytes()).hexdigest() != row.get('prepared_sha256'):
            raise ValueError('Falta una foto o cambió su contenido. No se guardó el lote.')
        changes[key] = dict(version=version(row), action=action, at=stamp)
    current.update(changes)
    doc['history'].append(dict(project=project, at=stamp, action=action, items=changes))
    write(root/'data/analysis/frame-decisions.json', doc)
    return {'saved': len(changes), 'action': action}
