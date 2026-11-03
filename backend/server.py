import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import RLock
from urllib.parse import urlparse,parse_qs
from backend.storage import DATA, ROOT, config, read, digest
from pipeline.aggregate import build
from pipeline.analysis import current_analysis

SNAPSHOT_LOCK=RLock()

def snapshot(preview=False):
    with SNAPSHOT_LOCK:
        return _snapshot(preview)

def _snapshot(preview=False):
    cfg=config()
    manifest=read(DATA/'manifest.json', {'images':[], 'inventory_complete':False})
    project=build(manifest,cfg,preview=preview)
    output_root=DATA/"preview" if preview else DATA
    months={m['month']:read(output_root/'analysis/months'/(m['month']+'.json')) for m in project['months']}
    days={d['date']:read(output_root/'analysis/days'/(d['date']+'.json')) for d in project['days']}
    images={}
    for row in manifest['images']:
        analysis=current_analysis(row,cfg)
        images[row['imagen_id']]={k:row.get(k) for k in ('imagen_id','name','reference_datetime','reference_date','reference_source','camera_id','quality','selected','selection_reason','duplicate_of','privacy_status','source_uri','source_version')}
        images[row['imagen_id']]['media_url']='/media/'+row['imagen_id'] if row.get('derivative') else None
        images[row['imagen_id']]['observations']=analysis['observations'] if analysis and (analysis['human_review']['status']=='approved' or preview) else None
        images[row['imagen_id']]['analysis_review']=analysis['human_review'] if analysis else None
        images[row['imagen_id']]['analysis_provenance']={'model':analysis['model'],'prompt_version':analysis['prompt_version'],'generated_at':analysis['generado_en']} if analysis and (analysis['human_review']['status']=='approved' or preview) else None
    return {'preview':preview,'project':project,'months':months,'days':days,'images':images}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path=urlparse(self.path).path
        try:
            if path=='/api/snapshot':
                return self.send_bytes(json.dumps(snapshot(preview=parse_qs(urlparse(self.path).query).get('preview')==['1']),ensure_ascii=False).encode(), 'application/json; charset=utf-8')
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
                manifest=read(DATA/'manifest.json',{'images':[]})
                row=next((r for r in manifest['images'] if r['imagen_id']==image_id),None)
                if not row or not row.get('derivative'):
                    return self.send_error(404,'Derivative unavailable')
                # Only cached derivatives. Navigation never triggers inference or bulk Drive reads.
                media=DATA/'cache'/row['derivative']['file']
                cache_root=(DATA/'cache').resolve()
                if media.resolve().parent != cache_root or media.suffix.lower() != '.jpg':
                    return self.send_error(404)
                if not media.is_file():
                    return self.send_error(404,'Cache evicted. Rerun quality to restore.')
                return self.send_bytes(media.read_bytes(),'image/jpeg')
            allowed={'/campus-background.png':'campus-background.png','/':'index.html','/index.html':'index.html','/app.js':'app.js','/style.css':'style.css','/review':'review.html','/review.html':'review.html','/review.js':'review.js'}
            if path not in allowed:
                return self.send_error(404)
            file=ROOT/'frontend'/allowed[path]
            return self.send_bytes(file.read_bytes(),mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        except Exception:
            return self.send_error(500,'Local processing error. Check pipeline configuration.')

    def send_bytes(self,content,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'")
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
    print(f'dIAra local: http://127.0.0.1:{port} | Revisión: http://127.0.0.1:{port}/review',flush=True)
    if open_browser:
        import threading,webbrowser
        threading.Thread(target=lambda:webbrowser.open(f'http://127.0.0.1:{port}'),daemon=True).start()
    server.serve_forever()
