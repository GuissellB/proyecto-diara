"""Consulta de comparaciones guardadas para dos fotos exactas. Nunca ejecuta IA."""
import re
from copy import deepcopy
from datetime import datetime
from backend.storage import DATA, read


# Solo se informa lo que la comparación guardada atribuye al encuadre.
# Una diferencia de iluminación u oclusión no implica que se moviera la cámara.
_FRAME_CHANGE = re.compile(
    r'\b(?:cambi\w*|difer\w*|variaci\w*|desplaz\w*|distint\w*|desaline\w*)\b'
    r'(?:\W+\w+){0,5}\W+(?:encuadre|ángulo de (?:toma|visión)|punto de vista|posición de la cámara)'
    r'|\b(?:encuadre|ángulo de (?:toma|visión)|punto de vista|posición de la cámara)'
    r'(?:\W+\w+){0,3}\W+(?:distint\w*|diferente\w*|cambi\w*|varía\w*)\b', re.I)
_FRAME_STABLE = re.compile(r'\b(?:sin|no|ningún)\b(?:\W+\w+){0,4}\W+(?:cambi|difer|vari|desplaz)', re.I)


def framing_notice(comparison):
    for reason in comparison.get('limitations') or []:
        if not isinstance(reason,str) or _FRAME_STABLE.search(reason) or not _FRAME_CHANGE.search(reason):
            continue
        insufficient=comparison.get('comparison_status')=='insufficient_comparison'
        return {
            'level':'insufficient' if insufficient else 'partial',
            'title':'Encuadre distinto · Comparación insuficiente' if insufficient else 'Encuadre distinto · Comparación parcial',
            'guidance':('Elegí otra toma donde se vea el mismo sector de la obra.' if insufficient
                        else 'Compará solo los elementos visibles en ambas fotos.'),
            'reason':reason,
        }
    return None


def framing_alerts(snapshot, data_dir=DATA):
    alerts=[]
    seen=set()
    for saved in _current_records(snapshot,data_dir):
        a,b=saved['before'],saved['after']
        pair=(a['imagen_id'],b['imagen_id'])
        if pair in seen:continue
        seen.add(pair)
        notice=framing_notice(saved['comparison'])
        if notice:
            alerts.append(dict(notice, before=a['date'], after=b['date']))
    return alerts


def comparison_result(snapshot, before_id, after_id, data_dir=DATA):
    images=snapshot['images']
    if not before_id or not after_id or before_id==after_id:
        raise ValueError('Selecciona dos fotografías distintas.')
    if before_id not in images or after_id not in images:
        raise ValueError('Las fotografías no pertenecen al proyecto seleccionado.')
    ready={key for ids in snapshot.get('gallery',{}).get('days',{}).values() for key in ids}
    if before_id not in ready or after_id not in ready:
        raise ValueError('Solo pueden compararse fotos listas después de la limpieza.')
    before,after=images[before_id],images[after_id]
    try:
        if datetime.fromisoformat(before['reference_datetime'])>=datetime.fromisoformat(after['reference_datetime']):
            raise ValueError()
    except (KeyError,TypeError,ValueError):
        raise ValueError('La fotografía inicial debe ser anterior a la posterior.') from None
    for saved in _current_records(snapshot, data_dir):
        if saved['before']['imagen_id'] != before_id or saved['after']['imagen_id'] != after_id:
            continue
        project = snapshot['project']['proyecto_id']
        return {'status':'available','project_id':project,'before_id':before_id,'after_id':after_id,
                'summary':saved['comparison']['summary'],
                'framing_notice':framing_notice(saved['comparison']),
                'comparison':deepcopy(saved['comparison']),
                'provenance':{'model':saved['model'],'prompt_version':saved['prompt_version'],
                    'response_origin':'Respuesta original de Gemini guardada, sin edición.',
                    'review_status':saved.get('review_status','pending'),'usage_metadata':deepcopy(saved.get('usage_metadata',{})),
                    'request_count':saved.get('request_count'),'elapsed_seconds':saved.get('elapsed_seconds'),
                    'new_requests':0}}
    return {'status':'pending','project_id':snapshot['project']['proyecto_id'],'before_id':before_id,'after_id':after_id,
            'summary':'No hay una comparación guardada para estas dos fotografías. No se ha consultado a la IA.',
            'provenance':{'new_requests':0}}

def _current_records(snapshot, data_dir):
    """La lista y la consulta exacta comparten las reglas de vigencia."""
    images = snapshot['images']
    ready = {key for ids in snapshot.get('gallery', {}).get('days', {}).values() for key in ids}
    records = list(snapshot.get('comparisons', [])) + read(
        data_dir / 'comparisons.json', {'comparisons': []}
    ).get('comparisons', [])
    # Un análisis actualizado puede reemplazar un par incluido en la muestra original.
    # La validación posterior permite volver al anterior si la actualización no es válida.
    records.sort(key=lambda item: not item.get('refresh'))
    for saved in records:
        if saved.get('project_id') != snapshot['project']['proyecto_id'] or saved.get('review_status') == 'rejected':
            continue
        for role in ('before', 'after'):
            stamp = saved.get(role, {})
            key = stamp.get('imagen_id')
            row = images.get(key)
            if key not in ready or not row or not row.get('prepared_sha256'):
                break
            if (stamp.get('prepared_sha256') != row['prepared_sha256']
                    or stamp.get('source_version') != row.get('source_version')
                    or stamp.get('date') != row.get('reference_datetime')):
                break
        else:
            try:
                if datetime.fromisoformat(saved['before']['date']) < datetime.fromisoformat(saved['after']['date']):
                    yield saved
            except (KeyError, TypeError, ValueError):
                continue


def saved_pairs(snapshot, data_dir=DATA):
    """Solo identificadores de pares disponibles. El contenido se consulta al elegirlos."""
    pairs = dict.fromkeys(
        (saved['before']['imagen_id'], saved['after']['imagen_id'])
        for saved in _current_records(snapshot, data_dir)
    )
    return [{'before': before, 'after': after} for before, after in pairs]
