import argparse
import sys
from backend.storage import DATA, config, read

def main():
    parser=argparse.ArgumentParser(description='dIAra: piloto local real, originales de solo lectura')
    sub=parser.add_subparsers(dest='command',required=True)
    for name in ('inventory','sample','quality','aggregate','status','orient-cache'):
        sub.add_parser(name)
    p=sub.add_parser('auth'); p.add_argument('--no-browser',action='store_true')
    p=sub.add_parser('analyze'); p.add_argument('--limit',type=int,default=1)
    p=sub.add_parser('serve'); p.add_argument('--port',type=int,default=8765); p.add_argument('--open-browser',action='store_true')
    p=sub.add_parser('review'); p.add_argument('image_id'); p.add_argument('status',choices=['approved','review','rejected']); p.add_argument('--reason',required=True); p.add_argument('--privacy',choices=['not_reviewed','local_reviewed'],default='not_reviewed')
    p=sub.add_parser('review-analysis'); p.add_argument('image_id'); p.add_argument('status',choices=['approved','rejected','pending']); p.add_argument('--reason',required=True)
    args=parser.parse_args(); cfg=config()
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
        from pipeline.drive import Drive
        from pipeline.quality import quality
        quality(Drive(),manifest,cfg); print('Calidad evaluada; requiere revisión en /review.')
    elif args.command=='orient-cache':
        from pipeline.quality import rotate_cached
        print('Derivados con orientación corregida:',rotate_cached(manifest,cfg))
    elif args.command=='review':
        from pipeline.quality import review
        review(manifest,args.image_id,args.status,args.reason,args.privacy); print('Revisión guardada, originales intactos.')
    elif args.command=='analyze':
        from pipeline.analysis import analyze
        if args.limit<1: raise ValueError('limit debe ser positivo')
        print('Inferencias realizadas:',analyze(manifest,cfg,args.limit))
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
