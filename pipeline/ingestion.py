"""Drive → calidad local → selección temporal provisional. Nunca consulta Gemini."""
import argparse
import os
from datetime import date
from collections import defaultdict
from copy import deepcopy

from backend.storage import DATA, ROOT, digest, now, read, write
from pipeline.catalog import current_source, append_event
from pipeline.inventory import inventory, spaced, export_csv
from pipeline.quality import quality, fresh_quality, prune_cache
from pipeline.process import exclusive_run

VERSION='ingesta-drive-v1'


def effective_config(cfg):
    result=deepcopy(cfg)
    settings=cfg.get('ingestion',{})
    months=settings.get('months',[])
    try:
        if not isinstance(months,list) or any(not isinstance(m,str) or len(m)!=7 or date.fromisoformat(m+'-01').strftime('%Y-%m')!=m for m in months):
            raise ValueError()
    except ValueError:
        raise RuntimeError('Los meses deben tener formato YYYY-MM; una lista vacía permite todos.') from None
    count=settings.get('photos_per_day',cfg.get('photos_per_day',4))
    limit=settings.get('batch_size',settings.get('max_images_per_run',50))
    if type(count) is not int or count<1 or type(limit) is not int or limit<1:
        raise RuntimeError('Configura cantidades positivas para fotos por día y preparación por ejecución.')
    result['months']=months
    result['photos_per_day']=count
    return result


def in_scope(row,cfg):
    """Las fechas desconocidas se inspeccionan, sin atribuirlas a un mes."""
    months=cfg.get('ingestion',{}).get('months',[])
    day=row.get('reference_date')
    return not months or not day or day[:7] in months


def select_temporal(manifest,cfg):
    """La selección no cambia utilidad, privacidad ni estados de análisis."""
    groups=defaultdict(list)
    day_rows=defaultdict(list)
    for row in manifest['images']:
        row['selected']=False
        day=row.get('reference_date')
        if day:
            day_rows[day].append(row)
        if not current_source(row):
            reason='source_not_confirmed'
        elif row.get('processing',{}).get('status')=='source_error':
            reason='source_error_pending'
        elif not fresh_quality(row,cfg):
            reason='quality_pending'
        elif row['quality']['status']!='approved':
            reason='quality_'+row['quality']['status']
        elif not row.get('reference_datetime') or row.get('date_flags'):
            reason='reference_time_review_required'
        elif cfg['months'] and day[:7] not in cfg['months']:
            reason='outside_configured_selection_months'
        elif row.get('duplicate_of'):
            reason='exact_duplicate_no_new_inference'
        else:
            # Cámara desconocida se conserva como grupo explícitamente no confirmado.
            groups[(day,row.get('camera_id'))].append(row)
            reason='not_selected_temporal_limit'
        row['selection_reason']=reason
    for (day,camera),rows in groups.items():
        ordered=sorted(rows,key=lambda r:(r['reference_datetime'],r['imagen_id']))
        for row in spaced(ordered,cfg['photos_per_day']):
            row['selected']=True
            row['selection_reason']='provisional_spaced_after_quality'
    days=[]
    for day,rows in sorted(day_rows.items()):
        present=[r for r in rows if current_source(r)]
        refs=sorted(r['reference_datetime'] for r in present if r.get('reference_datetime'))
        chosen=[r['imagen_id'] for r in sorted(rows,key=lambda r:(r.get('reference_datetime') or '',r['imagen_id'])) if r['selected']]
        days.append({'date':day,'observed_images':len(present),'retained_unconfirmed_images':len(rows)-len(present),
                     'evaluated_images':sum(fresh_quality(r,cfg) for r in present),
                     'quality_review_images':sum(r['quality']['status']=='review' and fresh_quality(r,cfg) for r in present),
                     'quality_rejected_images':sum(r['quality']['status']=='rejected' for r in present),
                     'duplicate_images':sum(bool(r.get('duplicate_of')) for r in present),
                     'selected_ids':chosen,'observed_first_reference':refs[0] if refs else None,
                     'observed_last_reference':refs[-1] if refs else None,
                     'camera_identity_unconfirmed':any(not r.get('camera_id') for r in present),
                     'timezone_confirmed':cfg.get('timezone') is not None,
                     'expected_images':None,'missing_expected_images':None,
                     'provisional':True})
    candidates=[{k:r.get(k) for k in ('imagen_id','source_version','source_status','sha256','quality_version','reference_datetime','camera_id','duplicate_of','selected','selection_reason')}
                for r in manifest['images']]
    payload={'version':'seleccion-temporal-v1','photos_per_day_per_camera':cfg['photos_per_day'],
             'policy':'Momentos espaciados entre fotografías útiles disponibles; todas las horas.',
             'provisional':True,'reason':'Sin cierre definitivo del día ni pauta de captura institucional confirmada.',
             'inventory_complete':manifest['inventory_complete'],'days':days,'candidates':candidates}
    version=digest(payload)
    previous=read(DATA/'temporal-selection.json')
    if previous and previous['selection_version']!=version:
        append_event(DATA/'history/events.jsonl',{'kind':'selection_version','record':previous})
    document=previous if previous and previous['selection_version']==version else {
        **payload,'selection_version':version,'generated_at':now()}
    write(DATA/'temporal-selection.json',document)
    manifest['temporal_selection_version']=version
    write(DATA/'manifest.json',manifest)
    export_csv(manifest['images'])
    return document


def report(manifest,cfg,status,run_id,started,quality_stats=None):
    images=manifest.get('images',[])
    present=[r for r in images if current_source(r)]
    scoped=[r for r in present if in_scope(r,cfg)]
    known_sizes=[int(str(r.get('source_metadata',{}).get('size'))) for r in present
                 if str(r.get('source_metadata',{}).get('size','')).isdigit()]
    value={'version':VERSION,'run_id':run_id,'started_at':started,'finished_at':now(),'status':status,
           'proyecto_id':cfg['proyecto_id'],'drive_folder_id':cfg['drive_folder_id'],
           'inventory_complete':manifest.get('inventory_complete',False),
           'counts':{'registered':len(images),'observed':len(present),'source_unconfirmed':len(images)-len(present),
                     'in_scope':len(scoped),'outside_period':len(present)-len(scoped),
                     'quality_current':sum(fresh_quality(r,cfg) for r in scoped),
                     'quality_pending':sum(not fresh_quality(r,cfg) for r in scoped),
                     'quality_review':sum(r['quality']['status']=='review' and fresh_quality(r,cfg) for r in scoped),
                     'selected':sum(r['selected'] for r in present),
                     'duplicates':sum(bool(r.get('duplicate_of')) for r in present),
                     'source_errors':sum(r.get('processing',{}).get('status')=='source_error' for r in scoped)},
           'months':cfg.get('ingestion',{}).get('months',[]),
           'quality_run':quality_stats or {},'selection_version':manifest.get('temporal_selection_version'),
           'inventory_errors':manifest.get('errors',[]),'gemini_requests':0,'drive_mutations':0,
           'observed_source_bytes':sum(known_sizes),'source_size_unknown_images':len(present)-len(known_sizes),
           'original_storage_bytes':sum(p.stat().st_size for p in (DATA/'originals').glob('*.bin')),
           'derivative_storage_bytes':sum(p.stat().st_size for p in (DATA/'cache').glob('*.jpg'))}
    write(DATA/'ingestion-report.json',value)
    append_event(DATA/'history/events.jsonl',{'kind':'preparation_run','record':value})
    return value


def sync_drive(drive,cfg,*,max_images=None,inventory_only=False,progress=None,complete=None,on_stage=None):
    cfg=effective_config(cfg)
    maximum=max_images if max_images is not None else cfg.get('ingestion',{}).get('batch_size',cfg.get('ingestion',{}).get('max_images_per_run',50))
    complete=(max_images is None) if complete is None else complete
    if type(maximum) is not int or maximum<1:
        raise RuntimeError('max_images debe ser un entero positivo.')
    started=now()
    run_id=digest([started,os.getpid()])[:24]
    with exclusive_run(DATA/'drive-job'):
        status='interrupted'
        quality_stats={}
        manifest=read(DATA/'manifest.json',{'images':[],'inventory_complete':False})
        scope={'proyecto_id':cfg['proyecto_id'],'drive_folder_id':cfg['drive_folder_id']}
        if manifest.get('source_scope') and manifest['source_scope']!=scope:
            raise RuntimeError('Este catálogo pertenece a otra fuente. Conserva sus datos y utiliza otra instancia para el otro proyecto.')
        try:
            if on_stage:on_stage('Consultando las fotografías de Drive y sus fechas…')
            manifest=inventory(drive,cfg)
            manifest['ingestion_version']=VERSION
            manifest['preparation_scope']={'months':cfg.get('ingestion',{}).get('months',[])}
            write(DATA/'manifest.json',manifest)
            if inventory_only:
                status='inventory_only' if manifest['inventory_complete'] else 'inventory_incomplete'
            else:
                candidates=[r for r in manifest['images'] if current_source(r) and in_scope(r,cfg)]
                pending=[]
                for row in sorted(candidates,key=lambda r:(r.get('reference_datetime') or '',r['imagen_id'])):
                    if not fresh_quality(row,cfg) or row.get('processing',{}).get('status')=='source_error':
                        pending.append(row['imagen_id'])
                quality_stats={'processed':0,'reused':len(candidates)-len(pending),'restored':0,
                               'download_attempts':0,'downloads':0,'source_errors':0,'batches':0}
                if on_stage:on_stage(f'{len(candidates)} fotos en el período; {len(pending)} nuevas, modificadas o pendientes; {quality_stats["reused"]} reutilizadas.')
                targets=pending if complete else pending[:maximum]
                for offset in range(0,len(targets),maximum):
                    batch=set(targets[offset:offset+maximum])
                    if on_stage:on_stage(f'Preparando fotos {offset+1} a {min(offset+maximum,len(targets))} de {len(targets)} pendientes…')
                    quality(drive,manifest,cfg,all_images=True,trust_inventory=True,
                            require_derivative=False,progress=progress,image_ids=batch)
                    batch_stats=manifest['last_quality_run']
                    for key in ('processed','restored','download_attempts','downloads','source_errors'):
                        quality_stats[key]+=batch_stats[key]
                    quality_stats['batches']+=1
                # Un archivo que falla se intenta una vez por ejecución; no bloquea las demás fotos.
                select_temporal(manifest,cfg)
                # Solo las seleccionadas necesitan una copia de consulta disponible en caché.
                quality(drive,manifest,cfg,trust_inventory=True,require_derivative=True)
                quality_stats['restored']+=manifest['last_quality_run']['restored']
                protected=[r['derivative']['file'] for r in manifest['images'] if r['selected'] and r.get('derivative')]
                prune_cache(cfg,protected)
                remaining=any(current_source(r) and in_scope(r,cfg) and (not fresh_quality(r,cfg) or r.get('processing',{}).get('status')=='source_error') for r in manifest['images'])
                status=('partial' if remaining else 'complete') if manifest['inventory_complete'] else 'inventory_incomplete'
            return report(manifest,cfg,status,run_id,started,quality_stats)
        finally:
            if status=='interrupted':
                current=read(DATA/'manifest.json',manifest)
                report(current,cfg,status,run_id,started,quality_stats)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory-only',action='store_true',help='Consultar metadatos sin descargar fotografías.')
    parser.add_argument('--max-images',type=int,help='Máximo de imágenes nuevas o modificadas que se preparan en esta ejecución.')
    args=parser.parse_args(argv)
    cfg=read(ROOT/'config.json')
    effective_config(cfg)
    if args.max_images is not None and args.max_images<1:
        raise RuntimeError('--max-images debe ser positivo.')
    if not cfg.get('drive_folder_id'):
        raise RuntimeError('Configura drive_folder_id en config.json.')
    from pipeline.drive import Drive
    last=[0]
    def show(row,stats):
        if stats['processed']!=last[0]:
            last[0]=stats['processed']
            print('Preparadas/intentadas:',stats['processed'],'·',row['imagen_id'],'·',row.get('processing',{}).get('status'),flush=True)
    result=sync_drive(Drive(),cfg,max_images=args.max_images,inventory_only=args.inventory_only,progress=show,
                      on_stage=lambda message:print(message,flush=True))
    print('Sin solicitudes a Gemini. Estado:',result['status'])
    print('Resumen:',result['counts'])
    print('Trabajo de esta ejecución:',result['quality_run'])
    print('Consulta el reporte de limpieza y las alertas desde dIAra.')
    return 0 if result['inventory_complete'] else 2
