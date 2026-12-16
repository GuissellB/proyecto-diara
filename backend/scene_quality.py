"""Alertas de encuadre por proyecto y versión de foto. No hace consultas externas."""
import hashlib
from backend.storage import read, write, now

SCENES = ['visible', 'fuera_de_obra', 'dudosa']


def low_detail(metrics, profile):
    contrast = metrics.get('luminance_std')
    edges = metrics.get('laplacian_variance')
    if contrast is None:
        return False
    if contrast == 0:
        return True
    return bool(profile and edges is not None and contrast < profile['contrast']
                and edges < profile['edges'])


def flag_row(row, flag, reason):
    q = row['quality']
    q['status'] = 'review'
    q.setdefault('flags', []).append(flag)
    q['reasons'] = [reason]
    row.pop('media_url', None)
    row['selected'] = False


def apply_filters(snapshot, root):
    """Antes de formar la galería, apartar tomas sin detalle y alertas vigentes."""
    project = snapshot['project']['proyecto_id']
    profile = read(root/'config.json', {}).get('scene_quality', {}).get(project)
    flags = read(root/'data/analysis/scene-flags.json', {}).get(project, {})
    for key, row in snapshot['images'].items():
        q = row.get('quality') or {}
        if q.get('status') != 'approved' or row.get('duplicate_of'):
            continue
        previous = flags.get(key)
        if previous and previous.get('source_version') == row.get('source_version'):
            sha = row.get('prepared_sha256')
            if not sha:
                from backend.period_analysis import media_input
                path = media_input(snapshot, key, root)
                sha = hashlib.sha256(path.read_bytes()).hexdigest() if path else None
            if sha and sha == previous['sha256']:
                flag_row(row, 'scene_out_of_scope', previous['reason'])
                continue
        if not row.get('review') and low_detail(q.get('metrics') or {}, profile):
            flag_row(row, 'scene_low_detail', 'Contraste y detalle insuficientes. Revisar el encuadre.')


def record_exclusions(snapshot, job, excluded, root):
    path = root/'data/analysis/scene-flags.json'
    registry = read(path, {})
    project = registry.setdefault(job['project_id'], {})
    keys = set()
    for item in job['inputs']:
        label = item['photo_id']
        if label not in excluded:
            continue
        key = item['imagen_id']
        keys.add(key)
        project[key] = {'sha256': item['sha256'], 'source_version': item.get('source_version'),
                        'job': job['input_key'], 'model': job['model'], 'date': now(),
                        'reason': excluded[label]}
    write(path, registry)
    # El resto del lote debe planificarse con la misma galería que verá la aplicación.
    for key in keys:
        row = snapshot['images'][key]
        row.setdefault('quality', {})
        flag_row(row, 'scene_out_of_scope', project[key]['reason'])
    gallery = snapshot['gallery']
    for field in ('days', 'months'):
        for period, ids in list(gallery.get(field, {}).items()):
            ids[:] = [key for key in ids if key not in keys]
            if not ids:
                del gallery[field][period]
    gallery['latest_day'] = max(gallery['days'], default=None)
    if 'counts' in gallery:
        gallery['counts']['ready'] -= len(keys)
        gallery['counts']['review'] += len(keys)
