"""Proyección local de pruebas de prompt sobre la muestra, sin modificar su fuente."""
from copy import deepcopy

from backend.storage import digest


def input_identity(fixture):
    project = fixture['snapshot']['project']
    return digest({key: project.get(key) for key in ('nombre', 'proyecto_id')})


def compatible(fixture, results):
    return results.get('base_fingerprint') == digest(fixture) or results.get('input_identity') == input_identity(fixture)


def apply_results(fixture, results):
    if not compatible(fixture, results):
        raise ValueError('La muestra original cambió. Guarda tus resultados y ejecuta --reset antes de otra prueba.')
    output = deepcopy(fixture)
    snapshot = output['snapshot']
    changed = set()
    active = {}
    for image_id, result in results.get('images', {}).items():
        if image_id not in snapshot['images']:
            continue
        image = snapshot['images'][image_id]
        if result.get('input_record_fingerprint') and result['input_record_fingerprint'] != digest(image):
            continue
        image['observations'] = result['observations']
        image['analysis_review'] = {'status': 'pending', 'reason': None}
        image['analysis_provenance'] = result['provenance']
        changed.add(image['reference_date'])
        active[image_id] = result

    refresh(snapshot, changed)
    if active:
        snapshot['project']['generado_en'] = max(r['provenance']['generated_at'] for r in active.values())
    snapshot['preview'] = True
    snapshot['prompt_experiment'] = {'pending_review': True, 'updated_images': len(active)}
    return output


def refresh(snapshot, changed):
    from pipeline.aggregate import monthly_construction, narrative, summarize
    def analyses_for(day):
        return [{'imagen_id': key, 'observations': image['observations']}
                for key, image in sorted(snapshot['images'].items(),
                    key=lambda entry: (entry[1].get('reference_datetime') or '', entry[0]))
                if image['reference_date'] == day and image.get('observations')]

    for date in changed:
        day = snapshot['days'][date]
        analyses = analyses_for(date)
        ids = [a['imagen_id'] for a in analyses]
        selected = [r for r in snapshot['images'].values() if r['reference_date'] == date and r.get('selected')]
        state = ('analyzed' if ids else 'rejected' if selected and all(r['quality']['status'] == 'rejected' for r in selected)
                 else 'quality_review' if any(r['quality']['status'] == 'review' for r in selected) else 'analysis_pending')
        day.update(summary=narrative(analyses), metrics=summarize(analyses),
                   analysis_ids=ids, imagenes_visualizador=ids, status=state,
                   generado_en=max((image.get('analysis_provenance', {}).get('generated_at', '')
                                    for image in snapshot['images'].values()
                                    if image['reference_date'] == date and image.get('observations')),
                                   default=day['generado_en']))
        day['counts']['analyzed'] = len(ids)
        day['counts']['omitted'] = day['counts']['inventoried'] - len(ids)
        day['source_fingerprint'] = digest([day, 'prompt-analysis'])

    for month in {date[:7] for date in changed}:
        record = snapshot['months'][month]
        days = [day for date, day in sorted(snapshot['days'].items()) if date.startswith(month)]
        analyzed = [day for day in days if day['counts']['analyzed']]
        analyses = [a for day in analyzed for a in analyses_for(day['date'])]
        coverage = record['coverage']
        coverage['analyzed_days'] = len(analyzed)
        coverage['activity_observed_days'] = sum(d['metrics']['activity_status'] == 'actividad_observada' for d in analyzed)
        coverage['sample_coverage'] = len(analyzed) / coverage['selected_days'] if coverage['selected_days'] else None
        old_representatives = set(record['imagenes_visualizador'])
        representatives = []
        for day in analyzed:
            ids = day['imagenes_visualizador']
            representatives.append(next((key for key in ids if key in old_representatives), ids[len(ids)//2]))
        record.update(summary='Síntesis de '+str(len(analyzed))+' días analizados de la muestra. '+narrative(analyses),
                      analyzed_dates=[d['date'] for d in analyzed], imagenes_visualizador=representatives,
                      latest_analyzed_day=analyzed[-1]['date'] if analyzed else None,
                      omitted_photos=sum(d['counts']['omitted'] for d in days),
                      generado_en=max((d['generado_en'] for d in analyzed), default=record['generado_en']),
                      source_fingerprint=digest([d['source_fingerprint'] for d in days]),
                      activities=[{'label': label, 'days': [d['date'] for d in analyzed
                          if any(a['label'] == label for a in d['metrics']['activities'])]}
                          for label in sorted({a['label'] for d in analyzed for a in d['metrics']['activities']})],
                      **monthly_construction(analyzed))

    project = snapshot['project']
    project['days'] = [{'date': date, 'status': day['status'], 'counts': deepcopy(day['counts'])}
                       for date, day in sorted(snapshot['days'].items())]
    for month in project['months']:
        month['source_fingerprint'] = snapshot['months'][month['month']]['source_fingerprint']
    project['latest_analyzed_day'] = max((date for date, day in snapshot['days'].items() if day['counts']['analyzed']), default=None)
    project['status'] = 'ready' if project['latest_analyzed_day'] else 'analysis_pending'
