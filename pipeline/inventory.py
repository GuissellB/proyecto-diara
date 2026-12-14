import csv
import re
from datetime import date, datetime
from collections import defaultdict
from backend.storage import DATA, envelope, read, write, digest
from pipeline.catalog import archive_asset, current_source

def dates(name, path):
    flags = []
    folders = ['-'.join(parts) for parts in re.findall(r'(?<!\d)(\d{4})-?(\d{2})-?(\d{2})(?!\d)', path)]
    folder_date = None
    for candidate in folders:
        try:
            folder_date = date.fromisoformat(candidate).isoformat()
        except ValueError:
            flags.append('invalid_folder_date')
    match = re.search(r'(CAM_\d+)_(\d{8})_(\d{6})', name)
    ref = camera = None
    if match:
        camera = match[1]
        try:
            ref = datetime.strptime(match[2] + match[3], '%Y%m%d%H%M%S').isoformat()
        except ValueError:
            flags.append('invalid_filename_date')
    else:
        bridge = re.search(r'(?<!\d)(\d{8})-(\d{6})(?!\d)', name)
        if bridge:
            try:
                ref = datetime.strptime(bridge[1] + bridge[2], '%Y%m%d%H%M%S').isoformat()
            except ValueError:
                flags.append('invalid_filename_date')
    if ref and folder_date and ref[:10] != folder_date:
        flags.append('date_discrepancy')
    return {'camera_id': camera, 'reference_datetime': ref, 'reference_date': ref[:10] if ref else folder_date,
            'reference_source': 'filename' if ref else ('folder' if folder_date else None),
            'folder_date': folder_date, 'captured_at': None, 'capture_source': None,
            'timezone': None, 'date_flags': flags}

def source_version(meta):
    return digest({k: meta.get(k) for k in ('id','version','modifiedTime','md5Checksum','size')})

def inventory(drive, cfg):
    if not isinstance(cfg.get('drive_folder_id'), str) or not re.fullmatch(r'[A-Za-z0-9_-]+', cfg['drive_folder_id']):
        raise RuntimeError('Configura drive_folder_id antes de consultar Drive.')
    previous_manifest = read(DATA / 'manifest.json', {'images': []})
    scope = {'proyecto_id': cfg['proyecto_id'], 'drive_folder_id': cfg['drive_folder_id']}
    if previous_manifest.get('source_scope') and previous_manifest['source_scope'] != scope:
        raise RuntimeError('Este catálogo pertenece a otra fuente. Conserva sus datos y utiliza otra instancia para el otro proyecto.')
    old = {r['imagen_id']: r for r in previous_manifest['images']}
    images, errors, excluded = [], [], []
    seen = set()
    seen_images = set()
    def visit(folder, path):
        if folder in seen:
            return
        seen.add(folder)
        try:
            children = list(drive.children(folder))
        except Exception as exc:
            errors.append({'folder_id': folder, 'error_type': type(exc).__name__})
            return
        for meta in sorted(children, key=lambda r: (r['name'],r['id'])):
            rel = path + '/' + meta['name']
            if meta['mimeType'] == 'application/vnd.google-apps.folder':
                if meta['name'].casefold() == 'imagenes_tratadas':
                    excluded.append({'id': meta['id'], 'path': rel, 'reason': 'No corresponde a la obra según usuaria'})
                else:
                    visit(meta['id'], rel)
            elif meta['mimeType'].startswith('image/'):
                dt = dates(meta['name'], path)
                image_id = 'drive_' + meta['id']
                if image_id in seen_images:
                    continue
                seen_images.add(image_id)
                version = source_version(meta)
                row = {**dt, 'imagen_id': image_id, 'drive_file_id': meta['id'], 'drive_parent_id': folder,
                       'name': meta['name'], 'path': rel, 'source_uri': 'https://drive.google.com/file/d/' + meta['id'] + '/view',
                       'source_metadata': meta, 'source_version': version, 'selected': False,
                       'selection_reason': 'not_sampled', 'quality': {'status': 'review', 'flags': ['not_evaluated']},
                       'sha256': None, 'duplicate_of': None, 'privacy_status': 'not_reviewed', 'derivative': None,
                       'source_status': 'present', 'processing': {'status': 'pending'}}
                previous = old.get(image_id)
                if previous and previous['source_version'] == version:
                    row = {**previous, **{k:v for k,v in dt.items() if k not in ('captured_at','capture_source')},
                           'name': meta['name'], 'source_metadata': meta, 'path': rel, 'drive_parent_id': folder,
                           'source_status': 'present'}
                    if row.get('captured_at') and row.get('reference_date') and row['captured_at'][:10] != row['reference_date']:
                        row['date_flags'].append('exif_date_discrepancy')
                if previous and (previous['source_version'] != version or any(previous.get(k) != row.get(k) for k in ('name','path','reference_datetime','date_flags','source_status'))):
                    archive_asset(DATA, previous)
                from backend.storage import validate
                validate('image_asset', row)
                images.append(row)
    visit(cfg['drive_folder_id'], '')
    for image_id, previous in old.items():
        if image_id in seen_images:
            continue
        # No interpretar un error de acceso como eliminación del archivo o ausencia de obra.
        retained = {**previous, 'source_status': 'unconfirmed' if errors else 'not_observed',
                    'selected': False, 'selection_reason': 'source_not_confirmed_in_latest_inventory'}
        if retained != previous:
            archive_asset(DATA, previous)
        images.append(retained)
    result = envelope(proyecto_id=cfg['proyecto_id'], images=sorted(images,key=lambda r:r['imagen_id']),
                      source_scope=scope, errors=errors, excluded_folders=excluded, inventory_complete=not errors)
    write(DATA / 'manifest.json', result)
    export_csv(images)
    return result

def export_csv(images):
    fields = ['imagen_id','name','path','reference_date','reference_datetime','camera_id','source_version','source_status','selected','selection_reason','sha256','duplicate_of']
    with (DATA / 'manifest.csv').open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(images)

def spaced(items, count):
    if len(items) <= count:
        return items
    if count == 1:
        return [items[len(items)//2]]
    return [items[round(i*(len(items)-1)/(count-1))] for i in range(count)]

def sample(manifest, cfg):
    groups = defaultdict(lambda: defaultdict(list))
    for row in manifest['images']:
        row['selected'] = False
        row['selection_reason'] = 'not_sampled'
        if not current_source(row):
            row['selection_reason']='source_not_confirmed'
            continue
        day = row['reference_date']
        if not day or row['date_flags']:
            row['selection_reason'] = 'date_review_required'
            continue
        if cfg.get('camera') and row['camera_id'] != cfg['camera']:
            row['selection_reason'] = 'different_or_unknown_camera'
            continue
        ref = row['reference_datetime']
        window = cfg.get('sampling_hours')
        if window is not None and (not isinstance(window, list) or len(window) != 2 or
                any(type(v) is not int or not 0 <= v <= 24 for v in window) or window[0] == window[1]):
            raise ValueError('sampling_hours debe ser null o [hora_inicio, hora_fin], con horas entre 0 y 24.')
        hour = int(ref[11:13]) if ref else None
        inside = window is None or hour is not None and (window[0] <= hour < window[1] if window[0] < window[1] else hour >= window[0] or hour < window[1])
        if not inside:
            row['selection_reason'] = 'outside_configured_hours_or_unknown_time'
            continue
        groups[day[:7]][day].append(row)
    months = cfg['months'] or sorted(groups)
    if not months:
        raise ValueError('No hay fechas disponibles para muestrear; revisa el inventario y la configuración.')
    if any(not groups.get(month) for month in months):
        raise ValueError('Uno de los meses elegidos no tiene candidatas con cámara y fechas válidas. Revisa el inventario.')
    for month in months:
        for day in spaced(sorted(groups[month]), cfg['days_per_month']):
            for row in spaced(sorted(groups[month][day], key=lambda r:(r['reference_datetime'] or '',r['imagen_id'])), cfg['photos_per_day']):
                row['selected'] = True
                row['selection_reason'] = 'partial_sample_spaced_configured_sources_and_hours'
    manifest['sample_policy'] = {'months': months, 'days_per_month': cfg['days_per_month'], 'photos_per_day': cfg['photos_per_day'], 'camera': cfg.get('camera'), 'sampling_hours': cfg.get('sampling_hours'), 'partial': True}
    write(DATA / 'manifest.json', manifest)
    export_csv(manifest['images'])
    return manifest
