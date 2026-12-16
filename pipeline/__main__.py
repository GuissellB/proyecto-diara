import argparse
import sys
from backend.storage import DATA, config, read

def main():
    if sys.argv[1:2] == ['analyze-periods']:
        from pipeline.period_analysis import main as periods
        return periods(sys.argv[2:])
    if sys.argv[1:2] == ['sync-drive']:
        from pipeline.ingestion import main as sync
        return sync(sys.argv[2:])
    if sys.argv[1:2] == ['analyze']:
        from pipeline.process import main as process_images
        return process_images(sys.argv[2:])
    if sys.argv[1:2] in (['prepare'], ['quality-review']):
        from pipeline.preparation_cli import main as prepare_images
        return prepare_images(sys.argv[1:])
    parser=argparse.ArgumentParser(description='dIAra: inventario, calidad, análisis y consulta')
    sub=parser.add_subparsers(dest='command',required=True)
    for name in ('inventory','sample','quality','aggregate','status','orient-cache'):
        sub.add_parser(name)
    sub.add_parser('sync-drive',help='Inventario, calidad y selección temporal sin Gemini; sync-drive --help muestra opciones.')
    sub.add_parser('prepare',help='Preparar la fuente activa sin Gemini.')
    sub.add_parser('quality-review',help='Guardar revisión de calidad de la fuente activa.')
    p=sub.add_parser('auth'); p.add_argument('--no-browser',action='store_true')
    sub.add_parser('analyze',help='Analizar imágenes de la fuente activa; analyze --help muestra las opciones.')
    p=sub.add_parser('serve'); p.add_argument('--port',type=int,default=8765); p.add_argument('--open-browser',action='store_true')
    p=sub.add_parser('review'); p.add_argument('image_id'); p.add_argument('status',choices=['approved','review','rejected']); p.add_argument('--reason',required=True); p.add_argument('--privacy',choices=['not_reviewed','local_reviewed'],default=None); p.add_argument('--reviewer')
    p=sub.add_parser('review-analysis'); p.add_argument('image_id'); p.add_argument('status',choices=['approved','rejected','pending']); p.add_argument('--reason',required=True)
    args=parser.parse_args(); cfg=config()
    from pipeline.process import exclusive_run
    if args.command in ('inventory','sample','quality','orient-cache','review','review-analysis','aggregate'):
        with exclusive_run(DATA/'drive-job'):
            return dispatch(args,cfg)
    return dispatch(args,cfg)

def dispatch(args,cfg):
    manifest=read(DATA/'manifest.json',{'images':[],'inventory_complete':False})
    if args.command=='auth':
        from pipeline.drive import Drive
        Drive(authenticate=True,open_browser=not args.no_browser); print('OAuth de lectura guardado localmente.')
    elif args.command=='inventory':
        from pipeline.drive import Drive
        from pipeline.inventory import inventory
        value=inventory(Drive(),cfg); print(f"Inventario: {len(value['images'])} fotos; {len(value['errors'])} errores de acceso.")
        if value['errors']: return 2
    elif args.command=='sample':
        from pipeline.inventory import sample
        if not manifest.get('inventory_complete'): raise RuntimeError('Completa primero el inventario.')
        value=sample(manifest,cfg); print('Candidatas:',sum(r['selected'] for r in value['images']))
    elif args.command=='quality':
        from backend.dataset import source
        if source()['type'] == 'prepared':
            from pipeline.preparation import prepare
            _, counts = prepare()
            print('Calidad:', counts)
            return 0
        from pipeline.drive import Drive
        from pipeline.quality import quality
        quality(Drive(),manifest,cfg); print('Calidad evaluada; revisar únicamente alertas técnicas. Privacidad separada.')
    elif args.command=='orient-cache':
        from pipeline.quality import rotate_cached
        print('Derivados con orientación corregida:',rotate_cached(manifest,cfg))
    elif args.command=='review':
        from pipeline.quality import review
        review(manifest,args.image_id,args.status,args.reason,args.privacy,args.reviewer); print('Revisión guardada, originales intactos.')
    elif args.command=='review-analysis':
        from pipeline.analysis import review_analysis
        review_analysis(args.image_id,args.status,args.reason); print('Revisión de inferencia guardada.')
    elif args.command=='aggregate':
        from pipeline.aggregate import build
        print('Estado:',build(manifest,cfg)['status'])
    elif args.command=='serve':
        from backend.server import serve
        serve(args.port,args.open_browser)
    elif args.command=='status':
        print('Drive:', 'token local presente' if (__import__('pathlib').Path(__file__).resolve().parents[1]/'.secrets/token.json').exists() else 'autenticación pendiente')
        print('Fotos inventariadas:',len(manifest['images'])); print('Modelo:',cfg['model']['adapter'],'; acordado:',cfg['model']['agreed'])
    return 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        # OAuth/HTTP exceptions can contain responses, URLs or credentials.
        # Only our controlled operational RuntimeErrors are displayed in detail.
        detail = str(exc) if type(exc) is RuntimeError else 'Detalle omitido para no exponer datos sensibles. Revisa la configuración local.'
        print(f'{type(exc).__name__}: {detail}',file=sys.stderr)
        sys.exit(1)
