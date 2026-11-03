import csv
import re
from datetime import date, datetime
from collections import defaultdict
from backend.storage import DATA, envelope, read, write, digest

def dates(name, path):
    flags = []
    folders = re.findall(r'\d{4}-\d{2}-\d{2}', path)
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
    if ref and folder_date and ref[:10] != folder_date:
        flags.append('date_discrepancy')
    return {'camera_id': camera, 'reference_datetime': ref, 'reference_date': ref[:10] if ref else folder_date,
            'reference_source': 'filename' if ref else ('folder' if folder_date else None),
            'folder_date': folder_date, 'captured_at': None, 'capture_source': None,
            'timezone': None, 'date_flags': flags}

def source_version(meta):
    return digest({k: meta.get(k) for k in ('id','version','modifiedTime','md5Checksum','size')})

def inventory(drive, cfg):
    old = {r['imagen_id']: r for r in read(DATA / 'manifest.json', {'images': []})['images']}
    images, errors, excluded = [], [], []
    seen = set()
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
                if cfg['months'] and dt['reference_date'] and dt['reference_date'][:7] not in cfg['months']:
                    continue
                image_id = 'drive_' + meta['id']
                version = source_version(meta)
                row = {**dt, 'imagen_id': image_id, 'drive_file_id': meta['id'], 'drive_parent_id': folder,
                       'name': meta['name'], 'path': rel, 'source_uri': 'https://drive.google.com/file/d/' + meta['id'] + '/view',
                       'source_metadata': meta, 'source_version': version, 'selected': False,
                       'selection_reason': 'not_sampled', 'quality': {'status': 'review', 'flags': ['not_evaluated']},
                       'sha256': None, 'duplicate_of': None, 'privacy_status': 'not_reviewed', 'derivative': None}
                previous = old.get(image_id)
                if previous and previous['source_version'] == version:
                    row = {**previous, **dt, 'source_metadata': meta, 'path': rel}
                    row['date_flags'] = sorted(set(dt['date_flags'] + previous.get('date_flags', [])))
                from backend.storage import validate
                validate('image_asset', row)
                images.append(row)
    visit(cfg['drive_folder_id'], '')
    result = envelope(images=images, errors=errors, excluded_folders=excluded, inventory_complete=not errors)
    write(DATA / 'manifest.json', result)
    export_csv(images)
    return result

def export_csv(images):
    fields = ['imagen_id','name','path','reference_date','reference_datetime','camera_id','source_version','selected','selection_reason','sha256','duplicate_of']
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
        day = row['reference_date']
        if not day or row['date_flags']:
            row['selection_reason'] = 'date_review_required'
            continue
        if cfg.get('camera') and row['camera_id'] != cfg['camera']:
            row['selection_reason'] = 'different_or_unknown_camera'
            continue
        ref = row['reference_datetime']
        if not ref or not 6 <= int(ref[11:13]) < 18:
            row['selection_reason'] = 'outside_pilot_daytime_or_unknown_time'
            continue
        groups[day[:7]][day].append(row)
    months = cfg['months'] or spaced(sorted(groups), 3)
    if len(months) != 3:
        raise ValueError('El piloto requiere tres meses disponibles; configura months tras revisar inventario.')
    if any(not groups.get(month) for month in months):
        raise ValueError('Uno de los tres meses elegidos no tiene candidatas con cámara, fecha y hora válidas. Revisa el inventario.')
    for month in months:
        for day in spaced(sorted(groups[month]), cfg['days_per_month']):
            for row in spaced(sorted(groups[month][day], key=lambda r:(r['reference_datetime'],r['imagen_id'])), cfg['photos_per_day']):
                row['selected'] = True
                row['selection_reason'] = 'partial_pilot_spaced_daytime_same_camera'
    manifest['sample_policy'] = {'months': months, 'days_per_month': cfg['days_per_month'], 'photos_per_day': cfg['photos_per_day'], 'camera': cfg.get('camera'), 'partial': True}
    write(DATA / 'manifest.json', manifest)
    export_csv(manifest['images'])
    return manifest
