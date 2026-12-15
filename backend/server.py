import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import RLock
from urllib.parse import urlparse,parse_qs,quote
from backend.storage import DATA, ROOT, config, read
from pipeline.aggregate import build
from pipeline.analysis import current_analysis
from backend.dataset import source, load_prepared, prepared_media, add_gallery, prepare_on_open, quality_snapshot

SNAPSHOT_LOCK=RLock()
STARTUP={}

def snapshot(preview=False,drive=False):
    with SNAPSHOT_LOCK:
        return _snapshot(preview,drive)

def _snapshot(preview=False,drive=False):
    if not drive and source(ROOT)['type'] == 'prepared':
        value=add_gallery(load_prepared(ROOT),ROOT)
        value['startup']=STARTUP
        return value
    cfg=config()
    manifest=read(DATA/'manifest.json', {'images':[], 'inventory_complete':False})
    images={}
    for row in manifest['images']:
        analysis=current_analysis(row,cfg)
        images[row['imagen_id']]={k:row.get(k) for k in ('imagen_id','name','reference_datetime','reference_date','reference_source','camera_id','source_status','processing','quality','selected','selection_reason','duplicate_of','privacy_status','source_uri','source_version')}
        source_size=str(row.get('source_metadata',{}).get('size',''))
        parent=row.get('drive_parent_id')
        images[row['imagen_id']]['source_file']={
            'size_bytes':int(source_size) if source_size.isdigit() else None,
            'folder_url':'https://drive.google.com/drive/folders/'+quote(parent,safe='') if isinstance(parent,str) and parent else None}
        images[row['imagen_id']]['media_url']=('/media/drive/' if drive else '/media/')+row['imagen_id'] if row.get('derivative') else None
        images[row['imagen_id']]['observations']=analysis['observations'] if analysis and (analysis['human_review']['status']=='approved' or preview) else None
        images[row['imagen_id']]['analysis_review']=analysis['human_review'] if analysis else None
        images[row['imagen_id']]['analysis_provenance']={'model':analysis['model'],'prompt_version':analysis['prompt_version'],'generated_at':analysis['generado_en']} if analysis and (analysis['human_review']['status']=='approved' or preview) else None
    if any(i['observations'] for i in images.values()):
        project=build(manifest,cfg,preview=preview)
        output_root=DATA/'preview' if preview else DATA
        months={m['month']:read(output_root/'analysis/months'/(m['month']+'.json')) for m in project['months']}
        days={d['date']:read(output_root/'analysis/days'/(d['date']+'.json')) for d in project['days']}
        value={'preview':preview,'project':project,'months':months,'days':days,'images':images}
    else:
        value=quality_snapshot(manifest,cfg,images)
    value=add_gallery(value,ROOT,drive=True,manifest=manifest,data=DATA)
    from pipeline.quality import review_queues
    queues=review_queues(manifest)
    scope_ids=set(value['gallery']['image_ids'])
    value['quality_queues']={name:[r['imagen_id'] for r in rows if r['imagen_id'] in scope_ids] for name,rows in queues.items()}
    value['startup']=STARTUP
    return value

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path=urlparse(self.path).path
        try:
            if path=='/calidad':
                from pipeline.quality_report import render
                return self.send_bytes(render(snapshot(),ROOT).encode('utf-8'),'text/html; charset=utf-8',report=True)
            if path=='/api/snapshot':
                query=parse_qs(urlparse(self.path).query)
                return self.send_bytes(json.dumps(snapshot(preview=query.get('preview')==['1'],drive=query.get('source')==['drive']),ensure_ascii=False).encode(), 'application/json; charset=utf-8')
            if path=='/api/range':
                from backend.periods import range_result
                query=parse_qs(urlparse(self.path).query)
                try:
                    result=range_result(snapshot(preview=query.get('preview')==['1']),query.get('from',[''])[0],query.get('to',[''])[0])
                except ValueError as exc:
                    return self.send_json_error(400,str(exc))
                return self.send_bytes(json.dumps(result,ensure_ascii=False).encode(),'application/json; charset=utf-8')
            if path.startswith('/media/'):
                image_id=path[len('/media/'):]
                drive_media=image_id.startswith('drive/')
                if drive_media:
                    image_id=image_id[len('drive/'):]
                if not drive_media and source(ROOT)['type'] == 'prepared':
                    media = prepared_media(image_id, ROOT)
                    return self.send_bytes(media.read_bytes(), 'image/jpeg') if media else self.send_error(404)
                manifest=read(DATA/'manifest.json',{'images':[]})
                row=next((r for r in manifest['images'] if r['imagen_id']==image_id),None)
                if not row or not row.get('derivative'):
                    return self.send_error(404,'Derivative unavailable')
                # Only cached derivatives. Navigation never triggers inference or bulk Drive reads.
                media=DATA/'cache'/row['derivative']['file']
                cache_root=(DATA/'cache').resolve()
                if media.resolve().parent != cache_root or media.suffix.lower() != '.jpg':
                    return self.send_error(404)
                import hashlib
                if not media.is_file() or hashlib.sha256(media.read_bytes()).hexdigest()!=row['derivative']['sha256']:
                    from pipeline.quality import restore_derivative
                    with SNAPSHOT_LOCK:
                        restored=restore_derivative(row,config())
                    if restored is None:
                        return self.send_error(404,'Prepared image unavailable')
                return self.send_bytes(media.read_bytes(),'image/jpeg')
            allowed={'/campus-background.png':'campus-background.png','/':'index.html','/index.html':'index.html','/app.js':'app.js','/style.css':'style.css','/review':'review.html','/review.html':'review.html','/review.js':'review.js','/projects.html':'projects.html','/projects.js':'projects.js','/theme.js':'theme.js'}
            if path not in allowed:
                return self.send_error(404)
            file=ROOT/'frontend'/allowed[path]
            return self.send_bytes(file.read_bytes(),mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        except (RuntimeError, ValueError):
            return self.send_json_error(503, 'No se pudieron cargar los datos activos. Revisa config.json y la entrada; si cambió el conjunto, conserva el historial y ejecuta ANALIZAR_IMAGENES.cmd --reset.')
        except Exception:
            return self.send_error(500,'Local processing error. Check pipeline configuration.')

    def send_bytes(self,content,mime,report=False):
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        policy=("default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'" if report else
                "default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Content-Security-Policy',policy)
        self.end_headers()
        self.wfile.write(content)

    def send_json_error(self,status,message):
        content=json.dumps({'error':message},ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.end_headers();self.wfile.write(content)

    def log_message(self,*args):
        pass

def serve(port, open_browser=False):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'dIAra: http://127.0.0.1:{port} | Revisión: http://127.0.0.1:{port}/review',flush=True)
    if open_browser:
        import threading,webbrowser
        threading.Thread(target=lambda:webbrowser.open(f'http://127.0.0.1:{port}'),daemon=True).start()
    server.serve_forever()


def main():
    import argparse
    parser=argparse.ArgumentParser(description='Iniciar dIAra con la fuente configurada en config.json.')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--open-browser',action='store_true')
    args=parser.parse_args()
    global STARTUP
    print('Preparando fotografías… No se utilizará Gemini.',flush=True)
    STARTUP=prepare_on_open(ROOT)
    from backend.storage import now
    STARTUP['finished_at']=now()
    print(STARTUP['message'],flush=True)
    from pipeline.quality_report import render
    (ROOT/'data/reporte_limpieza.html').write_text(render(snapshot(),ROOT),encoding='utf-8')
    serve(args.port,args.open_browser)


if __name__=='__main__':
    main()
