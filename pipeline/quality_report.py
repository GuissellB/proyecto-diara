"""Un reporte visual legible, generado desde el registro de calidad existente."""
from html import escape
from string import Template
from datetime import datetime, timezone, timedelta
from backend.storage import ROOT, read


def current_examples(snapshot,root):
    """Incluye hasta tres copias verificadas; el reporte se puede abrir sin servidor."""
    import base64
    import hashlib
    gallery=snapshot.get('gallery',{})
    ready=[key for date,ids in sorted(gallery.get('days',{}).items()) for key in ids]
    alerts=[key for key,row in snapshot['images'].items() if row['quality']['status']=='review' and
            row['quality'].get('metrics') and not row.get('duplicate_of') and key in gallery.get('image_ids',snapshot['images'])]
    chosen=list(dict.fromkeys(ready[:1]+ready[-1:]+alerts[:1]))
    if gallery.get('source')=='Drive':
        records={r['imagen_id']:r for r in read(root/'data/manifest.json',{'images':[]})['images']}
        cache=root/'data/cache'
    else:
        from backend.dataset import prepared_paths
        _,local=prepared_paths(root)
        records=read(local/'quality/catalog.json',{}).get('images',{})
        cache=local/'quality/cache'
    cards=[]
    for key in chosen:
        row=snapshot['images'][key]
        derivative=(records.get(key) or {}).get('derivative') or {}
        path=(cache/derivative.get('file','')).resolve()
        if path.parent!=cache.resolve() or not path.is_file():continue
        content=path.read_bytes()
        if hashlib.sha256(content).hexdigest()!=derivative.get('sha256'):continue
        good=key in ready
        title='Lista para mostrar' if good else 'Retenida para revisión'
        stamp=(row.get('reference_datetime') or row.get('reference_date') or 'Fecha pendiente').replace('T',' · ')
        metrics=row['quality']['metrics']
        detail=f'Brillo medio: {metrics["mean_luminance"]:.1f} / 255 · Píxeles casi negros: {100*metrics["fraction_0_to_5"]:.1f}%.'
        cards.append('<article class="example"><span class="tag '+('ok' if good else 'warn')+'">'+title+'</span><h3>'+escape(stamp)+'</h3><img src="data:image/jpeg;base64,'+base64.b64encode(content).decode('ascii')+'" alt="Copia preparada del conjunto actual"><p class="muted">'+escape(row.get('name',key))+'</p><p>'+escape(detail)+'</p></article>')
    return ('<section class="section"><p class="eyebrow">Ejemplos del conjunto actual</p><h2>Copias que produjo esta preparación</h2><p class="muted">Se muestra la primera y la última foto lista disponible, y una alerta que tenga copia legible, si existe. Son ejemplos ilustrativos; las decisiones completas están en el registro.</p><div class="examples">'+''.join(cards)+'</div></section>') if cards else ''


def render(snapshot,root=ROOT):
    gallery=snapshot.get('gallery',{})
    scope_ids=set(gallery.get('image_ids',snapshot['images']))
    images=[row for key,row in snapshot['images'].items() if key in scope_ids]
    counts=gallery.get('counts',{})
    ready={key for ids in gallery.get('days',{}).values() for key in ids}
    cards=''.join('<div class="stat"><strong>'+str(counts.get(key,0))+'</strong><span>'+label+'</span></div>'
                  for key,label in [('received','fotografías registradas'),('ready','listas para mostrar'),
                                    ('review','alertas pendientes de resolver'),('pending','pendientes de preparación o fecha'),
                                    ('rejected','excluidas por revisión'),('duplicates','copias idénticas identificadas')])
    histogram=[]
    for low,high,label in [(0,20,'Menos de 20'),(20,50,'20–49'),(50,100,'50–99'),(100,180,'100–179'),(180,256,'180–255')]:
        count=sum(low<=r.get('quality',{}).get('metrics',{}).get('mean_luminance',-1)<high for r in images)
        width=100*count/max(len(images),1)
        histogram.append('<div class="bar-row"><span>'+label+'</span><div class="track"><i style="width:'+str(width)+'%"></i></div><b>'+str(count)+'</b></div>')
    table=[]
    for row in sorted(images,key=lambda r:(r.get('reference_datetime') or '',r.get('name',''))):
        q=row.get('quality',{})
        m=q.get('metrics',{})
        key=row['imagen_id']
        if row.get('duplicate_of'):
            label,style='Copia idéntica','neutral'
        elif key in ready:
            label,style='Lista','ok'
        elif q.get('status')=='rejected':
            label,style='Excluida por revisión','warn'
        elif 'read_or_decode_error' in q.get('flags',[]):
            label,style=('Archivo vacío (0 bytes) · recuperar' if row.get('source_file',{}).get('size_bytes')==0 else 'Archivo ilegible · recuperar'),'warn'
        elif q.get('status')=='review' and m:
            label,style='Revisar','warn'
        else:
            label,style='Preparación pendiente','neutral'
        def number(name,percent=False):
            value=m.get(name)
            return '—' if value is None else f'{value*(100 if percent else 1):.1f}'+('%' if percent else '')
        table.append('<tr><td>'+escape(row.get('name',key))+'</td><td>'+escape((row.get('reference_datetime') or row.get('reference_date') or 'Sin fecha').replace('T',' '))+'</td>'+
                     '<td>'+number('mean_luminance')+'</td><td>'+number('fraction_0_to_5',True)+'</td><td>'+number('laplacian_variance')+'</td>'+
                     '<td><span class="tag '+style+'">'+label+'</span></td></tr>')
    template=Template((root/'frontend/quality-report.html').read_text(encoding='utf-8'))
    reference=(root/'frontend/quality-reference.html').read_text(encoding='utf-8') if (root/'frontend/quality-reference.html').is_file() else ''
    startup=snapshot.get('startup',{})
    finished=startup.get('finished_at')
    execution=('Última ejecución: '+datetime.fromisoformat(finished).astimezone(timezone(timedelta(hours=-6))).strftime('%d/%m/%Y %H:%M')+' (Costa Rica)'
               if finished else 'Consulta del registro de calidad disponible.')
    stats=startup.get('quality_run',startup)
    if 'processed' in stats:
        execution+=' · '+str(stats['processed'])+' preparadas en esta ejecución · '+str(stats.get('reused',0))+' reutilizadas.'
    if 'downloads' in stats:
        execution+=' · '+str(stats['downloads'])+' descargadas de Drive.'
    months=sorted({(r.get('reference_date') or '')[:7] for r in images if r.get('reference_date')})
    coverage=[]
    for month in months:
        rows=[r for r in images if (r.get('reference_date') or '').startswith(month)]
        coverage.append('<tr><td>'+escape(month)+'</td><td>'+str(len(rows))+'</td><td>'+str(len({r['reference_date'] for r in rows}))+'</td><td>'+str(sum(r['imagen_id'] in ready for r in rows))+'</td><td>'+str(sum(not r.get('duplicate_of') and r['quality']['status']=='review' and (bool(r['quality'].get('metrics')) or 'read_or_decode_error' in r['quality'].get('flags',[])) for r in rows))+'</td></tr>')
    period='Todos los meses disponibles' if not gallery.get('period_months') else ', '.join(gallery['period_months'])
    scope='Período configurado: '+period+'. Inventario total: '+str(gallery.get('inventory_count',len(images)))+' fotografías; '+str(len(images))+' dentro del conjunto de esta preparación.'
    notice=snapshot.get('startup',{}).get('message','Resultados del registro local de calidad.')
    recovery=sum('read_or_decode_error' in r.get('quality',{}).get('flags',[]) for r in images)
    if recovery:
        notice+=' '+str(recovery)+' archivos requieren recuperación o reenvío: no contienen una imagen legible y no tienen vista previa. Consulta las alertas para localizar su carpeta de origen.'
    return template.substitute(project=escape(snapshot['project']['nombre']),source=escape(gallery.get('source','Fuente local')),
                               stats=cards,bars=''.join(histogram),rows=''.join(table),reference=reference,execution=escape(execution),
                               coverage=''.join(coverage),scope=escape(scope),current_examples=current_examples(snapshot,root),
                               notice=escape(notice))
