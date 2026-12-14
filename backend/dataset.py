"""Ubicación de los datos preparados que consume la aplicación y su análisis."""
from pathlib import Path

from backend.storage import ROOT, digest, read


def prepare_on_open(root=ROOT):
    """Una sola entrada para preparar la fuente activa antes de abrir el visor."""
    if source(root)['type']=='prepared':
        from pipeline.preparation import prepare
        _,counts=prepare(root)
        return {'message':'Fotografías locales preparadas. No se consultó Gemini.',**counts}
    from pipeline.drive import Drive
    from pipeline.ingestion import sync_drive
    try:
        client=Drive()
    except Exception:
        return {'message':'No se pudo conectar con Drive. Se conserva la preparación anterior. Ejecuta CONECTAR_DRIVE.cmd para comprobar la autorización.','connection_pending':True,'status':'connection_pending'}
    try:
        def show(row,stats):
            if stats['processed'] and (stats['processed']==1 or stats['processed']%10==0):
                print('  Preparadas en este lote:',stats['processed'],flush=True)
        result=sync_drive(client,read(root/'config.json'),progress=show,on_stage=lambda message:print(message,flush=True))
        pending=result['counts']['quality_pending']
        message=('Preparación finalizada con '+str(pending)+' fotografías pendientes por errores; se reintentarán en la siguiente ejecución.' if pending else
                 'Drive actualizado; se muestran las fotografías preparadas disponibles.')
        if not result['inventory_complete']:
            message='La consulta de Drive quedó incompleta. Se conserva el último estado disponible.'
        return {'message':message,'counts':result['counts'],'quality_run':result['quality_run'],
                'status':result['status']}
    except Exception:
        return {'message':'La preparación se interrumpió. Se conserva el avance para continuar en la siguiente ejecución.','preparation_pending':True,'status':'interrupted'}


def add_gallery(snapshot,root=ROOT,drive=False,manifest=None,data=None):
    """La disponibilidad de fotografías es independiente de las observaciones de IA."""
    from collections import defaultdict
    import hashlib
    from pipeline.quality import quality_key
    days=defaultdict(list)
    months=defaultdict(list)
    counts={'received':len(snapshot['images']),'ready':0,'review':0,'rejected':0,'duplicates':0,'pending':0}
    cfg=read(root/'config.json')
    data=root/'data' if data is None else data
    records=manifest if manifest is not None else read(data/'manifest.json',{'images':[]})
    manifest={r['imagen_id']:r for r in records['images']} if drive else {}
    from pipeline.ingestion import in_scope
    scope_ids=[key for key,row in snapshot['images'].items() if not drive or in_scope(row,cfg)]
    scope_set=set(scope_ids)
    counts['received']=len(scope_ids)
    if not drive:
        directory,local=prepared_paths(root)
        catalog=read(local/'quality/catalog.json',{}).get('images',{})
    for key,row in sorted(snapshot['images'].items(),key=lambda p:(p[1].get('reference_datetime') or '',p[0])):
        if key not in scope_set:
            continue
        quality=row.get('quality',{})
        status=quality.get('status')
        if drive and manifest.get(key,{}).get('quality_version')!=quality_key(manifest.get(key,row),cfg):
            counts['pending']+=1
            continue
        if row.get('duplicate_of'):
            counts['duplicates']+=1
            continue
        if row.get('source_status','present')!='present' or row.get('processing',{}).get('status') in ('pending','preparing','source_error'):
            counts['pending']+=1
            continue
        if status=='rejected':
            counts['rejected']+=1
            continue
        if status=='review':
            label='pending' if any(f in quality.get('flags',[]) for f in ('not_evaluated','preparation_required')) else 'review'
            counts[label]+=1
            continue
        date=row.get('reference_date')
        if drive:
            original=manifest.get(key,{})
            derivative=original.get('derivative') or {}
            path=(data/'cache'/derivative.get('file','')).resolve()
            original_file=data/'originals'/(str(original.get('sha256'))+'.bin')
            valid_cache=path.parent==(data/'cache').resolve() and path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==derivative.get('sha256')
            valid_original=(original_file.parent==(data/'originals').resolve() and original_file.is_file() and
                            hashlib.sha256(original_file.read_bytes()).hexdigest()==original.get('sha256'))
            available=bool(original and original.get('quality_version')==quality_key(original,cfg) and (valid_cache or valid_original))
        else:
            from pipeline.preparation import media_path
            record=catalog.get(key)
            path=(local/'quality/cache'/record['derivative']['file']) if record and record.get('derivative') else media_path(directory,key)
            available=path.is_file()
        if status!='approved' or not available or not date:
            counts['pending']+=1
            continue
        counts['ready']+=1
        days[date].append(key)
        months[date[:7]].append(key)
    snapshot['gallery']={'days':dict(days),'months':dict(months),'latest_day':max(days,default=None),
                         'counts':counts,'image_ids':scope_ids,'inventory_count':len(snapshot['images']),
                         'period_months':cfg.get('ingestion',{}).get('months',[]) if drive else [],
                         'source':'Drive' if drive else 'Fotografías locales'}
    return snapshot


def quality_snapshot(manifest,cfg,images):
    """Vista sin IA, construida en memoria sin crear resúmenes vacíos en disco."""
    import calendar
    from collections import defaultdict
    from pipeline.aggregate import summarize
    from backend.storage import envelope
    grouped=defaultdict(list)
    for row in images.values():
        if row.get('reference_date'):
            grouped[row['reference_date']].append(row)
    days={}
    for date,rows in sorted(grouped.items()):
        count=len(rows)
        days[date]=envelope(proyecto_id=cfg['proyecto_id'],date=date,source_fingerprint='',partial=True,
            counts={'inventoried':count,'evaluated':sum(bool(r['quality'].get('metrics')) for r in rows),
                    'approved':sum(r['quality']['status']=='approved' for r in rows),'selected':sum(bool(r.get('selected')) for r in rows),
                    'analyzed':0,'omitted':count},image_ids=[r['imagen_id'] for r in rows],analysis_ids=[],imagenes_visualizador=[],
            summary='Fotografías preparadas. El análisis de la obra queda pendiente.',metrics=summarize([]),limitations=[],status='analysis_pending')
    months={}
    for month in sorted({date[:7] for date in days}):
        dates=[date for date in days if date.startswith(month)]
        year,num=map(int,month.split('-'))
        months[month]={'month':month,'source_fingerprint':'','coverage':{'calendar_days':calendar.monthrange(year,num)[1],
                      'inventoried_days':len(dates),'selected_days':sum(days[d]['counts']['selected']>0 for d in dates),'analyzed_days':0},
                      'summary':'Fotografías preparadas del mes. El análisis de la obra queda pendiente.','imagenes_visualizador':[]}
    project=envelope(proyecto_id=cfg['proyecto_id'],nombre=cfg['nombre'],months=[{'month':m,'source_fingerprint':''} for m in months],
        days=[{'date':d,'status':r['status'],'counts':r['counts']} for d,r in days.items()],latest_analyzed_day=None,
        status='analysis_pending',partial=True,inventory_complete=manifest.get('inventory_complete',False),source_folder=cfg['drive_folder_id'])
    return {'project':project,'days':days,'months':months,'images':images,'preview':False}


def source(root=ROOT):
    value = read(root / 'config.json', {}).get('data_source', {'type': 'pipeline'})
    if value.get('type')=='auto':
        # Una autorización existente activa Drive para todas las entradas del programa.
        # Si caduca, se conserva Drive y su caché; no se sustituye por la muestra.
        return {**value,'type':'pipeline' if (root/'.secrets/token.json').is_file() else 'prepared'}
    if value.get('type') not in ('prepared', 'pipeline'):
        raise RuntimeError('data_source.type debe ser auto, prepared o pipeline en config.json.')
    return value


def prepared_paths(root=ROOT):
    settings = source(root)
    if settings['type'] != 'prepared':
        raise RuntimeError('La fuente activa no es un conjunto de imágenes preparadas.')
    value = settings.get('path')
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError('Falta data_source.path en config.json.')
    candidate = Path(value)
    directory = (candidate if candidate.is_absolute() else root / candidate).resolve()
    results = root / 'data/resultados' / digest(str(directory))[:16]
    return directory, results


def load_input(root=ROOT):
    directory, _ = prepared_paths(root)
    document = read(directory / 'snapshot.json')
    if not isinstance(document, dict) or not isinstance(document.get('snapshot'), dict):
        raise RuntimeError('No se encontró un snapshot.json válido en la entrada configurada.')
    snapshot = document['snapshot']
    for key in ('images', 'days', 'months', 'project'):
        if not isinstance(snapshot.get(key), dict):
            raise RuntimeError('El conjunto preparado no contiene la sección ' + key + '.')
    return document


def load_prepared(root=ROOT):
    document = load_input(root)
    _, results_dir = prepared_paths(root)
    results = read(results_dir / 'results.json')
    if results and results.get('images'):
        from pipeline.results import apply_results
        document = apply_results(document, results)
    from pipeline.preparation import overlay
    return overlay(document, root)['snapshot']


def prepared_media(image_id, root=ROOT):
    if not image_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in image_id):
        return None
    document = load_input(root)
    if image_id not in document['snapshot']['images']:
        return None
    directory, _ = prepared_paths(root)
    media_root = (directory / 'media').resolve()
    image = media_root / (image_id + '.jpg')
    if image.resolve().parent != media_root or not image.is_file():
        return None
    # La navegación solo lee: nunca prepara, descarga ni llama a Gemini.
    _, local = prepared_paths(root)
    if (local / 'quality/catalog.json').exists():
        from pipeline.preparation import current_record
        record = current_record(image_id, document['snapshot']['images'][image_id], directory, local, read(root / 'config.json'))
        if record and record.get('derivative'):
            return local / 'quality/cache' / record['derivative']['file']
        # Original local para inspeccionar una alerta de preparación en /review.
    return image
