"""Adaptador local opcional. Deshabilitado hasta acordar modelo."""
import base64
import json
import urllib.request
from backend.storage import DATA, ROOT, digest, envelope, read, write, save_valid

LEGACY_PROMPT = '''Analiza una sola fotografía de una obra. Devuelve exclusivamente JSON según el esquema adjunto, observations_schema_version=1.1, en español sencillo.
Respuesta compacta: description máximo 450 caracteres, label 90, evidence 180 y visible_location 80. Cada evidencia debe ser una sola frase concreta; no incluyas razonamientos, autocorrecciones ni instrucciones en los valores. Máximo 4 máquinas, 4 actividades, 6 elementos constructivos, 4 materiales y 3 procesos; selecciona los más relevantes sin duplicados. Máximo 3 limitaciones y 3 observaciones inciertas, cada una de 160 caracteres. Coloca limitaciones comunes una sola vez en limitations general; usa limitations por elemento solo para dudas específicas y listas vacías cuando corresponda. No repitas el inventario en description: resume el encuadre y etapa con su incertidumbre. Si falta espacio, omite observaciones secundarias, conserva todos los campos obligatorios y cierra el JSON. No afirmes operación en description si operating es not_determinable; todos los campos deben ser coherentes.
Separa elementos constructivos visibles, materiales visibles y procesos aparentes. Usa category del vocabulario controlado y label en español. En cada observación describe la evidencia concreta y dónde se ve; declara limitaciones. No identifiques un material o equipo más específicamente de lo que permite la foto. Si el tipo de máquina no es distinguible, usa una categoría general en type y explica la incertidumbre.
Procesos aparentes son interpretaciones: certainty solo possible o not_determinable; no prueban ejecución. Varillas y encofrado pueden ser compatibles con preparación, pero no confirman colocación de acero ni vaciado. Un camión mezclador no prueba vaciado ni volumen. No inventes observaciones para llenar listas; usa listas vacías si no hay evidencia y explica en limitations si no fue determinable.
activities debe separar activity_type=presence_only, visible_action o unconfirmed_indication. Ver personas o maquinaria es presence_only, aunque su presencia sea observed. activity_status=actividad_observada requiere una acción concreta directamente visible y descrita con certainty=observed; si solo hay presencia o indicios usa indeterminada. Una pose estática ambigua no prueba trabajo continuo. operating=not_determinable salvo evidencia visual directa de operación, nunca possible solo por presencia.
apparent_stage es orientativa y limitada al encuadre, null si no es determinable. No inferir porcentajes de avance físico, productividad, cumplimiento, culpabilidad ni actividad durante todo el día. Desconocido=null; cero observado=0. Conteos por captura, no personas únicas. No inventes scores. Equipo de protección y clima: no determinables cuando resolución/encuadre no permitan identificarlo. La ausencia de elementos en la foto no prueba ausencia en la obra. La descripción debe mantener las mismas incertidumbres que los campos estructurados. Incluye limitaciones y observaciones inciertas.'''

PROMPT = '''Analiza esta fotografía de construcción y devuelve solo JSON según el esquema, observations_schema_version=1.2, en español sencillo.
Description: un párrafo concreto de hasta 650 caracteres con estructura, elementos constructivos, materiales, personas y tipo probable de maquinaria cuando sean visibles. Conserva detalle útil sin inventar precisión. Toda identificación possible debe seguir siendo posible en el resumen; no presentes andamios u otros elementos dudosos como seguros. No uses estacionada, operando o en movimiento sin evidencia directa. Desconocido=null.
Evidence: de 1 a 5 frases distintas de máximo 100 caracteres por elemento; no rellenes ni repitas. Describe detalles visibles concretos y ubicación útil. Limitaciones comunes una sola vez; específicas solo donde hagan falta. Respeta límites de cantidad y extensión.
Actividades: presencia de personal o maquinaria es presence_only; no demuestra ejecución. actividad_observada exige visible_action y certeza observed con acción directamente visible. Si solo hay presencia, activity_status=indeterminada y operating=not_determinable. Equipo de protección no determinable si no se distingue. Procesos aparentes solo tareas específicas con indicios, certainty possible o not_determinable; acopio o presencia no justifican trabajos generales de construcción: usa lista vacía si no identificas tarea. No inferir porcentajes, productividad, cumplimiento, culpabilidad, duración ni fase avanzada. Etapa aparente orientativa limitada al encuadre, null si indeterminable. Conteos por captura, no personas únicas. No inventes scores. Conserva las mismas dudas en todos los campos. JSON completo, sin explicaciones externas.'''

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
        raise RuntimeError('Modelo no acordado. No se ha enviado ninguna foto. Consulta docs/MODEL.md')
    if model['adapter']=='gemini_api':
        return analyze_gemini(manifest,cfg,limit)
    if model['adapter'] != 'ollama_local':
        raise RuntimeError('Solo está habilitado el adaptador local. API externa requiere acuerdo e implementación específica.')
    if not model.get('name') or not model.get('version'):
        raise RuntimeError('Configura nombre y versión/digest real del modelo local')
    if 'cloud' in model['name'].casefold():
        raise RuntimeError('No utilizar modelos cloud mediante el adaptador local')
    with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=15) as response:
        installed = json.load(response).get('models', [])
    local = next((m for m in installed if m.get('name') == model['name']), None)
    if not local or local.get('digest') != model['version']:
        raise RuntimeError('El nombre/digest no coincide con un modelo instalado. Verifica /api/tags antes de inferir.')
    completed = 0
    for row in manifest['images']:
        if completed >= limit:
            break
        if not row['selected'] or row['quality']['status'] != 'approved' or row.get('duplicate_of'):
            continue
        if row.get('privacy_status') != 'local_reviewed':
            continue
        if current_analysis(row,cfg):
            continue
        image = DATA / 'cache' / row['derivative']['file']
        if not image.exists():
            write(DATA / 'analysis/errors' / (row['imagen_id']+'.json'), envelope(imagen_id=row['imagen_id'],status='pending',error_type='DerivativeMissing'))
            continue
        try:
            schema = read(ROOT / 'schemas/observations.json')
            payload = {'model':model['name'],'stream':False,'format':schema,'prompt':PROMPT,
                       'images':[base64.b64encode(image.read_bytes()).decode()], 'options':{'temperature':0}}
            request = urllib.request.Request('http://127.0.0.1:11434/api/generate', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(request, timeout=180) as response:
                result = json.load(response)
            observations = json.loads(result['response'])
            from backend.storage import validate
            validate('observations', observations)
            output = envelope(schema_version=observations.get('observations_schema_version','1.0'),imagen_id=row['imagen_id'],source_version=row['source_version'],sha256=row['sha256'],
                cache_key=analysis_key(row,cfg),model={'name':model['name'],'version':model['version'],'adapter':model['adapter']},
                prompt_version=cfg['prompt_version'],input_transform=row['derivative'],human_review={'status':'pending','reason':None}, observations=observations)
            save_valid('image_analysis', DATA / 'analysis/images' / (row['imagen_id']+'.json'), output)
            completed += 1
        except Exception as exc:
            write(DATA / 'analysis/errors' / (row['imagen_id']+'.json'), envelope(imagen_id=row['imagen_id'],status='pending',error_type=type(exc).__name__))
    return completed

def analyze_gemini(manifest,cfg,limit):
    if limit!=1:
        raise RuntimeError('La prueba de Gemini se limita a una foto. No ejecutar lote sin ampliar el acuerdo.')
    from pipeline.gemini import infer,GeminiError
    from backend.storage import validate
    authorization=read(DATA/'gemini-authorization.json',{})
    eligible=[r for r in manifest['images'] if r['imagen_id'] in authorization.get('allowed_image_ids',[]) and r['selected'] and r['quality']['status']=='approved' and not r.get('duplicate_of') and r['privacy_status']=='local_reviewed']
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
