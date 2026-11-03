import calendar
from collections import defaultdict
from backend.storage import DATA, digest, envelope, read, save_valid, write
from pipeline.analysis import current_analysis

LIMITS = ['Muestra parcial: no describe exhaustivamente la obra.', 'Las fotos no determinan avance físico ni cumplimiento.', 'Un día sin imágenes no demuestra inactividad.']
CONSTRUCTION_GROUPS=('construction_elements','visible_materials','apparent_processes')
ELEMENT_NAMES={'column':'columnas','beam':'vigas','slab':'losas','wall':'muros','masonry':'mampostería','reinforcement':'armaduras','formwork':'encofrados','scaffolding':'andamios','roof_structure':'estructura de cubierta','stairs':'escaleras','foundation':'cimentaciones'}
MATERIAL_NAMES={'concrete':'concreto','reinforcing_steel':'acero de refuerzo','blocks':'bloques','bricks':'ladrillos','timber':'madera','metal_profiles':'perfiles metálicos','aggregate':'agregados'}

def construction_observations(analyses):
    result={}
    for group in CONSTRUCTION_GROUPS:
        categories=defaultdict(lambda:{'labels':set(),'evidence':[]})
        for a in analyses:
            for item in a['observations'].get(group,[]):
                entry=categories[item['category']]
                entry['labels'].add(item['label'])
                entry['evidence'].append({'imagen_id':a['imagen_id'],**{k:item[k] for k in ('label','certainty','evidence','visible_location','limitations')}})
        result[group]=[{'category':key,'labels':sorted(value['labels']),'evidence':value['evidence']} for key,value in sorted(categories.items())]
    extended=sum(a['observations'].get('observations_schema_version') in ('1.1','1.2') for a in analyses)
    result['construction_details_coverage']={'status':'complete' if analyses and extended==len(analyses) else 'partial' if extended else 'not_extracted',
        'extended_images':extended,'legacy_images':len(analyses)-extended}
    return result

def monthly_construction(days):
    result={}
    for group in CONSTRUCTION_GROUPS:
        categories=defaultdict(lambda:{'labels':set(),'days':set(),'evidence':[]})
        for day in days:
            for item in day['metrics'].get(group,[]):
                entry=categories[item['category']]
                entry['labels'].update(item['labels']);entry['days'].add(day['date']);entry['evidence'].extend(item['evidence'])
        result[group]=[{'category':key,'labels':sorted(value['labels']),'days':sorted(value['days']),'evidence':value['evidence']} for key,value in sorted(categories.items())]
    return result

def summarize(analyses):
    counts = [a['observations']['people_visible'] for a in analyses if a['observations']['people_visible'] is not None]
    activities = defaultdict(list)
    statuses = []
    machines = defaultdict(list)
    for a in analyses:
        statuses.append(a['observations']['activity_status'])
        for machine in a['observations']['machinery']:
            machines[machine['type']].append({'imagen_id':a['imagen_id'], **machine})
        for item in a['observations']['activities']:
            activities[item['label']].append({'imagen_id':a['imagen_id'],'evidence':item['evidence'],'certainty':item['certainty']})
    state = 'actividad_observada' if 'actividad_observada' in statuses else ('sin_actividad_visible' if statuses and all(s=='sin_actividad_visible' for s in statuses) else ('indeterminada' if statuses else 'sin_evidencia_utilizable'))
    return {'activity_status':state,'people_per_capture_range':[min(counts),max(counts)] if counts else None,
            'machinery':[{'type':kind,'visible_count_range':([min(cs),max(cs)] if (cs:=[m['count_visible'] for m in rows if m['count_visible'] is not None]) else None),'evidence':rows} for kind,rows in sorted(machines.items())],
            'activities':[{'label':k,'evidence':v} for k,v in sorted(activities.items())],**construction_observations(analyses)}

def narrative(analyses):
    if not analyses:
        return 'Resumen pendiente: no hay análisis vigente revisado para esta muestra.'
    if any(a['observations'].get('observations_schema_version') in ('1.1','1.2') for a in analyses):
        facts=construction_observations(analyses)
        visible=sorted({(ELEMENT_NAMES if group=='construction_elements' else MATERIAL_NAMES).get(item['category'],e['label'])
            for group in ('construction_elements','visible_materials') for item in facts[group]
            for e in item['evidence'] if e['certainty']=='observed'})
        tentative=sorted({e['label'] for item in facts['apparent_processes'] for e in item['evidence'] if e['certainty']=='possible'})
        parts=['En las fotos analizadas de esta muestra se observan: '+', '.join(visible)+'.'] if visible else ['No hay elementos o materiales identificados con certeza suficiente en la muestra.']
        metrics=summarize(analyses)
        if metrics['people_per_capture_range']:
            low,high=metrics['people_per_capture_range']
            parts.append(f'Personas visibles por captura: {low}'+(f' a {high}' if low!=high else '')+'; no es un total de personas únicas del día.')
        machines=sorted({m['type'] for a in analyses for m in a['observations']['machinery']})
        if machines:parts.append('Equipos identificados por el modelo: '+', '.join(machines[:4])+(' y otras identificaciones conservadas en las evidencias' if len(machines)>4 else '')+'. La presencia no confirma su operación.')
        if tentative:parts.append('Hay indicios compatibles con '+', '.join(tentative)+'; no confirman ejecución ni duración del trabajo.')
        parts.append('La presencia de personal o equipos no equivale a avance físico.')
        return ' '.join(parts)
    descriptions = list(dict.fromkeys(a['observations']['description'] for a in analyses))
    return 'En las fotografías analizadas de la muestra: ' + ' '.join(descriptions[:3])

def build(manifest,cfg,preview=False):
    output_root=DATA/"preview" if preview else DATA
    analysis_by_id={}
    grouped = defaultdict(list)
    for row in manifest['images']:
        if row['reference_date']:
            grouped[row['reference_date']].append(row)
    days = []
    for day, rows in sorted(grouped.items()):
        usable = [r for r in rows if r['selected'] and r['quality']['status']=='approved' and not r.get('duplicate_of') and r.get('privacy_status')=='local_reviewed']
        analyses = []
        for row in usable:
            a = current_analysis(row,cfg)
            if a and (a['human_review']['status']=='approved' or (preview and a['human_review']['status']=='pending')):
                analyses.append(a)
                analysis_by_id[a['imagen_id']]=a
        accepted = {a['imagen_id'] for a in analyses}
        viewer = [r['imagen_id'] for r in sorted(usable,key=lambda r:r['reference_datetime'] or '') if r['imagen_id'] in accepted]
        selected = [r for r in rows if r['selected']]
        state = 'analyzed' if analyses else ('rejected' if selected and all(r['quality']['status']=='rejected' for r in selected) else ('analysis_pending' if usable else ('quality_review' if selected else 'not_sampled')))
        summary = narrative(analyses)
        if state == 'rejected':
            summary = 'Sin evidencia utilizable en la muestra seleccionada: fotografías rechazadas en revisión. No implica ausencia de actividad.'
        elif state == 'quality_review':
            summary = 'Fotografías candidatas pendientes de revisión de calidad o privacidad. No hay análisis publicado.'
        sources = digest([rows,analyses,cfg,'aggregate-v3-category-summary',preview])
        output = envelope(date=day,source_fingerprint=sources,partial=True,
            counts={'inventoried':len(rows),'evaluated':sum(bool(r.get('sha256')) for r in rows),
                    'approved':sum(r['quality']['status']=='approved' for r in rows),'selected':sum(r['selected'] for r in rows),
                    'analyzed':len(analyses),'omitted':len(rows)-len(analyses)},
            image_ids=[r['imagen_id'] for r in rows],analysis_ids=[a['imagen_id'] for a in analyses],imagenes_visualizador=viewer,
            summary=summary,metrics=summarize(analyses),limitations=LIMITS,status=state)
        persist_version('daily',output_root/'analysis/days'/f'{day}.json',output)
        days.append(output)
    months = []
    for month in sorted({d['date'][:7] for d in days}):
        ds = [d for d in days if d['date'].startswith(month)]
        selected_days = [d for d in ds if d['counts']['selected']]
        analyzed = [d for d in ds if d['counts']['analyzed']]
        year,num = map(int,month.split('-'))
        representative, missing = [], []
        visual = cfg.get('visualization', {'representative_policy':'middle','overrides':{}})
        for d in analyzed:
            ids = d['imagenes_visualizador']
            override = visual.get('overrides',{}).get(d['date'])
            if override is not None:
                if override in ids:
                    representative.append(override)
                else:
                    missing.append({'date':d['date'],'reason':'Representativa indicada no tiene análisis vigente revisado; no se sustituye por otra fecha.'})
            elif ids:
                index = {'first':0,'middle':len(ids)//2,'last':len(ids)-1}.get(visual.get('representative_policy'))
                if index is None: raise ValueError('representative_policy debe ser first, middle o last')
                representative.append(ids[index])
        output = envelope(month=month,partial=True,source_fingerprint=digest([d['source_fingerprint'] for d in ds]),
            coverage={'calendar_days':calendar.monthrange(year,num)[1],'inventoried_days':len(ds),
                      'valid_days':sum(d['counts']['approved']>0 for d in ds),'selected_days':len(selected_days),'analyzed_days':len(analyzed),
                      'activity_observed_days':sum(d['metrics']['activity_status']=='actividad_observada' for d in analyzed),
                      'sample_coverage':len(analyzed)/len(selected_days) if selected_days else None},
            analyzed_dates=[d['date'] for d in analyzed],day_ids=[d['date'] for d in ds],
            omitted_photos=sum(d['counts']['omitted'] for d in ds),imagenes_visualizador=representative,
            missing_representatives=missing,
            latest_analyzed_day=analyzed[-1]['date'] if analyzed else None,
            activities=[{'label':label,'days':sorted({d['date'] for d in analyzed if any(a['label']==label for a in d['metrics']['activities'])})} for label in sorted({a['label'] for d in analyzed for a in d['metrics']['activities']})],
            summary=('Síntesis de '+str(len(analyzed))+' días analizados de la muestra. '+narrative([analysis_by_id[image_id] for d in analyzed for image_id in d['analysis_ids']])) if analyzed else 'Resumen mensual pendiente: aún no hay inferencias revisadas.',limitations=LIMITS,**monthly_construction(analyzed))
        persist_version('monthly',output_root/'analysis/months'/f'{month}.json',output)
        months.append(output)
    project = envelope(nombre=cfg['nombre'],months=[{'month':m['month'],'source_fingerprint':m['source_fingerprint']} for m in months],
        days=[{'date':d['date'],'status':d['status'],'counts':d['counts']} for d in days],
        latest_analyzed_day=max((d['date'] for d in days if d['counts']['analyzed']),default=None),
        partial=True,status='ready' if any(d['counts']['analyzed'] for d in days) else 'analysis_pending',
        inventory_complete=manifest.get('inventory_complete',False),source_folder=cfg['drive_folder_id'])
    save_valid('work',output_root/'proyecto.json',project)
    return project

def persist_version(kind,path,value):
    old = read(path)
    if old and old['source_fingerprint']==value['source_fingerprint']:
        return
    if old:
        write(DATA/'history'/kind/(path.stem+'-'+old['source_fingerprint']+'.json'),old)
    save_valid(kind,path,value)
