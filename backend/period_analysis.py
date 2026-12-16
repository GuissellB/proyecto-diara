"""Planes y resultados diarios/mensuales. La consulta solo lee resultados vigentes."""
import hashlib
import re
from functools import lru_cache
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from backend.storage import ROOT, digest, read


@lru_cache(maxsize=4)
def _manifest(path,mtime,size):
    return {r['imagen_id']:r for r in read(Path(path),{'images':[]})['images']}


def manifest_rows(path):
    if not path.is_file():return {}
    stat=path.stat()
    return _manifest(str(path),stat.st_mtime_ns,stat.st_size)


def media_input(snapshot,image_id,root=ROOT):
    from backend.dataset import source,prepared_paths,prepared_media,project_media
    if not re.fullmatch(r'[A-Za-z0-9_-]+',image_id):return None
    project=snapshot.get('gallery',{}).get('project_input')
    if project:return project_media(project,image_id,root)
    if source(root)['type']=='prepared':
        directory,_=prepared_paths(root)
        # La muestra ya está orientada; conservar exactamente los bytes enviados.
        if read(root/'config.json').get('data_source',{}).get('orientation',{}).get('mode')=='already_prepared':
            path=directory/'media'/(image_id+'.jpg')
            return path if path.is_file() else None
        return prepared_media(image_id,root)
    manifest=root/'data/manifest.json'
    if not manifest.is_file():return None
    row=manifest_rows(manifest).get(image_id)
    if not row or not row.get('derivative'):return None
    path=root/'data/cache'/row['derivative']['file']
    if path.resolve().parent!=(root/'data/cache').resolve():return None
    if not path.is_file() and root==ROOT:
        # El muestreo del período puede necesitar fotos fuera de la caché de ingesta.
        from pipeline.quality import restore_derivative
        if restore_derivative(row,read(root/'config.json')) is None:return None
    if not path.is_file():return None
    return path if hashlib.sha256(path.read_bytes()).hexdigest()==row['derivative']['sha256'] else None


MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
          'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')


def natural_date(date):
    value = datetime.fromisoformat(date)
    return f'{value.day} de {MONTHS[value.month-1]} de {value.year}'


def narrative_prompt(kind, inputs, root=ROOT):
    """Misma regla editorial para todos los períodos, con sus fechas reales."""
    names = {'day': 'diario', 'month': 'mensual', 'comparison': 'comparacion'}
    def instructions(name):
        return (root/'prompts'/(name + '.txt')).read_text(encoding='utf8').strip()

    dates = dict.fromkeys(natural_date(item['date']) for item in inputs)
    return '\n\n'.join([
        instructions(names[kind]),
        'Fechas de las fotografías en orden cronológico: ' + ' / '.join(dates) + '.',
        instructions('materiales'),
        instructions('avance'),
    ])


def sampling(cfg, project, camera, month):
    return cfg.get('period_sampling', {}).get(project, {}).get(camera, {}).get(month)


def period_schema(root, count):
    schema = read(root/'schemas/period_observations.json')
    if count > 4:
        schema['properties']['photo_observations']['maxItems'] = count
    return schema


def priority_dates(dates, evidence, limit):
    """Reservar días de avance y distribuir los demás sin repetir fechas."""
    from pipeline.inventory import spaced
    dates = sorted(set(dates))
    priority = sorted(set(dates).intersection(evidence))
    if len(priority) >= limit:
        return spaced(priority, limit)
    chosen = set(priority)
    for day in (dates[0], dates[-1]):
        if len(chosen) < limit:
            chosen.add(day)
    if not priority:
        return spaced(dates, limit)
    while len(chosen) < min(limit, len(dates)):
        def distance(day):
            return min(abs((datetime.fromisoformat(day)-datetime.fromisoformat(d)).days) for d in chosen)
        chosen.add(max((d for d in dates if d not in chosen), key=distance))
    return sorted(chosen)


def monthly_context(snapshot, period, camera, root):
    context, evidence, activity = [], {}, {}
    records = ledgers(root)
    for day in sorted(snapshot['gallery']['days']):
        if not day.startswith(period + '-'):
            continue
        try:
            current = plan(snapshot, 'day', day, camera, root)
        except (ValueError, FileNotFoundError):
            continue
        record = cached(current, root, records)
        if not record:
            continue
        result = record['result']
        context.append({'date': day, 'summary': result['summary'], 'input_key': record['job']['input_key']})
        by_id = {item['photo_id']: item['imagen_id'] for item in record['job']['inputs']}
        # Una acción observada permite elegir una toma, no certificar un avance.
        moments = {p['photo_id']: datetime.fromisoformat(p['date']) for p in record['job']['inputs']}
        def relevance(photo):
            stamp = moments[photo['photo_id']]
            return (bool((photo.get('activity') or '').strip()),
                    any(m.get('operating') in ('observed', 'possible') for m in photo.get('machinery', [])),
                    bool(photo.get('machinery') and photo.get('people_visible')),
                    -abs(stamp.hour * 60 + stamp.minute - 780))
        photos = result['photo_observations']
        if any((photo.get('activity') or '').strip() for photo in photos):
            activity[day] = by_id[max(photos, key=relevance)['photo_id']]
        if result['comparison_status'] == 'visible_construction_change':
            for change in result['changes']:
                if supports_progress(change):
                    evidence[day] = by_id[change['to_photo']]
                    break
    return context, evidence, activity


def supports_progress(change):
    return (change['change_kind'] == 'permanent_work' and change['certainty'] == 'visible'
            and change['interpretation'] == 'compatible_with_construction_progress')


def available(snapshot,period,camera,kind,all_ready=False):
    ready={key for ids in snapshot.get('gallery',{}).get('days',{}).values() for key in ids}
    return [(key,row) for key,row in snapshot['images'].items() if key in ready and row.get('camera_id')==camera
            and (all_ready or row.get('selected')) and (row.get('reference_date')==period if kind=='day' else (row.get('reference_date') or '').startswith(period+'-'))
            and row.get('reference_datetime')]


def time_sample(rows, limit):
    """Fotos en orden. Repartir por tiempo transcurrido, incluso con ráfagas."""
    if limit < 2:
        raise ValueError('Se necesitan al menos dos posiciones temporales.')
    if len(rows) <= limit:
        return rows
    stamps = [datetime.fromisoformat(row['reference_datetime']) for _, row in rows]
    indices = [0]
    for n in range(1, limit - 1):
        target = stamps[0] + (stamps[-1] - stamps[0]) * n / (limit - 1)
        candidates = range(indices[-1] + 1, len(rows) - (limit - n - 1))
        indices.append(min(candidates, key=lambda i: abs(stamps[i] - target)))
    return [rows[i] for i in indices + [len(rows) - 1]]


def activity_dates(dates, evidence, activity, limit):
    """Conservar extremos, avances y labores sin concentrar la muestra en una semana."""
    if limit < 2:
        raise ValueError('Se necesitan al menos dos fechas para el muestreo.')
    if len(dates) <= limit:
        return dates
    chosen = {dates[0], dates[-1]}
    for pool in (evidence, activity, dates):
        remaining = sorted(set(pool).intersection(dates) - chosen)
        while remaining and len(chosen) < limit:
            def distance(day):
                return min(abs((datetime.fromisoformat(day) - datetime.fromisoformat(d)).days) for d in chosen)
            best = max(remaining, key=distance)
            chosen.add(best)
            remaining.remove(best)
    return sorted(chosen)


def sample_scope(project, kind, period, camera, policy, image_ids):
    """Una selección explícita solo sirve mientras siga vigente su galería."""
    return digest([project, kind, period, camera, policy, sorted(image_ids)])


@lru_cache(maxsize=4)
def _saved_samples(path, mtime, size):
    samples = {}
    for key, record in read(path, {}).get('records', {}).items():
        scope = record.get('sample_scope')
        if scope and record.get('status') == 'accepted':
            samples[scope] = (key, [item['imagen_id'] for item in record['job']['inputs']])
    return samples


def _saved_sequence(snapshot, kind, period, camera, policy, candidates, root, context):
    path = root/'data/analysis/periods.json'
    if not path.is_file():
        return None
    stat = path.stat()
    project = snapshot['project'].get('proyecto_id', 'limoncito')
    scope = sample_scope(project, kind, period, camera, policy, (key for key, _ in candidates))
    sample = _saved_samples(path, stat.st_mtime_ns, stat.st_size).get(scope)
    if not sample:
        return None
    key, ids = sample
    wanted = set(ids)
    chosen = [pair for pair in candidates if pair[0] in wanted]
    if not chosen or [i for i, _ in chosen] != ids:
        return None
    try:
        current = _sequence_job(snapshot, kind, period, camera, chosen, root, context)
    except (ValueError, FileNotFoundError):
        return None
    # La clave incorpora las fotos verificadas, el modelo, el prompt y el contexto diario.
    return current if current['input_key'] == key else None


def plan(snapshot,kind,period,camera,root=ROOT):
    """Solo conservar la muestra anterior para las versiones históricas exactas."""
    if kind == 'comparison':
        return _legacy_plan(snapshot,kind,period,camera,root)
    if kind not in ('day','month') or not camera:
        raise ValueError('Indica período y cámara confirmada.')
    datetime.strptime(period, '%Y-%m-%d' if kind == 'day' else '%Y-%m')
    cfg = read(root/'config.json')
    project = snapshot['project'].get('proyecto_id','limoncito')
    policy = sampling(cfg,project,camera,period[:7]) or {'day': 6, 'month': 8}
    candidates = sorted(available(snapshot,period,camera,kind,all_ready=True),
                        key=lambda pair:(pair[1]['reference_datetime'],pair[0]))
    if not candidates:
        raise ValueError('No hay fotos listas para este período y cámara.')
    context, evidence, activity = (monthly_context(snapshot,period,camera,root)
                                   if kind == 'month' else (None, {}, {}))
    saved = _saved_sequence(snapshot, kind, period, camera, policy, candidates, root, context)
    if saved:
        return saved
    if any(row.get('selected') for _, row in candidates):
        try:
            legacy = _legacy_plan(snapshot,kind,period,camera,root,context,evidence)
        except ValueError:
            legacy = None
        if legacy and legacy.get('previous_key'):
            return legacy
    # No gastar una posición en una captura uniforme. No cambiar la galería.
    candidates = [pair for pair in candidates
                  if pair[1].get('quality', {}).get('metrics', {}).get('luminance_std') != 0]
    if not candidates:
        raise ValueError('No hay fotografías con información visual para el período.')
    if kind == 'day':
        chosen = time_sample(candidates, policy['day'])
    else:
        dates = sorted({row['reference_date'] for _,row in candidates})
        chosen = []
        for date in activity_dates(dates, evidence, activity, policy['month']):
            rows = [pair for pair in candidates if pair[1]['reference_date'] == date]
            preferred = evidence.get(date) or activity.get(date)
            def rank(pair):
                stamp = datetime.fromisoformat(pair[1]['reference_datetime'])
                return (pair[0] != preferred, abs(stamp.hour * 60 + stamp.minute - 780), pair[0])
            chosen.append(min(rows,key=rank))
    return _sequence_job(snapshot,kind,period,camera,chosen,root,context)


def _legacy_plan(snapshot,kind,period,camera,root,context=None,evidence=None):
    if kind not in ('day','month','comparison') or not camera:raise ValueError('Indica período y cámara confirmada.')
    cfg = read(root/'config.json')
    project = snapshot['project'].get('proyecto_id', 'limoncito')
    policy = sampling(cfg, project, camera, period[:7]) if kind != 'comparison' else None
    if kind=='comparison':
        start,end=period.split('..')
        datetime.strptime(start,'%Y-%m-%d');datetime.strptime(end,'%Y-%m-%d')
        if start>end:raise ValueError('La fecha inicial debe ser anterior a la posterior.')
        candidates=available(snapshot,start,camera,'day')
        if end!=start:candidates+=available(snapshot,end,camera,'day')
        candidates=sorted(candidates,key=lambda pair:(pair[1]['reference_datetime'],pair[0]))
    else:
        datetime.strptime(period,'%Y-%m-%d' if kind=='day' else '%Y-%m')
        candidates=sorted(available(snapshot,period,camera,kind,all_ready=bool(policy)),key=lambda pair:(pair[1]['reference_datetime'],pair[0]))
    if not candidates:raise ValueError('No hay fotos seleccionadas y listas para este período y cámara.')
    if kind=='comparison':
        if start==end:
            if len(candidates)<2:raise ValueError('Se necesitan dos tomas distintas.')
            chosen=[candidates[0],candidates[-1]]
        else:
            chosen=[]
            for date in (start,end):
                rows=[pair for pair in candidates if pair[1]['reference_date']==date]
                if not rows:raise ValueError('Faltan fotografías listas en una de las fechas.')
                chosen.append(min(rows,key=lambda pair:abs(int(pair[1]['reference_datetime'][11:13])*60+int(pair[1]['reference_datetime'][14:16])-13*60)))
    elif kind=='day':
        from pipeline.inventory import spaced
        chosen=spaced(candidates, policy['day'] if policy else 4)
    else:
        dates=sorted({row['reference_date'] for _,row in candidates})
        if policy:
            dates = priority_dates(dates, evidence, policy['month'])
        elif len(dates)>4:
            first,last=datetime.fromisoformat(dates[0]),datetime.fromisoformat(dates[-1])
            targets=[first+(last-first)*i/3 for i in range(4)]
            selected=[]
            for target in targets:
                selected.append(min((d for d in dates if d not in selected),key=lambda d:abs((datetime.fromisoformat(d)-target).total_seconds())))
            dates=sorted(selected)
        chosen=[]
        for date in dates:
            rows=[pair for pair in candidates if pair[1]['reference_date']==date]
            if policy:
                from pipeline.inventory import spaced
                rows = spaced(rows, policy['day'])
                if date in evidence:
                    chosen.append(next((pair for pair in rows if pair[0] == evidence[date]), rows[0]))
                    continue
            def rank(pair):
                stamp=pair[1]['reference_datetime'];minutes=int(stamp[11:13])*60+int(stamp[14:16])
                return (abs(minutes-13*60),0 if pair[0].startswith('drive_') else 1,pair[0])
            chosen.append(min(rows,key=rank))
    return _sequence_job(snapshot, kind, period, camera, chosen, root,
                         context if kind == 'month' else None)


def exact_pair_job(snapshot, before_id, after_id, root=ROOT):
    """Usar las dos tomas del visor, sin volver a muestrear por fecha."""
    from datetime import datetime
    ready = {i for ids in snapshot['gallery']['days'].values() for i in ids}
    if before_id not in ready or after_id not in ready:
        raise ValueError('Las dos fotografías deben estar listas en este proyecto.')
    chosen = [(i, snapshot['images'][i]) for i in (before_id, after_id)]
    first, last = (row['reference_datetime'] for _, row in chosen)
    if datetime.fromisoformat(first) >= datetime.fromisoformat(last):
        raise ValueError('La foto inicial debe ser anterior a la posterior.')
    cameras = {row.get('camera_id') for _, row in chosen}
    if len(cameras) != 1:
        raise ValueError('Para analizar el cambio, elige dos fotos de la misma cámara.')
    camera = cameras.pop() or 'sin identificar'
    period = first[:10] + '..' + last[:10]
    job = _sequence_job(snapshot, 'comparison', period, camera, chosen, root)
    for item, (_, row) in zip(job['inputs'], chosen):
        if row.get('prepared_sha256') != item['sha256']:
            raise ValueError('Una fotografía cambió. Actualiza la página antes de analizar.')
    return job


def _sequence_job(snapshot, kind, period, camera, chosen, root, context=None):
    cfg = read(root/'config.json')
    inputs=[]
    for index,(image_id,row) in enumerate(chosen,1):
        path=media_input(snapshot,image_id,root)
        if path is None:raise ValueError('Falta una copia preparada de la selección.')
        inputs.append({'photo_id':('D' if kind=='day' else 'M' if kind=='month' else 'C')+str(index).zfill(2),'imagen_id':image_id,
            'date':row['reference_datetime'],'camera_id':camera,'source_version':row.get('source_version'),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'name':row.get('name',image_id)})
    prompt = narrative_prompt(kind, inputs, root)
    identity={'project_id':snapshot['project'].get('proyecto_id','limoncito'),'kind':kind,'period':period,'camera_id':camera,
        'inputs':inputs,'model':cfg['model']['name'],'thinking_level':'medium','prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
        'schema_sha256':digest(period_schema(root, len(inputs))),
        'quality_recipe':digest([cfg.get('quality'),cfg.get('rotation_by_camera'),cfg.get('data_source',{}).get('orientation')])}
    if kind=='month':
        identity['daily_context'] = context
    job = {**identity, 'input_key': digest(identity), 'prompt': prompt}
    # Solo estas solicitudes históricas exactas conservan la versión anterior.
    # Cualquier cambio en fotos, contexto, instrucciones o modelo da una clave nueva.
    previous = read(root/'prompts/compatibilidad.json', {}).get(job['input_key'])
    if previous:
        job['previous_key'] = previous
    return job


def ledgers(root=ROOT):
    records={}
    for path in (root/'data/entrada/periods.json',root/'data/analysis/periods.json'):
        records.update(read(path,{'records':{}}).get('records',{}))
    return records


def cached(job,root=ROOT,records=None):
    records = ledgers(root) if records is None else records
    record = records.get(job['input_key'])
    if not record and job.get('previous_key'):
        record = records.get(job['previous_key'])
    if record and record.get('status')=='accepted':
        try:validate(record['result'],job)
        except (ValueError,KeyError,TypeError):return None
        return record
    return None


def validate(result,job):
    import jsonschema
    schema=period_schema(Path(job.get('root',ROOT)), len(job['inputs']))
    def basic(value):
        if isinstance(value,dict):return {k:basic(v) for k,v in value.items() if k not in ('maxLength','minLength','maxItems','minItems')}
        if isinstance(value,list):return [basic(v) for v in value]
        return value
    # No volver a validar la definición del mismo esquema por cada día del mes.
    validator=jsonschema.validators.validator_for(schema)(basic(schema))
    try:validator.validate(result)
    except jsonschema.ValidationError as exc:raise ValueError('La respuesta no cumple la estructura requerida: '+exc.message[:150]) from None
    if len(job['inputs']) > 4:
        valid_dates = {natural_date(i['date']) for i in job['inputs']}
        summary = result['summary'].lower()
        dates = set(re.findall(r'\b\d{1,2} de [a-z]+ de \d{4}\b', summary))
        if not dates or not dates.issubset(valid_dates):
            raise ValueError('La fecha del resumen no corresponde a las tomas enviadas.')
    labels={i['photo_id']:i for i in job['inputs']}
    photos=result['photo_observations']
    if len(photos)!=len(labels) or {p['photo_id'] for p in photos}!=set(labels):raise ValueError('Las observaciones no corresponden a todas las fotos enviadas.')
    for change in result['changes']:
        if change['from_photo'] not in labels or change['to_photo'] not in labels or labels[change['from_photo']]['date']>=labels[change['to_photo']]['date']:
            raise ValueError('El cambio debe citar dos tomas cronológicas de esta selección.')
    return result


def provenance(record):
    return {'kind':'period_sequence','model':{'name':record['job']['model'],'version':record.get('model_returned',record['job']['model'])},
        'prompt_version':record['job']['kind']+'-'+record['job']['prompt_sha256'][:12],
        'generated_at':record.get('generated_at'),'usage_metadata':record.get('usage_metadata',{}),
        'input_key':record['job']['input_key'],'original_response':True,'photos_count':len(record['job']['inputs']),
        'requests':len(record.get('attempts',[])),
        'reported_tokens_all_attempts':sum((a.get('usage_metadata') or {}).get('totalTokenCount',0) for a in record.get('attempts',[])),
        'requests_without_usage':sum(a.get('usage_metadata') is None for a in record.get('attempts',[]))}


def progress_evidence(record):
    """Evidencia de la misma respuesta que el resumen, sin inferencias nuevas."""
    result, job = record['result'], record['job']
    changes = result['changes']
    status = result['comparison_status']
    if status == 'visible_construction_change' and any(
        supports_progress(change) for change in changes
    ):
        status = 'visible_progress'
    return {
        'status': status,
        'changes': deepcopy(changes),
        'unchanged': list(result['unchanged_visible_elements']),
        'limitations': list(result['limitations']),
        'photos': {item['photo_id']: item['imagen_id'] for item in job['inputs']},
        'daily_summaries': len(job.get('daily_context', [])),
    }


def overlay(snapshot,root=ROOT):
    """Las métricas proceden de la respuesta; nunca se reescribe el resumen."""
    cameras=sorted({r.get('camera_id') for r in snapshot['images'].values() if r.get('camera_id')})
    records=ledgers(root)
    ready={key for ids in snapshot.get('gallery',{}).get('days',{}).values() for key in ids}
    for key in ready:
        if not snapshot['images'][key].get('prepared_sha256'):
            path=media_input(snapshot,key,root)
            if path is not None:snapshot['images'][key]['prepared_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    for kind,table in (('day','days'),('month','months')):
        for period in snapshot.get(table,{}):
            accepted=[]
            for camera in cameras:
                try:job=plan(snapshot,kind,period,camera,root);job['root']=str(root);record=cached(job,root,records)
                except (ValueError,FileNotFoundError):continue
                if record:accepted.append(record)
            if not accepted:
                if any(r.get('job',{}).get('project_id')==snapshot['project'].get('proyecto_id','limoncito') and r['job'].get('kind')==kind and r['job'].get('period')==period for r in records.values()):
                    snapshot[table][period].update(summary='',status='analysis_pending')
                continue
            # Las cámaras se conservan como secuencias separadas en la respuesta.
            result=snapshot[table][period]
            result['camera_analyses']={r['job']['camera_id']:{'summary':r['result']['summary'],'provenance':provenance(r)} for r in accepted}
            record=accepted[0]
            result.update(summary=record['result']['summary'],status='analyzed',period_analysis=provenance(record),
                progress=progress_evidence(record),
                summary_image_ids=[i['imagen_id'] for i in record['job']['inputs']],analysis_camera=record['job']['camera_id'])
            if kind=='day':
                result.setdefault('counts',{})['analyzed']=len(record['job']['inputs'])
                result['analysis_ids']=list(result['summary_image_ids'])
            for image,photo in zip(record['job']['inputs'],record['result']['photo_observations']):
                # Orden del JSON no tiene que coincidir con el de las tomas.
                photo=next(p for p in record['result']['photo_observations'] if p['photo_id']==image['photo_id'])
                row=snapshot['images'][image['imagen_id']]
                if kind=='day' or not row.get('observations'):
                    row['observations']=deepcopy(photo)
                    row['analysis_review']={'status':'pending','reason':None}
                    row['analysis_provenance']=provenance(record)
    analyzed=[date for date,day in snapshot.get('days',{}).items() if day.get('period_analysis')]
    # Contar resúmenes diarios vigentes, no fotos del contexto mensual.
    for item in snapshot['project'].get('days', []):
        day = snapshot['days'].get(item['date'])
        if day and day.get('period_analysis'):
            item['status'] = day['status']
            item['counts'] = deepcopy(day['counts'])
    for period, month in snapshot.get('months', {}).items():
        daily_count = sum(d.startswith(period + '-') for d in analyzed)
        if daily_count:
            month.setdefault('coverage', {})['analyzed_days'] = daily_count
    if analyzed:
        snapshot['project']['latest_analyzed_day']=max(analyzed)
        snapshot['project']['status']='ready'
    return snapshot
