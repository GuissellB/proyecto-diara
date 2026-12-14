import hashlib
import re
from copy import deepcopy
from datetime import datetime
from backend.storage import DATA, digest, now, read, write
from pipeline.inventory import source_version, export_csv
from pipeline.catalog import archive_asset, current_source

from pipeline.quality_core import TRANSFORM, VERSION, evaluate, orientation, roi_for

TRANSFORM_VERSION = TRANSFORM


def rotation(row, cfg):
    return orientation(row, cfg)['degrees']


def transform_version(row, cfg):
    return TRANSFORM + '-' + digest(orientation(row, cfg))[:16]


def rotate_cached(manifest, cfg):
    """Reconstruye siempre desde bytes originales, nunca sobre un derivado ya girado."""
    changes = []
    for row in manifest['images']:
        old = row.get('derivative')
        if not row['selected'] or not old or old['source_version'] != row['source_version']:
            continue
        version = transform_version(row, cfg)
        if old['transform_version'] == version:
            continue
        original = DATA / 'originals' / (row['sha256'] + '.bin')
        if not original.is_file():
            raise RuntimeError('Falta original local; ejecuta quality para recuperarlo antes de orientar.')
        content = original.read_bytes()
        if hashlib.sha256(content).hexdigest() != row['sha256']:
            raise RuntimeError('El original local cambió; recuperarlo con quality antes de orientar.')
        image, report = evaluate(content, cfg['quality'], orientation(row, cfg), roi_for(row, cfg))
        image.thumbnail((1600, 1600))
        key = digest([row['imagen_id'], row['source_version'], version]) + '.jpg'
        image.save(DATA / 'cache' / key, 'JPEG', quality=85)
        row['derivative'] = {'file': key, 'transform_version': version, 'source_version': row['source_version'],
                             'width': image.width, 'height': image.height,
                             'sha256': hashlib.sha256((DATA / 'cache' / key).read_bytes()).hexdigest()}
        changes.append({'imagen_id': row['imagen_id'], 'source_version': row['source_version'],
                        'original_sha256': row['sha256'], 'previous_derivative': old,
                        'new_derivative': row['derivative'], 'changed_at': now(), 'orientation': orientation(row, cfg)})
        row['quality'] = report
        if row.get('date_flags'):
            row['quality']['status'] = 'review'
            row['quality']['flags'].extend(row['date_flags'])
        row['quality_version'] = quality_key(row, cfg)
        row.pop('review', None)
    if changes:
        write(DATA / 'orientation-history.json', read(DATA / 'orientation-history.json', []) + changes)
        write(DATA / 'manifest.json', manifest)
        export_csv(manifest['images'])
    return len(changes)


def inspect_bytes(content, thresholds):
    return evaluate(content, thresholds)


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

def quality_key(row, cfg):
    return digest([VERSION, row['source_version'], cfg['quality'], transform_version(row,cfg),
                   row.get('camera_id'), row.get('reference_datetime'), row.get('reference_date'), row.get('date_flags',[])])


def original_path(row):
    sha = row.get('sha256')
    return DATA / 'originals' / (sha+'.bin') if isinstance(sha,str) and re.fullmatch(r'[a-f0-9]{64}',sha) else None


def derivative_path(row):
    name = (row.get('derivative') or {}).get('file','')
    return DATA / 'cache' / name if re.fullmatch(r'[a-f0-9]{64}\.jpg',name) else None


def fresh_quality(row, cfg, require_derivative=False):
    if row.get('quality_version') != quality_key(row,cfg):
        return False
    original=original_path(row)
    if original is None or not original.is_file() or hashlib.sha256(original.read_bytes()).hexdigest()!=row['sha256']:
        return False
    if not row['quality'].get('metrics') and row.get('processing',{}).get('status')!='invalid_file':
        return False
    if not require_derivative or row.get('processing',{}).get('status')=='invalid_file':
        return True
    cached=derivative_path(row)
    return bool(cached and cached.is_file() and hashlib.sha256(cached.read_bytes()).hexdigest()==(row.get('derivative') or {}).get('sha256'))


def restore_derivative(row,cfg):
    """Recupera una copia de consulta desde bytes locales; no consulta Drive ni IA."""
    path=derivative_path(row)
    if path is None or not fresh_quality(row,cfg):
        return None
    image,_=evaluate(original_path(row).read_bytes(),cfg['quality'],orientation(row,cfg),roi_for(row,cfg))
    image.thumbnail((1600,1600))
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.jpg.tmp')
    image.save(temp,'JPEG',quality=85)
    temp.replace(path)
    return path


def processing_status(row):
    if not row['quality'].get('metrics'):
        return 'invalid_file'
    return {'approved':'prepared','review':'quality_review','rejected':'quality_rejected'}[row['quality']['status']]


def quality(drive, manifest, cfg, *, all_images=False, max_images=None, trust_inventory=False,
            require_derivative=True, retry_invalid=False, progress=None, image_ids=None):
    """Mide nuevos bytes, conserva revisiones y restaura derivados desde el original local."""
    if max_images is not None and (type(max_images) is not int or max_images<1):
        raise RuntimeError('El límite de preparación debe ser positivo.')
    targets=[r for r in manifest['images'] if current_source(r) and (all_images or r['selected'])
             and (image_ids is None or r['imagen_id'] in image_ids)]
    for row in targets:
        orientation(row,cfg)
        roi_for(row,cfg)
    stats={'processed':0,'reused':0,'restored':0,'download_attempts':0,'downloads':0,'source_errors':0}
    for row in sorted(targets,key=lambda r:(r.get('reference_datetime') or '',r['imagen_id'])):
        before=deepcopy(row)
        stage='source'
        try:
            if not trust_inventory:
                if source_version(drive.metadata(row['drive_file_id']))!=row['source_version']:
                    row['quality']={'status':'review','flags':['source_changed_rerun_inventory']}
                    row['processing']={'status':'source_error','reason':'source_changed_rerun_inventory'}
                    row['derivative']=None
                    write(DATA/'manifest.json',manifest)
                    continue
            fresh=fresh_quality(row,cfg)
            invalid=row.get('processing',{}).get('status')=='invalid_file'
            if fresh and not (retry_invalid and invalid):
                if not require_derivative or fresh_quality(row,cfg,True):
                    row['processing']={'status':processing_status(row)}
                    stats['reused']+=1
                    continue
            restoring=fresh and not invalid
            if not restoring and max_images is not None and stats['processed']>=max_images:
                continue
            previous=before
            if previous.get('evaluated_at'):
                archive_asset(DATA,previous)
            row['processing']={'status':'preparing'}
            write(DATA/'manifest.json',manifest)
            if not restoring:
                stats['processed']+=1
            original=original_path(row)
            bound_version=row.get('original_source_version') or (row.get('derivative') or {}).get('source_version')
            if original and original.is_file() and bound_version==row['source_version']:
                content=original.read_bytes()
                stage='integrity'
                if hashlib.sha256(content).hexdigest()!=row['sha256']:
                    raise RuntimeError('Original local alterado; conservar evidencia antes de restaurarlo.')
            else:
                stage='source'
                stats['download_attempts']+=1
                content=drive.content(row['drive_file_id'])
                stats['downloads']+=1
                if source_version(drive.metadata(row['drive_file_id']))!=row['source_version']:
                    raise RuntimeError('source_changed_during_read')
                row['sha256']=hashlib.sha256(content).hexdigest()
                original=original_path(row)
                original.parent.mkdir(parents=True,exist_ok=True)
                stage='integrity'
                if original.is_file() and hashlib.sha256(original.read_bytes()).hexdigest()!=row['sha256']:
                    raise RuntimeError('Original local alterado; no sobrescribirlo.')
                if not original.exists():
                    original.write_bytes(content)
                row['original_source_version']=row['source_version']
            stage='decode'
            image,report=evaluate(content,cfg['quality'],orientation(row,cfg),roi_for(row,cfg))
            raw=report.get('exif_datetime_raw')
            if raw:
                try:
                    row['captured_at']=datetime.strptime(raw,'%Y:%m:%d %H:%M:%S').isoformat()
                    row['capture_source']='exif_unverified_camera_clock'
                    if row.get('reference_date') and row['captured_at'][:10]!=row['reference_date']:
                        row['date_flags']=sorted(set(row['date_flags']+['exif_date_discrepancy']))
                except ValueError:
                    report['informational_flags'].append('invalid_exif_datetime')
            if row.get('date_flags'):
                report['status']='review'
                report['flags'].extend(row['date_flags'])
            stage='derivative'
            image.thumbnail((1600,1600))
            version=transform_version(row,cfg)
            key=digest([row['imagen_id'],row['source_version'],version])+'.jpg'
            path=DATA/'cache'/key
            path.parent.mkdir(parents=True,exist_ok=True)
            temp=path.with_suffix('.jpg.tmp')
            image.save(temp,'JPEG',quality=85)
            temp.replace(path)
            row['derivative']={'file':key,'transform_version':version,'source_version':row['source_version'],
                               'width':image.width,'height':image.height,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
            if restoring:
                row['quality']=previous['quality']
                stats['restored']+=1
            else:
                row['quality']=report
                row['quality_version']=quality_key(row,cfg)
                row['evaluated_at']=now()
                row.pop('review',None)
            row['processing']={'status':processing_status(row)}
            from backend.storage import validate
            validate('image_asset',row)
        except Exception as exc:
            if stage=='decode':
                row['quality']={'status':'review','flags':['read_or_decode_error'],'error_type':type(exc).__name__}
                row['quality_version']=quality_key(row,cfg)
                row['evaluated_at']=now()
                row['derivative']=None
                row.pop('review',None)
                row['processing']={'status':'invalid_file'}
            else:
                # Un error de acceso, integridad o disco no es una valoración de la foto.
                row['processing']={'status':'source_error','reason': 'local_integrity_error' if stage=='integrity' else
                                   'source_access_error' if stage=='source' else 'local_preparation_error',
                                   'error_type':type(exc).__name__}
                stats['source_errors']+=1
        finally:
            if row!=before:
                write(DATA/'manifest.json',manifest)
            if progress and row!=before:
                progress(row,stats)
    canonical={}
    for row in sorted(manifest['images'],key=lambda r:(r.get('reference_datetime') or '',r['imagen_id'])):
        row['duplicate_of']=None
        row['quality']['flags']=[f for f in row['quality']['flags'] if f!='exact_duplicate']
        if not current_source(row) or not row.get('sha256') or not row['quality'].get('metrics') or row.get('processing',{}).get('status')=='source_error':
            continue
        first=canonical.setdefault(row['sha256'],row['imagen_id'])
        if first!=row['imagen_id']:
            row['duplicate_of']=first
            row['quality']['flags'].append('exact_duplicate')
    manifest['last_quality_run']=stats
    write(DATA/'manifest.json',manifest)
    export_csv(manifest['images'])
    return manifest


def review_queues(manifest):
    """Colas derivadas del catálogo; no duplica el registro en archivos adicionales."""
    return {'images':[r for r in manifest['images'] if current_source(r) and
            not r.get('duplicate_of') and r['quality']['status']=='review' and r.get('processing',{}).get('status') in ('quality_review','invalid_file')],
            'source_errors':[r for r in manifest['images'] if
            r.get('processing',{}).get('status')=='source_error' or not current_source(r)]}


def review(manifest, image_id, status, reason, privacy=None, reviewer=None, cfg=None):
    row = next((r for r in manifest['images'] if r['imagen_id'] == image_id), None)
    if row is None:
        raise ValueError('Imagen no inventariada')
    if not reason.strip():
        raise ValueError('La revisión necesita motivo')
    if status not in ('approved','review','rejected') or privacy not in (None,'not_reviewed','local_reviewed'):
        raise ValueError('Estado de revisión o privacidad inválido.')
    if status=='approved' and (not current_source(row) or row.get('processing',{}).get('status') in ('source_error','preparing','pending')):
        raise ValueError('Primero verifica la fuente y completa su preparación.')
    if status=='approved' and manifest.get('ingestion_version'):
        from backend.storage import config
        if not fresh_quality(row,cfg or config(),True):
            raise ValueError('La medición o su derivado cambió; sincroniza antes de aprobar.')
    if status == 'approved' and (not row.get('sha256') or not row.get('derivative') or row.get('duplicate_of') or row['date_flags']):
        raise ValueError('No aprobar duplicados, fechas discrepantes ni imágenes no evaluadas')
    archive_asset(DATA,row)
    row['quality']['status'] = status
    row['processing'] = {'status':processing_status(row)}
    if privacy is not None:
        row['privacy_status'] = privacy
    row['review'] = {'reason':reason,'reviewed_at':now(),'source_version':row['source_version'],'quality_version':row.get('quality_version','legacy')}
    if reviewer:
        row['review']['reviewer']=reviewer
    history = read(DATA / 'review-history.json', [])
    history.append({'imagen_id':image_id, 'status':status, 'privacy_status':row['privacy_status'], **row['review']})
    write(DATA / 'review-history.json', history)
    write(DATA / 'manifest.json', manifest)
    export_csv(manifest['images'])
    if manifest.get('ingestion_version'):
        from pipeline.ingestion import select_temporal, effective_config
        from backend.storage import config
        select_temporal(manifest,effective_config(cfg or config()))
