import argparse
from backend.storage import ROOT, read
from backend.dataset import source


def main(argv=None):
    parser = argparse.ArgumentParser(description='Preparar imágenes sin llamar a Gemini.')
    sub = parser.add_subparsers(dest='action', required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--image')
    p = sub.add_parser('quality-review')
    p.add_argument('image_id')
    p.add_argument('status', choices=['approved', 'review', 'rejected'])
    p.add_argument('--reason', required=True)
    p.add_argument('--reviewer', required=True)
    p.add_argument('--drive',action='store_true',help='Resolver una alerta de Drive aunque la interfaz principal siga usando la muestra.')
    args = parser.parse_args(argv)
    if source()['type'] == 'prepared' and not getattr(args,'drive',False):
        from pipeline.preparation import prepare, review
        if args.action == 'prepare':
            catalog, counts = prepare(ids=[args.image] if args.image else None)
            print('Preparación terminada, sin usar Gemini:', counts)
            print('Alertas pendientes:', ', '.join(key for key, row in catalog['images'].items() if row['quality']['status'] == 'review') or 'ninguna')
        else:
            review(args.image_id, args.status, args.reason, args.reviewer)
            print('Decisión guardada. Recarga dIAra para consultar los resultados.')
    else:
        from pipeline.process import exclusive_run
        from pipeline.quality import quality, review
        with exclusive_run(ROOT/'data/drive-job'):
            manifest = read(ROOT / 'data/manifest.json', {'images': []})
            if args.action == 'quality-review':
                review(manifest,args.image_id,args.status,args.reason,reviewer=args.reviewer,cfg=read(ROOT/'config.json'))
                print('Revisión de Drive guardada; privacidad y análisis de IA se conservan por separado.')
            else:
                from pipeline.drive import Drive
                if args.image:
                    raise RuntimeError('Para Drive prepare evalúa las candidatas seleccionadas en el manifiesto.')
                quality(Drive(), manifest, read(ROOT / 'config.json'))
                print('Preparación de candidatas de Drive terminada, sin usar Gemini.')
    return 0
