"""Adaptador local opcional. Deshabilitado hasta acordar modelo."""
from backend.storage import DATA, ROOT, digest, envelope, read, write, save_valid


PROMPT = (ROOT / 'prompts/actual.txt').read_text(encoding='utf-8-sig').strip()

def analysis_key(row, cfg):
    return digest([row['source_version'],row['sha256'],row['quality'],row.get('review'),
                   row.get('privacy_status'),row.get('derivative'),cfg['model'],cfg['prompt_version'],PROMPT,
                   read(ROOT/'schemas/observations.json')])

def current_analysis(row, cfg):
    value = read(DATA / 'analysis/images' / (row['imagen_id'] + '.json'))
    if value and value['cache_key'] == analysis_key(row,cfg) and value['source_version'] == row['source_version']:
        return value
    return None

def analyze(manifest, cfg, limit=1):
    model = cfg['model']
    if not model.get('agreed') or model['adapter'] == 'disabled':
        raise RuntimeError('Modelo no acordado. No se ha enviado ninguna foto. Consulta docs/operacion/MANUAL.md, sección Operación.')
    if model['adapter'] != 'gemini_api':
        raise RuntimeError('El adaptador activo es Gemini; configura model.adapter=gemini_api.')
    return analyze_gemini(manifest, cfg, limit)

def analyze_gemini(manifest,cfg,limit):
    if limit!=1:
        raise RuntimeError('La prueba de Gemini se limita a una foto. No ejecutar lote sin ampliar el acuerdo.')
    from pipeline.gemini import infer,GeminiError
    from backend.storage import validate
    from pipeline.quality import quality_key
    authorization=read(DATA/'gemini-authorization.json',{})
    eligible=[r for r in manifest['images'] if r['imagen_id'] in authorization.get('allowed_image_ids',[]) and r['selected'] and r['quality']['status']=='approved' and not r.get('duplicate_of') and r['privacy_status']=='local_reviewed'
              and r.get('quality_version') == quality_key(r,cfg)
              and r.get('source_status','present')=='present' and r.get('processing',{}).get('status','prepared')=='prepared'
              and r.get('derivative') and (DATA/'cache'/r['derivative']['file']).is_file()]
    if not eligible:
        raise RuntimeError('No hay foto autorizada con revisión de calidad y privacidad.')
    row=eligible[0]
    if current_analysis(row,cfg):
        print('Análisis vigente reutilizado; no se envió otra vez la foto.')
        return 0
    try:
        image=DATA/'cache'/row['derivative']['file']
        from pipeline.gemini_schema import transport_schema
        schema=read(ROOT/'schemas/observations.json')
        observations,version=infer(row,cfg,image,PROMPT,schema,transport=transport_schema(schema))
        validate('observations',observations)
        value=envelope(schema_version=observations.get('observations_schema_version','1.0'),imagen_id=row['imagen_id'],source_version=row['source_version'],sha256=row['sha256'],cache_key=analysis_key(row,cfg),
            model={'name':cfg['model']['name'],'version':version,'adapter':'gemini_api'},prompt_version=cfg['prompt_version'],
            input_transform=row['derivative'],human_review={'status':'pending','reason':None},observations=observations)
        save_valid('image_analysis',DATA/'analysis/images'/f"{row['imagen_id']}.json",value)
        return 1
    except Exception as exc:
        write(DATA/'analysis/errors'/f"{row['imagen_id']}.json",envelope(imagen_id=row['imagen_id'],status='pending',error_type=type(exc).__name__,
            http_status=exc.status if isinstance(exc,GeminiError) else None,quota_ids=exc.quota_ids if isinstance(exc,GeminiError) else []))
        raise RuntimeError(str(exc) if isinstance(exc,RuntimeError) else 'Resultado inválido o fallo de conexión. Revisa el registro local; no se reintentó ni se inventaron observaciones.') from None

def review_analysis(image_id, status, reason):
    path = DATA / 'analysis/images' / (image_id+'.json')
    value = read(path)
    if not value or not reason.strip():
        raise ValueError('Análisis inexistente o motivo vacío')
    value['human_review'] = {'status':status,'reason':reason}
    save_valid('image_analysis',path,value)
