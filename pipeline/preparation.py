"""Registro incremental de calidad para la entrada preparada de la aplicación."""
import hashlib
from copy import deepcopy

from backend.storage import ROOT, digest, now, read, write
from backend.dataset import load_input, prepared_paths
from pipeline.quality_core import VERSION, TRANSFORM, evaluate, orientation, roi_for
from pipeline.catalog import append_event


def media_path(directory, image_id):
    if not image_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in image_id):
        raise RuntimeError('Identificador de imagen inválido.')
    base = (directory / 'media').resolve()
    path = base / (image_id + '.jpg')
    if path.resolve().parent != base:
        raise RuntimeError('Imagen fuera del directorio de entrada.')
    return path


def recipe(row, cfg):
    return {'version': VERSION, 'transform': TRANSFORM, 'orientation': orientation(row, cfg, True),
            'roi': roi_for(row, cfg), 'thresholds': cfg.get('quality', {})}


def record_key(row, sha, cfg):
    return digest([sha, row, recipe(row, cfg)])


def prepare(root=ROOT, ids=None, *, locked=False):
    from pipeline.process import exclusive_run
    directory, local = prepared_paths(root)
    if not locked:
        with exclusive_run(local):
            return prepare(root, ids, locked=True)
    fixture = load_input(root)
    cfg = read(root / 'config.json')
    base = local / 'quality'
    catalog = read(base / 'catalog.json', {'version': VERSION, 'images': {}})
    images = fixture['snapshot']['images']
    targets = sorted(images) if ids is None else ids
    if any(key not in images for key in targets):
        raise RuntimeError('Imagen no encontrada en la entrada activa.')
    # Validar toda la configuración antes de modificar el catálogo.
    recipes = {key: recipe(images[key], cfg) for key in targets}
    counts = {'processed': 0, 'reused': 0, 'review': 0, 'rejected': 0}
    for image_id in targets:
        row = images[image_id]
        path = media_path(directory, image_id)
        previous = catalog['images'].get(image_id)
        content = path.read_bytes() if path.is_file() else None
        sha = hashlib.sha256(content).hexdigest() if content is not None else None
        key = record_key(row, sha, cfg)
        cached = base / 'cache' / previous['derivative']['file'] if previous and previous.get('derivative') else None
        cached_error=previous and previous['quality_version']==key and not previous.get('derivative') and 'read_or_decode_error' in previous['quality'].get('flags',[])
        if cached_error or previous and previous['quality_version'] == key and cached and cached.is_file() and hashlib.sha256(cached.read_bytes()).hexdigest() == previous['derivative']['sha256']:
            counts['reused'] += 1
            record = previous
        else:
            if previous:
                append_event(base/'history/events.jsonl',{'kind':'image_version','record':previous})
            record = {'imagen_id': image_id, 'source_sha256': sha, 'source_version': sha,
                      'quality_version': key, 'evaluated_at': now(), 'input_record': deepcopy(row),
                      'recipe': recipes[image_id], 'derivative': None, 'duplicate_of': None,
                      'baseline_compatible': (previous is None and recipes[image_id]['orientation']['mode'] == 'already_prepared' or previous is not None and previous.get('baseline_compatible', True) and
                          previous.get('source_sha256') == sha and previous.get('recipe') == recipes[image_id])}
            try:
                if content is None:
                    raise FileNotFoundError()
                original = base / 'originals' / (sha + '.bin')
                original.parent.mkdir(parents=True, exist_ok=True)
                if original.exists() and hashlib.sha256(original.read_bytes()).hexdigest() != sha:
                    raise RuntimeError('Original local alterado; conservar evidencia antes de restaurar.')
                if not original.exists():
                    original.write_bytes(content)
                image, quality = evaluate(content, cfg.get('quality'), recipes[image_id]['orientation'], recipes[image_id]['roi'])
                image.thumbnail((1600, 1600))
                target = base / 'cache' / (key + '.jpg')
                target.parent.mkdir(parents=True, exist_ok=True)
                image.save(target, 'JPEG', quality=90)
                record['derivative'] = {'file': target.name, 'transform_version': TRANSFORM + '-' + digest(recipes[image_id])[:16],
                                        'source_version': sha, 'width': image.width, 'height': image.height,
                                        'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
                record['quality'] = quality
            except Exception as exc:
                record['quality'] = {'status': 'review', 'flags': ['read_or_decode_error'],
                                     'error_type': type(exc).__name__, 'version': VERSION}
            catalog['images'][image_id] = record
            counts['processed'] += 1
        if record['quality']['status'] in ('review', 'rejected'):
            counts[record['quality']['status']] += 1
        # Checkpoint por foto: permite continuar después de una interrupción.
        write(base / 'catalog.json', catalog)
    for image_id in list(catalog['images']):
        if image_id not in images:
            old = catalog['images'].pop(image_id)
            append_event(base/'history/events.jsonl',{'kind':'removed_from_input','record':old})
    canonical = {}
    for image_id, record in sorted(catalog['images'].items()):
        sha = record['source_sha256']
        first = canonical.setdefault(sha, image_id) if sha and record.get('derivative') else image_id
        record['duplicate_of'] = first if first != image_id else None
    write(base / 'catalog.json', catalog)
    return catalog, counts


def current_record(image_id, row, directory, local, cfg, catalog=None):
    catalog = read(local / 'quality/catalog.json', {}) if catalog is None else catalog
    record = catalog.get('images', {}).get(image_id)
    path = media_path(directory, image_id)
    sha = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    if not record or record.get('quality_version') != record_key(row, sha, cfg):
        return None
    derivative = record.get('derivative')
    if derivative:
        file = local / 'quality/cache' / derivative['file']
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != derivative['sha256']:
            return None
    return record


def review(image_id, status, reason, reviewer, root=ROOT):
    from pipeline.process import exclusive_run
    directory, local = prepared_paths(root)
    with exclusive_run(local):
        images = load_input(root)['snapshot']['images']
        cfg = read(root / 'config.json')
        if image_id not in images or status not in ('approved', 'review', 'rejected') or not reason.strip() or not reviewer.strip():
            raise RuntimeError('Revisión inválida: indica imagen, estado, motivo y persona revisora.')
        record = current_record(image_id, images[image_id], directory, local, cfg)
        if record is None:
            raise RuntimeError('La medición cambió o falta. Ejecuta prepare antes de revisar.')
        if status == 'approved' and not record.get('derivative'):
            raise RuntimeError('No se puede aprobar una foto que no se pudo leer.')
        catalog = read(local / 'quality/catalog.json')
        event = {'reviewer': reviewer.strip(), 'reason': reason.strip(), 'status': status,
                 'reviewed_at': now(), 'quality_version': record['quality_version']}
        append_event(local/'quality/history/events.jsonl',
                     {'kind':'review','imagen_id':image_id,'previous':record,'decision':event})
        record['quality']['status'] = status
        record['review'] = event
        catalog['images'][image_id] = record
        write(local / 'quality/catalog.json', catalog)


def overlay(document, root=ROOT):
    directory, local = prepared_paths(root)
    if not (local / 'quality/catalog.json').exists():
        return document
    from pipeline.results import refresh
    output = deepcopy(document)
    snapshot = output['snapshot']
    cfg = read(root / 'config.json')
    catalog = read(local / 'quality/catalog.json', {})
    source_images = load_input(root)['snapshot']['images']
    changed = set()
    for image_id, row in snapshot['images'].items():
        # Se compara con el registro fuente, no con la proyección de resultados.
        source_row = source_images[image_id]
        record = current_record(image_id, source_row, directory, local, cfg, catalog)
        row['quality'] = record['quality'] if record else {'status': 'review', 'flags': ['preparation_required']}
        row['duplicate_of'] = record.get('duplicate_of') if record else None
        blocked = not record or row['quality']['status'] != 'approved' or row['duplicate_of']
        provenance = row.get('analysis_provenance') or {}
        active_sha = provenance.get('input_sha256')
        # Análisis inicial válido solo mientras no cambien los bytes ni la receta.
        if record and (active_sha and active_sha != (record.get('derivative') or {}).get('sha256') or
                       not active_sha and not record['baseline_compatible']):
            blocked = True
        if blocked and row.get('observations'):
            row['observations'] = None
            row['analysis_review'] = None
            row['analysis_provenance'] = None
            changed.add(row['reference_date'])
    for date, day in snapshot['days'].items():
        rows = [r for r in snapshot['images'].values() if r['reference_date'] == date]
        day['counts']['evaluated'] = sum('preparation_required' not in r['quality']['flags'] and
                                       'read_or_decode_error' not in r['quality']['flags'] for r in rows)
        day['counts']['approved'] = sum(r['quality']['status'] == 'approved' and not r.get('duplicate_of') for r in rows)
        analyzed_ids = {r['imagen_id'] for r in rows if r.get('observations')}
        if day['counts']['analyzed'] != len(analyzed_ids) or set(day['analysis_ids']) != analyzed_ids:
            changed.add(date)
    refresh(snapshot, changed)
    snapshot['quality_pipeline'] = {'version': VERSION, 'review_count': sum(r['quality']['status'] == 'review' for r in snapshot['images'].values())}
    return output
