import hashlib
import io
import re
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageOps
import numpy as np
from backend.storage import DATA, ROOT, digest, envelope, now, read, write
from pipeline.inventory import source_version, export_csv

TRANSFORM_VERSION = 'orientation-fit1600-v1'

def rotation(row, cfg):
    angle = cfg.get('rotation_by_camera', {}).get(row.get('camera_id'), 0)
    if angle not in (0,90,180,270):
        raise ValueError('Rotación de cámara debe ser 0, 90, 180 o 270 grados')
    return angle

def transform_version(row, cfg):
    angle = rotation(row,cfg)
    return f'{TRANSFORM_VERSION}-manual{angle}-v2' if angle else TRANSFORM_VERSION

def rotate_cached(manifest,cfg):
    """Corrección documentada de orientación en derivados; no lee ni altera Drive."""
    changes=[]
    for row in manifest['images']:
        derivative=row.get('derivative')
        if not row['selected'] or not derivative or derivative['source_version']!=row['source_version']:
            continue
        target_version=transform_version(row,cfg)
        if derivative['transform_version']==target_version:
            continue
        match=re.search(r'-manual(0|90|180|270)-v2$',derivative['transform_version'])
        old_angle=int(match[1]) if match else 0
        angle=rotation(row,cfg)
        key=digest([row['imagen_id'],row['source_version'],target_version])+'.jpg'
        source=DATA/'cache'/derivative['file']
        if not source.is_file():
            raise RuntimeError('Falta derivado local; ejecuta quality para recuperarlo antes de girar.')
        with Image.open(source) as image:
            corrected=image.rotate((angle-old_angle)%360,expand=True)
            corrected.save(DATA/'cache'/key,'JPEG',quality=85)
            new={**derivative,'file':key,'transform_version':target_version,'width':corrected.width,'height':corrected.height}
        changes.append({'imagen_id':row['imagen_id'],'source_version':row['source_version'],'original_sha256':row['sha256'],
                        'previous_derivative':derivative,'new_derivative':new,'manual_rotation_degrees':angle,'changed_at':now(),
                        'reason':'Corrección de orientación de cámara tras revisión visual; sin filtros estéticos'})
        row['derivative']=new
        row['quality_version']=digest([row['source_version'],cfg['quality'],target_version])
        row['quality']['status']='review'
        row.pop('review',None)
    if changes:
        write(DATA/'orientation-history.json',read(DATA/'orientation-history.json',[])+changes)
        write(DATA/'manifest.json',manifest)
        write(DATA/'quality-report.json',envelope(images=[{k:r.get(k) for k in ('imagen_id','name','reference_datetime','quality','sha256','duplicate_of','derivative')} for r in manifest['images'] if r['selected']]))
        export_csv(manifest['images'])
    return len(changes)

def inspect_bytes(content, thresholds):
    import cv2
    with Image.open(io.BytesIO(content)) as raw:
        raw.verify()
    with Image.open(io.BytesIO(content)) as raw:
        exif = raw.getexif()
        capture = exif.get(36867) or exif.get(306)
        oriented = ImageOps.exif_transpose(raw).convert('RGB')
        gray = np.asarray(oriented.convert('L'))
        mean = float(gray.mean())
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        flags = []
        if mean < thresholds['dark_mean']:
            flags.append('probable_severe_darkness')
        if blur < thresholds['blur_variance']:
            flags.append('probable_blur')
        if oriented.width < thresholds['min_width']:
            flags.append('low_resolution')
        return oriented.copy(), {'status': 'review', 'flags': flags,
            'metrics': {'mean_luminance': round(mean, 2), 'laplacian_variance': round(blur, 2),
                        'width': oriented.width, 'height': oriented.height},
            'exif_datetime_raw': str(capture) if capture else None,
            'reasons': ['Requiere revisión humana de pertenencia, encuadre, privacidad y utilidad por tarea']}

def prune_cache(cfg, protected=()):
    directory = DATA / 'cache'
    files = sorted(directory.glob('*.jpg'), key=lambda p:p.stat().st_mtime)
    total = sum(p.stat().st_size for p in files)
    limit = cfg['cache_max_mb'] * 1024 * 1024
    for path in files:
        if total <= limit:
            break
        if path.name in protected:
            continue
        total -= path.stat().st_size
        path.unlink()

def quality(drive, manifest, cfg):
    hashes = {}
    for row in manifest['images']:
        if row.get('sha256'):
            hashes.setdefault(row['sha256'], row['imagen_id'])
    for row in manifest['images']:
        if not row['selected']:
            continue
        try:
            meta = drive.metadata(row['drive_file_id'])
            if source_version(meta) != row['source_version']:
                row['quality'] = {'status':'review', 'flags':['source_changed_rerun_inventory']}
                row['derivative'] = None
                continue
            version = transform_version(row,cfg)
            key = digest([row['imagen_id'], row['source_version'], version]) + '.jpg'
            path = DATA / 'cache' / key
            if row.get('quality_version') == digest([row['source_version'],cfg['quality'],version]) and path.exists():
                continue
            content = drive.content(row['drive_file_id'])
            # Confirm source did not change during download.
            if source_version(drive.metadata(row['drive_file_id'])) != row['source_version']:
                raise RuntimeError('source_changed_during_read')
            image, report = inspect_bytes(content, cfg['quality'])
            exif_raw = report.get('exif_datetime_raw')
            if exif_raw:
                try:
                    exif_reference = datetime.strptime(exif_raw, '%Y:%m:%d %H:%M:%S').isoformat()
                    row['captured_at'] = exif_reference
                    row['capture_source'] = 'exif_unverified_camera_clock'
                    if row.get('reference_date') and exif_reference[:10] != row['reference_date']:
                        if 'exif_date_discrepancy' not in row['date_flags']:
                            row['date_flags'].append('exif_date_discrepancy')
                        report['flags'].append('exif_date_discrepancy')
                except ValueError:
                    report['flags'].append('invalid_exif_datetime')
            sha = hashlib.sha256(content).hexdigest()
            other = hashes.get(sha)
            row['sha256'] = sha
            row['duplicate_of'] = other if other != row['imagen_id'] else None
            hashes.setdefault(sha, row['imagen_id'])
            if row['duplicate_of']:
                report['flags'].append('exact_duplicate')
                report['reasons'].append('No demuestra nueva actividad ni requiere inferencia repetida')
            image.thumbnail((1600,1600))
            if rotation(row,cfg):
                image=image.rotate(rotation(row,cfg),expand=True)
            path.parent.mkdir(parents=True, exist_ok=True)
            image.save(path, 'JPEG', quality=85)
            row['derivative'] = {'file': key, 'transform_version': version, 'source_version': row['source_version'], 'width':image.width,'height':image.height}
            row['quality'] = report
            from backend.storage import validate
            validate('image_asset', row)
            row['quality_version'] = digest([row['source_version'],cfg['quality'],version])
            row['evaluated_at'] = now()
            row.pop('review', None)
            prune_cache(cfg, [key])
        except Exception as exc:
            row['quality'] = {'status':'review','flags':['read_or_decode_error'],'error_type':type(exc).__name__}
            row['derivative'] = None
        write(DATA / 'manifest.json', manifest)
    # Recompute canonical duplicates after changed/deleted sources. Do not retain stale links.
    canonical = {}
    for row in sorted(manifest['images'], key=lambda r:(r.get('reference_datetime') or '',r['imagen_id'])):
        if not row.get('sha256') or 'source_changed_rerun_inventory' in row['quality']['flags']:
            continue
        first = canonical.setdefault(row['sha256'],row['imagen_id'])
        duplicate = first if first != row['imagen_id'] else None
        if duplicate != row.get('duplicate_of'):
            row['quality']['status'] = 'review'
            row.pop('review', None)
        row['duplicate_of'] = duplicate
        row['quality']['flags'] = [f for f in row['quality']['flags'] if f != 'exact_duplicate']
        if duplicate:
            row['quality']['flags'].append('exact_duplicate')
    write(DATA / 'manifest.json', manifest)
    export_csv(manifest['images'])
    write(DATA / 'quality-report.json', envelope(images=[{k:r.get(k) for k in ('imagen_id','name','reference_datetime','quality','sha256','duplicate_of','derivative')} for r in manifest['images'] if r['selected']]))
    return manifest

def review(manifest, image_id, status, reason, privacy):
    row = next((r for r in manifest['images'] if r['imagen_id'] == image_id), None)
    if row is None:
        raise ValueError('Imagen no inventariada')
    if not reason.strip():
        raise ValueError('La revisión necesita motivo')
    if status == 'approved' and (not row.get('sha256') or not row.get('derivative') or row.get('duplicate_of') or row['date_flags']):
        raise ValueError('No aprobar duplicados, fechas discrepantes ni imágenes no evaluadas')
    row['quality']['status'] = status
    row['privacy_status'] = privacy
    row['review'] = {'reason':reason,'reviewed_at':now(),'source_version':row['source_version']}
    history = read(DATA / 'review-history.json', [])
    history.append({'imagen_id':image_id, 'status':status, 'privacy_status':privacy, **row['review']})
    write(DATA / 'review-history.json', history)
    write(DATA / 'manifest.json', manifest)
    export_csv(manifest['images'])
