"""Consulta de intervalos desde un snapshot local; no ejecuta IA ni lee Drive."""
from datetime import date
from pipeline.aggregate import narrative

def range_result(snapshot,start,end):
    try:
        first,last=date.fromisoformat(start),date.fromisoformat(end)
        if first.isoformat()!=start or last.isoformat()!=end or first>last:
            raise ValueError()
    except (TypeError,ValueError):
        raise ValueError('Selecciona ambas fechas; Desde debe ser anterior o igual a Hasta.') from None
    days=sorted((d for key,d in snapshot['days'].items() if start<=key<=end),key=lambda d:d['date'])
    analyzed=[d for d in days if d['counts']['analyzed']>0]
    analyses=[{'imagen_id':image_id,'observations':snapshot['images'][image_id]['observations']}
              for day in analyzed for image_id in day['analysis_ids']
              if snapshot['images'].get(image_id,{}).get('observations')]
    photos=[day['imagenes_visualizador'][len(day['imagenes_visualizador'])//2]
            for day in analyzed if day['imagenes_visualizador']]
    return {'start':start,'end':end,'partial':True,'preview':snapshot.get('preview',False),
            'summary':narrative(analyses) if analyses else 'No hay análisis disponibles para este intervalo. La ausencia de evidencia no demuestra inactividad.',
            'image_ids':photos,'analyzed_dates':[d['date'] for d in analyzed],
            'coverage':{'calendar_days':(last-first).days+1,'inventoried_days':len(days),
                        'selected_days':sum(d['counts']['selected']>0 for d in days),'analyzed_days':len(analyzed),
                        'analyzed_photos':sum(d['counts']['analyzed'] for d in days),
                        'pending_days':sum(d['status'] in ('analysis_pending','quality_review') for d in days),
                        'rejected_days':sum(d['status']=='rejected' for d in days)}}
