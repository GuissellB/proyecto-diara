"""API Gemini. Consentimiento por imagen, sin retries ni fallback de pago."""
import base64
import hashlib
import json
import re
import time
import urllib.request
from datetime import datetime,timezone
from urllib.error import HTTPError
from backend.storage import ROOT,DATA,read,write,envelope,digest

class GeminiError(RuntimeError):
    def __init__(self,status,quota_ids=(),safe_message=''):
        self.status=status
        self.quota_ids=list(quota_ids)
        self.safe_message=safe_message
        super().__init__(f'Gemini detuvo la prueba (HTTP {status}); sin reintento ni cambio de modelo.'+(' '+safe_message if safe_message else ''))

def check_authorization(row,cfg,*,root=None,data=None,project_id='diara-piloto-local'):
    root = ROOT if root is None else root
    data = DATA if data is None else data
    model=cfg['model']
    if model.get('name') not in ('gemini-2.5-flash-lite','gemini-3.5-flash-lite') or not model.get('external_send_authorized') or not model.get('free_only'):
        raise RuntimeError('Gemini requiere modelo acordado, autorización externa y política free_only.')
    auth=read(data/'gemini-authorization.json',{})
    if auth.get('prompt_version','visual-v1')!=cfg['prompt_version']:
        raise RuntimeError('Las instrucciones cambiaron. Autoriza la nueva prueba antes de volver a enviar esta foto.')
    if row['imagen_id'] not in auth.get('allowed_image_ids',[]) or auth.get('model')!=model['name']:
        raise RuntimeError('Esta imagen no está autorizada para el piloto de Gemini.')
    if not project_id or auth.get('billing_tier_confirmed')!='free' or auth.get('project_id')!=project_id:
        raise RuntimeError('Falta confirmación de proyecto gratuito.')
    # Evidence is the user's AI Studio screen, not an API billing lookup.
    # Gemini has no per-request free-only switch; never claim this is live billing enforcement.
    stamp=datetime.fromisoformat(auth['confirmed_at'])
    if (datetime.now(timezone.utc)-stamp).total_seconds()>24*3600:
        raise RuntimeError('Reconfirma en AI Studio el nivel gratuito antes de continuar: verificación anterior expirada.')
    key=(root/'.secrets/gemini_api_key.txt').read_text(encoding='utf-8-sig').strip()
    if not key or any(c.isspace() for c in key):
        raise RuntimeError('Clave privada inválida; contenido no mostrado.')
    if hashlib.sha256(key.encode()).hexdigest()!=auth.get('key_fingerprint'):
        raise RuntimeError('La clave cambió; vuelve a verificar su proyecto y nivel de facturación.')
    return key

def infer(row,cfg,image,prompt,schema,transport=None,*,root=None,data=None,project_id='diara-piloto-local'):
    data = DATA if data is None else data
    key=check_authorization(row,cfg,root=root,data=data,project_id=project_id)
    # Response cache preserves a completed inference even if local schema validation failed.
    raw_path=data/'analysis/responses'/f"{row['imagen_id']}.json"
    input_key=digest([row['source_version'],row['sha256'],row['derivative'],cfg['model']['name'],cfg['prompt_version'],prompt,schema])
    if transport is not None:
        input_key=digest([input_key,transport])
    previous=read(raw_path)
    if previous and previous.get('input_key')==input_key:
        result=previous['response'];elapsed=previous['elapsed_seconds']
    else:
        attempt_path=data/'analysis/attempts'/f"{row['imagen_id']}.json"
        attempt=read(attempt_path)
        if attempt and attempt.get('input_key')==input_key:
            raise RuntimeError('Esta foto ya tuvo un intento. Revisa el error antes de autorizar un reintento explícito.')
        payload={'contents':[{'role':'user','parts':[{'text':prompt},{'inlineData':{'mimeType':'image/jpeg','data':base64.b64encode(image.read_bytes()).decode()}}]}],
                 'generationConfig':{'temperature':0,'maxOutputTokens':4096,'responseMimeType':'application/json',
                                     'responseJsonSchema':{k:v for k,v in schema.items() if k!='$schema'},'thinkingConfig':{'thinkingBudget':0}}}
        if transport is not None:
            payload['generationConfig'].pop('responseJsonSchema')
            payload['generationConfig']['responseSchema']=transport
        if cfg['model']['name']=='gemini-3.5-flash-lite':
            payload['generationConfig'].pop('thinkingConfig')
            payload['generationConfig']['thinkingConfig']={'thinkingLevel':'minimal'}
        url='https://generativelanguage.googleapis.com/v1beta/models/'+cfg['model']['name']+':generateContent'
        request=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','x-goog-api-key':key})
        write(attempt_path,envelope(imagen_id=row['imagen_id'],input_key=input_key,status='started',model=cfg['model']['name']))
        started=time.monotonic()
        try:
            with urllib.request.urlopen(request,timeout=90) as response:
                result=json.load(response)
        except HTTPError as exc:
            quota_ids=[]
            safe_message=''
            try:
                body=json.loads(exc.read())
                safe_message=str(body.get('error',{}).get('message','')).replace(key,'[CLAVE OMITIDA]')[:500]
                safe_message=re.sub(r'AIza[0-9A-Za-z_-]{30,}','[CLAVE OMITIDA]',safe_message)
                for detail in body.get('error',{}).get('details',[]):
                    for violation in detail.get('violations',[]):
                        identifier=violation.get('quotaId','')
                        if re.fullmatch(r'[A-Za-z0-9_-]{1,200}',identifier):quota_ids.append(identifier)
            except Exception:pass
            write(attempt_path,envelope(imagen_id=row['imagen_id'],input_key=input_key,status='failed',http_status=exc.code,quota_ids=quota_ids,error_message=safe_message))
            raise GeminiError(exc.code,quota_ids,safe_message) from None
        elapsed=round(time.monotonic()-started,3)
        write(raw_path,envelope(imagen_id=row['imagen_id'],input_key=input_key,elapsed_seconds=elapsed,response=result))
        write(attempt_path,envelope(imagen_id=row['imagen_id'],input_key=input_key,status='response_saved'))
    candidates=result.get('candidates',[])
    if not candidates or candidates[0].get('finishReason')!='STOP':
        raise RuntimeError('Gemini no devolvió una respuesta completa; conservar respuesta y revisar, sin inventar resultados.')
    text=''.join(part.get('text','') for part in candidates[0].get('content',{}).get('parts',[]) if not part.get('thought'))
    value=json.loads(text)
    write(data/'analysis/usage'/f"{row['imagen_id']}.json",envelope(imagen_id=row['imagen_id'],
        model_requested=cfg['model']['name'],model_returned=result.get('modelVersion'),usage=result.get('usageMetadata',{}),
        elapsed_seconds=elapsed,derivative_bytes=image.stat().st_size,observation_json_bytes=len(json.dumps(value,ensure_ascii=False).encode()),
        billing_confirmation_source='user_ai_studio_screen_free_tier',billing_receipt_available=False))
    return value,result.get('modelVersion') or cfg['model']['version']
