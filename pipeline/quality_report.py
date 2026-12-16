"""Un reporte visual legible, generado desde el registro de calidad existente."""
from collections import Counter, defaultdict
from urllib.parse import urlencode
from backend.frame_review import review_data
from html import escape
from string import Template
from datetime import datetime, timezone, timedelta
from backend.storage import ROOT, read


def current_examples(snapshot,root, flagged):
    """Incluye hasta tres copias verificadas; el reporte se puede abrir sin servidor."""
    import base64
    import hashlib
    gallery=snapshot.get('gallery',{})
    ready=[key for date,ids in sorted(gallery.get('days',{}).items()) for key in ids]
    alerts=[key for key,row in snapshot['images'].items() if row['quality']['status']=='review' and
            row['quality'].get('metrics') and not row.get('duplicate_of') and key in gallery.get('image_ids',snapshot['images'])]
    chosen=list(dict.fromkeys(ready[:1]+ready[-1:]+(list(flagged) or alerts)[:1]))
    if gallery.get('project_input'):
        from backend.dataset import project_input
        cache=project_input(gallery['project_input'],root)/'media'
        records={key:{'derivative':{'file':key+'.jpg','sha256':row.get('prepared_sha256')}} for key,row in snapshot['images'].items()}
    elif gallery.get('source')=='Drive':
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
        title='En galería' if good else 'Fuera de galería'
        if key in flagged: title+=' · '+flagged[key]
        stamp=(row.get('reference_datetime') or row.get('reference_date') or 'Fecha pendiente').replace('T',' · ')
        metrics=row['quality'].get('metrics') or {}
        if 'mean_luminance' not in metrics or 'fraction_0_to_5' not in metrics:continue
        detail=f'Brillo medio: {metrics["mean_luminance"]:.1f} / 255 · Píxeles casi negros: {100*metrics["fraction_0_to_5"]:.1f}%.'
        cards.append('<article class="example"><span class="tag '+('ok' if good else 'warn')+'">'+title+'</span><h3>'+escape(stamp)+'</h3><img src="data:image/jpeg;base64,'+base64.b64encode(content).decode('ascii')+'" alt="Copia preparada del conjunto actual"><p class="muted">'+escape(row.get('name',key))+'</p><p>'+escape(detail)+'</p></article>')
    return ('<section class="section"><p class="eyebrow">Ejemplos del conjunto actual</p><h2>Muestra fotográfica</h2><p class="muted">Primera y última toma de la galería y, si hay una copia verificable, una foto con alerta.</p><div class="examples">'+''.join(cards)+'</div></section>') if cards else ''


def framing_section(snapshot,root,photos=()):
    from backend.comparisons import framing_alerts
    alerts=framing_alerts(snapshot,root/'data')
    changes = Counter((r['date'] or '')[:10] for r in photos if r['category'] == 'change')
    if not alerts and not changes:
        return ''
    heading = '<section class="section" id="encuadre"><h2>Cambios de encuadre</h2>'
    if changes:
        days = [escape('/'.join(day.split('-')[::-1]) or 'Sin fecha') + f' ({count})'
                for day, count in sorted(changes.items())]
        heading += ('<h3>Revisión de la secuencia · Prueba con OpenCV</h3>'
                    '<p>Fotos marcadas por cambio de vista, incluidas las ya revisadas: ' +
                    ' · '.join(days) + '.</p>')
    if not alerts:
        return heading + '</section>'
    rows=[]
    for item in alerts:
        dates=[datetime.fromisoformat(item[k]).strftime('%d/%m/%Y · %H:%M') for k in ('before','after')]
        rows.append('<tr><td>'+dates[0]+' → '+dates[1]+'</td><td><strong>'+escape(item['title'])+
                    '</strong><br>'+escape(item['guidance'])+'</td><td>'+escape(item['reason'])+'</td></tr>')
    return (heading + '<h3>Comparaciones guardadas · IA</h3>'
            '<p>El comparador indica qué partes de la obra se pueden contrastar entre dos fotos. '
            'Estos avisos corresponden al par y no excluyen fotos de la galería.</p>'
            '<div style="overflow-x:auto"><table><thead><tr><th>Fotos comparadas</th><th>Alcance</th>'
            '<th>Observación de la IA</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div></section>')


ALERTS = {
    'empty': ('Archivo vacío', 'El archivo tiene 0 bytes. Recuperar otra copia.'),
    'missing': ('Sin vista previa', 'Falta una copia legible. Verificar la fuente y la preparación.'),
    'jpeg': ('JPEG incompleto', 'Se detectó un segmento incompleto. Comprobar si falta parte de la escena.'),
    'light': ('Poca luz', 'Comprobar si se distingue el frente de trabajo en la zona oscura.'),
    'detail': ('Poco detalle', 'Contraste o bordes escasos. Verificar que se reconozca la obra.'),
    'change': ('Cambio de encuadre', 'La cámara cambió de posición. Verificar qué sector sigue visible.'),
    'odd': ('Vista sin reconocer', 'La vista difiere de las referencias conocidas de la cámara.'),
    'ceiling': ('Cielo raso', 'La revisión de escena señaló un techo interior ajeno a la obra.'),
    'outside': ('Fuera de obra', 'La revisión de escena no identificó un frente de obra visible.'),
    'other': ('Otras alertas', 'Consultar las señales de la foto en el registro técnico.'),
}


def fmt(n):
    return format(n, ',').replace(',', ' ')


def record(r):
    q = r['quality']
    m = q.get('metrics') or {}
    def metric(key, percent=False):
        v = m.get(key)
        if v is None:
            return '—'
        return (f'{v*100:.1f} %' if percent else f'{v:.1f}').replace('.', ',')
    resolution = f"{m['width']} × {m['height']}" if m.get('width') and m.get('height') else '—'
    status = ('Duplicada' if r['duplicate'] else 'En galería' if r['ready'] else
              'Excluida' if q.get('status') == 'rejected' else 'Fuera de galería')
    decision = {'valid':'Válida', 'invalid':'No válida'}.get(r['decision'].get('action'), '—')
    flags = list(dict.fromkeys(q.get('flags', []) + q.get('informational_flags', [])))
    orientation = q.get('orientation') or {}
    mode = orientation.get('mode', '—')
    if mode == 'fixed':
        mode = str(orientation.get('degrees', 0)) + '°'
    cells = [r['name'], (r['date'] or '—').replace('T',' '), status, ALERTS.get(r['category'], ('—',))[0],
             decision, r['camera'] or '—', resolution, metric('mean_luminance'), metric('fraction_0_to_5', True),
             metric('fraction_250_to_255', True), metric('luminance_std'), metric('laplacian_variance'),
             mode, ', '.join(flags) or '—']
    return '<tr>' + ''.join('<td>'+escape(str(v))+'</td>' for v in cells) + '</tr>'


def render(snapshot, root=ROOT):
    data = review_data(snapshot, root)
    gallery = snapshot['gallery']
    rows = sorted(data['rows'], key=lambda r:r['date'] or '')
    cfg = read(root/'config.json', {})
    quality = cfg.get('quality', {})
    profile = cfg.get('scene_quality', {}).get(data['project'])
    query = {'project':data['project']}
    if gallery.get('source') == 'Drive':
        query['source'] = 'drive'
    review = '/review?' + escape(urlencode(query))
    done = Counter(r['decision'].get('action') for r in rows)
    pending = [r for r in rows if r['category'] and r['decision'].get('action') not in ('valid','invalid')]
    categories = Counter(r['category'] for r in pending)
    in_gallery = sum(r['ready'] for r in pending)
    alerts = []
    for key, n in categories.most_common():
        label, note = ALERTS.get(key, ALERTS['other'])
        alerts.append(f'<tr><td><a href="{review}&amp;filter={escape(key)}">{label} ↗</a></td>'
                      f'<td><b>{fmt(n)}</b></td><td>{note}</td></tr>')
    counts = data['counts']
    stats = [(len(rows),'Inventario'), (counts['ready'],'En galería'), (len(pending),'Alertas abiertas'),
             (done['valid']+done['invalid'],'Revisadas')]
    cards = ''.join(f'<div><strong>{fmt(n)}</strong>{label}</div>' for n,label in stats)
    states = [('review','En revisión técnica'),('rejected','Excluidas'),('duplicates','Duplicadas'),('pending','Preparación pendiente')]
    states_html = ''.join(f'<div><span>{label}</span><b>{fmt(counts.get(key,0))}</b></div>' for key,label in states)
    measured = [r['quality']['metrics'] for r in rows if r['quality'].get('metrics')]
    flags = Counter(f for r in rows for f in set(r['quality'].get('flags', [])+r['quality'].get('informational_flags', [])))
    bars = []
    for low, high in [(0,20),(20,50),(50,100),(100,180),(180,256)]:
        n = sum(low <= m.get('mean_luminance',-1) < high for m in measured)
        bars.append(f'<div class="bar"><span>{low}–{high-1}</span><i><em style="width:{100*n/max(1,len(measured)):.2f}%"></em></i><b>{fmt(n)}</b></div>')
    months = defaultdict(list)
    for r in rows:
        months[(r['date'] or '')[:7]].append(r)
    opened = {r['id'] for r in pending}
    coverage = []
    for month, items in months.items():
        days = len({r['date'][:10] for r in items if r['date']})
        values = [month or 'Sin fecha', days, len(items), sum(r['ready'] for r in items),
                  sum(r['id'] in opened for r in items), sum(r['decision'].get('action') in ('valid','invalid') for r in items)]
        coverage.append('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in values)+'</tr>')
    dates = [r['date'][:10] for r in rows if r['date']]
    period = ' – '.join('/'.join(d.split('-')[::-1]) for d in (dates[0],dates[-1])) if dates else 'Sin fechas'
    startup = snapshot.get('startup', {})
    run = startup.get('quality_run', startup)
    local = timezone(timedelta(hours=-6))
    stamp = datetime.now(local).strftime('%d/%m/%Y · %H:%M')
    execution = []
    if startup.get('finished_at'):
        execution.append('Última ejecución '+datetime.fromisoformat(startup['finished_at']).astimezone(local).strftime('%d/%m/%Y %H:%M'))
    for key,label in [('processed','preparadas'),('reused','reutilizadas'),('downloads','descargadas')]:
        if key in run:
            execution.append(f'{run[key]} {label}')
    if startup.get('message'):
        execution.append(startup['message'])
    detail = 'Contraste igual a cero.'
    if profile:
        detail += f" También se activa con contraste inferior a {profile['contrast']} y la varianza del Laplaciano es inferior a {profile['edges']}."
    flagged = {r['id']: ALERTS.get(r['category'], ALERTS['other'])[0] for r in pending if r['url'] and r['quality'].get('metrics')}
    reference = root/'frontend/quality-reference.html'
    historic = ('<details><summary>Referencia histórica · Prueba de oscuridad del puente</summary>'+
                reference.read_text(encoding='utf-8')+'</details>') if data['project'] == 'puente-maria-aguilar' and reference.is_file() else ''
    examples = current_examples(snapshot,root,flagged)
    return Template((root/'frontend/quality-report.html').read_text(encoding='utf-8')).substitute(
        project=escape(data['name']), review=review, source=escape(gallery.get('source','Local')),
        period=escape(period), stamp=stamp, execution=escape(' · '.join(execution)), stats=cards,
        states=states_html, valid=done['valid'], invalid=done['invalid'], total=fmt(len(rows)),
        inventory=fmt(gallery.get('inventory_count',len(rows))), measured=fmt(len(measured)),
        alerts=''.join(alerts) or '<tr><td colspan="3">Sin alertas abiertas.</td></tr>',
        overlap=in_gallery, outside=len(pending)-in_gallery, coverage=''.join(coverage), bars=''.join(bars),
        blur=flags['probable_blur'], low=flags['low_resolution'], dark=flags['probable_severe_darkness'],
        threshold=escape(str(quality.get('blur_variance',60))), width=escape(str(quality.get('min_width',640))),
        detail=escape(detail), roi=sum(bool(r['quality'].get('roi_metrics')) for r in rows),
        versions=escape(', '.join(sorted({r['quality']['version'] for r in rows if r['quality'].get('version')})) or 'Sin versión registrada'),
        rows=''.join(record(r) for r in rows), framing=framing_section(snapshot,root,rows),
        examples='<details><summary>Ejemplos del proyecto</summary>'+examples+'</details>' if examples else '',
        reference=historic)
