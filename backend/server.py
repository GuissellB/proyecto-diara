import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import RLock
from urllib.parse import urlparse,parse_qs,quote
from backend.storage import DATA, ROOT, config, read
from pipeline.aggregate import build
from pipeline.analysis import current_analysis
from backend.dataset import source, load_prepared, prepared_media, add_gallery, prepare_on_open, quality_snapshot, load_project, project_media

SNAPSHOT_LOCK=RLock()
SNAPSHOT_CACHE={}
STARTUP={}
from backend.period_analysis import overlay as period_overlay

def snapshot(preview=False,drive=False,project=None):
    # Solo volver a recorrer los bytes de todas las fotos cuando cambian los datos.
    paths=[DATA/'analysis/frame-decisions.json',DATA/'analysis/scene-flags.json',ROOT/'config.json',ROOT/'.secrets/token.json',DATA/'manifest.json',DATA/'analysis/periods.json',
           ROOT/'data/entrada/snapshot.json',ROOT/'data/entrada/periods.json']
    for directory,pattern in [(ROOT/'prompts','*.txt'),(DATA/'cache','*.jpg'),(DATA/'originals','*.bin'),
                              (DATA/'analysis/images','*.json'),(ROOT/'data/entrada','**/snapshot.json'),
                              (ROOT/'data/proyectos','*/snapshot.json'),(ROOT/'data/proyectos','*/media/*.jpg'),
                              (ROOT/'data/entrada','**/*.jpg'),(ROOT/'data/resultados','**/catalog.json'),
                              (ROOT/'data/resultados','**/results.json'),(ROOT/'data/resultados','**/cache/*.jpg')]:
        if directory.is_dir():paths.extend(directory.glob(pattern))
    signature=[]
    for path in paths:
        try:stat=path.stat();signature.append((str(path),stat.st_mtime_ns,stat.st_size))
        except FileNotFoundError:signature.append((str(path),None,None))
    signature=(tuple(signature),json.dumps(STARTUP,sort_keys=True))
    key=(str(ROOT),preview,drive,project)
    with SNAPSHOT_LOCK:
        cached=SNAPSHOT_CACHE.get(key)
        if cached and cached[0]==signature:
            from copy import deepcopy
            return deepcopy(cached[1])
        value=_snapshot(preview,drive,project)
        if len(SNAPSHOT_CACHE)>8:SNAPSHOT_CACHE.clear()
        from copy import deepcopy
        SNAPSHOT_CACHE[key]=(signature,deepcopy(value))
        return value

def _snapshot(preview=False,drive=False,project=None):
    if project and project!=config()['proyecto_id']:
        return period_overlay(load_project(project,ROOT),ROOT)
    if not drive and source(ROOT)['type'] == 'prepared':
        value=add_gallery(load_prepared(ROOT),ROOT)
        value['startup']=STARTUP
        return period_overlay(value,ROOT)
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
        images[row['imagen_id']]['prepared_sha256']=(row.get('derivative') or {}).get('sha256')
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
    value['quality_queues'].setdefault('images', []).extend(
        key for key in scope_ids if key not in value['quality_queues'].get('images', [])
        and set(images[key]['quality'].get('flags', [])) & {'scene_out_of_scope','scene_low_detail'})
    value['startup']=STARTUP
    return period_overlay(value,ROOT)

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path not in ('/api/comparison', '/api/review'):
            return self.send_json_error(404, 'Ruta desconocida.')
        # Solo la interfaz servida por este proceso local puede iniciar un envío.
        port = self.server.server_port
        host = self.headers.get('Host')
        if host not in (f'127.0.0.1:{port}', f'localhost:{port}') or self.headers.get('Origin') != 'http://' + host:
            return self.send_json_error(403, 'Abre la aplicación desde el servidor local.')
        if self.headers.get_content_type() != 'application/json':
            return self.send_json_error(415, 'Se esperaba una selección en JSON.')
        if self.path == '/api/review':
            return self.confirm_review()
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError()
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or not all(
                isinstance(body.get(k), str) and body[k] for k in ('project', 'before', 'after')
            ):
                raise ValueError()
        except (ValueError, TypeError):
            return self.send_json_error(400, 'Selecciona el proyecto y las dos fotografías.')
        try:
            from pipeline.period_analysis import analyze_pair
            value = snapshot(project=body['project'], preview=body.get('preview') is True)
            if value['project']['proyecto_id'] != body['project']:
                return self.send_json_error(400, 'El proyecto seleccionado cambió.')
            result = analyze_pair(value, body['before'], body['after'], ROOT)
        except ValueError as exc:
            return self.send_json_error(400, str(exc))
        except RuntimeError as exc:
            if str(exc).startswith('Ya hay una ejecución'):
                return self.send_json_error(409, 'Hay otro análisis en curso. Espera a que termine antes de volver a intentarlo.')
            return self.send_json_error(503, str(exc))
        except PermissionError:
            return self.send_json_error(503, 'El servidor no tiene permiso para acceder a los archivos del análisis. Abre dIAra con PRESENTAR_DIARA.cmd desde la carpeta del proyecto y vuelve a seleccionar las fotos.')
        except Exception:
            return self.send_json_error(500, 'No se pudo completar el análisis. Revisa la configuración local.')
        self.send_bytes(json.dumps(result, ensure_ascii=False).encode(), 'application/json; charset=utf-8')

    def confirm_review(self):
        from backend.frame_review import confirm
        from pipeline.process import exclusive_run
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 2 * 1024 * 1024:
                raise ValueError('Selección demasiado grande.')
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or not isinstance(body.get('project'), str) or not isinstance(body.get('action'), str):
                raise ValueError('Solicitud inválida.')
            with exclusive_run(DATA/'period-job'), SNAPSHOT_LOCK:
                view = snapshot(project=body['project'], drive=body.get('drive') is True, preview=True)
                result = confirm(view, body, ROOT)
                SNAPSHOT_CACHE.clear()
        except ValueError as exc:
            return self.send_json_error(400, str(exc))
        except RuntimeError:
            return self.send_json_error(409, 'Hay otro proceso activo. Vuelve a intentarlo al terminar.')
        except OSError:
            return self.send_json_error(503, 'No se pudo guardar la selección local.')
        self.send_bytes(json.dumps(result).encode(), 'application/json; charset=utf-8')

    def do_GET(self):
        path=urlparse(self.path).path
        try:
            if path=='/api/review':
                from backend.frame_review import review_data
                query=parse_qs(urlparse(self.path).query)
                view=snapshot(project=query.get('project',[None])[0],preview=True,drive=query.get('source')==['drive'])
                result=review_data(view,ROOT)
                return self.send_bytes(json.dumps(result,ensure_ascii=False).encode(),'application/json; charset=utf-8')
            if path.startswith('/media/review/'):
                parts=path[len('/media/review/'):].split('/')
                if len(parts)!=2:return self.send_error(404)
                media=project_media(*parts, ROOT, for_review=True)
                return self.send_bytes(media.read_bytes(),'image/jpeg') if media else self.send_error(404)
            if path=='/calidad':
                from pipeline.quality_report import render
                query=parse_qs(urlparse(self.path).query)
                return self.send_bytes(render(snapshot(project=query.get('project',[None])[0],drive=query.get('source')==['drive']),ROOT).encode('utf-8'),'text/html; charset=utf-8',report=True)
            if path=='/api/snapshot':
                from backend.comparisons import saved_pairs, framing_alerts
                query=parse_qs(urlparse(self.path).query)
                try:
                    value=snapshot(preview=query.get('preview')==['1'],drive=query.get('source')==['drive'],project=query.get('project',[None])[0])
                except ValueError as exc:
                    return self.send_json_error(404,str(exc))
                value['saved_pairs'] = saved_pairs(value, DATA)
                value['framing_alerts'] = framing_alerts(value, DATA)
                return self.send_bytes(json.dumps(value,ensure_ascii=False).encode(), 'application/json; charset=utf-8')
            if path=='/api/comparison':
                from backend.comparisons import comparison_result
                query=parse_qs(urlparse(self.path).query)
                try:
                    value=comparison_result(snapshot(preview=query.get('preview')==['1'],project=query.get('project',[None])[0]),
                        query.get('before',[''])[0],query.get('after',[''])[0],DATA)
                except ValueError as exc:
                    return self.send_json_error(400,str(exc))
                value['can_analyze'] = value['status'] == 'pending'
                return self.send_bytes(json.dumps(value,ensure_ascii=False).encode(),'application/json; charset=utf-8')
            if path=='/api/range':
                from backend.periods import range_result
                query=parse_qs(urlparse(self.path).query)
                try:
                    result=range_result(snapshot(preview=query.get('preview')==['1']),query.get('from',[''])[0],query.get('to',[''])[0])
                except ValueError as exc:
                    return self.send_json_error(400,str(exc))
                return self.send_bytes(json.dumps(result,ensure_ascii=False).encode(),'application/json; charset=utf-8')
            if path.startswith('/media/project/'):
                parts=path[len('/media/project/'):].split('/')
                if len(parts)!=2:return self.send_error(404)
                try:media=project_media(parts[0],parts[1],ROOT)
                except ValueError:return self.send_error(404)
                return self.send_bytes(media.read_bytes(),'image/jpeg') if media else self.send_error(404)
            if path.startswith('/media/'):
                image_id=path[len('/media/'):]
                drive_media=image_id.startswith('drive/')
                if drive_media:
                    image_id=image_id[len('drive/'):]
                if not drive_media and source(ROOT)['type'] == 'prepared':
                    media = prepared_media(image_id, ROOT)
                    return self.send_bytes(media.read_bytes(), 'image/jpeg') if media else self.send_error(404)
                from backend.period_analysis import manifest_rows
                row=manifest_rows(DATA/'manifest.json').get(image_id)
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
            allowed={'/campus-background.png':'campus-background.png','/':'index.html','/index.html':'index.html','/app.js':'app.js','/style.css':'style.css','/review':'review.html','/review.html':'review.html','/review.js':'review.js','/review.css':'review.css','/projects.html':'projects.html','/projects.js':'projects.js','/theme.js':'theme.js'}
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

def serve(port, open_browser=False, start_page=""):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    url=f'http://127.0.0.1:{server.server_port}/{start_page}'
    print(f'dIAra: {url}',flush=True)
    if open_browser:
        import threading,webbrowser
        threading.Thread(target=lambda:webbrowser.open(url),daemon=True).start()
    server.serve_forever()


def main():
    import argparse
    parser=argparse.ArgumentParser(description='Iniciar dIAra con la fuente configurada en config.json.')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--open-browser',action='store_true')
    parser.add_argument('--presentation',action='store_true',help='Abrir el catálogo con los datos locales ya preparados.')
    args=parser.parse_args()
    global STARTUP
    if args.presentation:
        print('Cargando las fotos y los análisis guardados en este equipo…',flush=True)
        for project in (None,'puente-maria-aguilar'):
            view=snapshot(project=project)
            print(view['project']['nombre'], '·', view['gallery']['counts']['ready'], 'fotos listas',flush=True)
        return serve(args.port,args.open_browser,'projects.html')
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
