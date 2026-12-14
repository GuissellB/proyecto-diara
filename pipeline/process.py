"""Análisis de las imágenes de la fuente activa con el prompt compartido."""
import argparse
import hashlib
import os
import sys
from contextlib import contextmanager
from datetime import datetime, timezone

from backend.storage import ROOT, digest, now, read, write
from backend.dataset import source, prepared_paths, load_input


@contextmanager
def exclusive_run(local):
    local.mkdir(parents=True, exist_ok=True)
    lock = local / 'running.lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError('Ya hay una ejecución. Si terminó de forma abrupta, verifica que no siga activa antes de quitar el archivo running.lock de ' + str(local)) from None
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(str(os.getpid()))
        yield
    finally:
        lock.unlink()


def selection(snapshot, image=None, day=None, all_images=False):
    images = snapshot['images']
    if not images:
        raise RuntimeError('La entrada activa no contiene imágenes para analizar.')
    if image:
        if image not in images:
            raise RuntimeError('Foto desconocida. Consulta --list.')
        return [image]
    if day:
        ids = [key for key, value in images.items() if value['reference_date'] == day]
        if not ids:
            raise RuntimeError('Esta fecha no tiene fotos en la muestra local. Consulta --list.')
        return sorted(ids)
    return sorted(images) if all_images else [sorted(images)[0]]


def run(fixture, ids, settings, *, root=ROOT, local=None, infer_fn=None):
    # Todas las comprobaciones locales se completan antes de la primera solicitud.
    from pipeline.gemini import infer
    from pipeline.gemini_schema import transport_schema
    from pipeline.results import apply_results, compatible, input_identity
    from jsonschema import Draft202012Validator, FormatChecker

    infer_fn = infer if infer_fn is None else infer_fn
    input_dir, default_results = prepared_paths(root)
    local = default_results if local is None else local
    prompt = (root / 'prompts/actual.txt').read_text(encoding='utf-8-sig').strip()
    if not prompt:
        raise RuntimeError('El prompt está vacío.')
    schema = read(root / 'schemas/observations.json')
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    model = settings.get('model')
    project_id = settings.get('project_id')
    if model not in ('gemini-2.5-flash-lite', 'gemini-3.5-flash-lite') or not project_id:
        raise RuntimeError('Completa primero --setup; consulta README.md.')
    try:
        confirmed = datetime.fromisoformat(settings['confirmed_at'])
        age = (datetime.now(timezone.utc) - confirmed).total_seconds()
    except (KeyError, TypeError, ValueError):
        raise RuntimeError('Falta confirmar el nivel gratuito con --confirm-free-tier.') from None
    if age < 0 or age > 24 * 3600:
        raise RuntimeError('La confirmación del nivel gratuito expiró. Verifica tu proyecto y usa --confirm-free-tier.')
    key = (root / '.secrets/gemini_api_key.txt').read_text(encoding='utf-8-sig').strip()
    if not key or any(c.isspace() for c in key):
        raise RuntimeError('Falta una clave válida en .secrets/gemini_api_key.txt.')
    fingerprint = hashlib.sha256(key.encode()).hexdigest()
    if settings.get('key_fingerprint') != fingerprint:
        raise RuntimeError('La clave cambió. Verifica su proyecto y repite --setup.')
    trial_key = digest([prompt, schema, model])
    trial = local / 'history' / trial_key
    prompt_version = 'prompt-' + trial_key[:16]
    cfg = {'model': {'name': model, 'version': model, 'adapter': 'gemini_api',
                    'agreed': True, 'external_send_authorized': True, 'free_only': True},
           'prompt_version': prompt_version}
    results_path = local / 'results.json'
    results = read(results_path, {'base_fingerprint': digest(fixture), 'input_identity': input_identity(fixture), 'images': {}})
    if not compatible(fixture, results):
        raise RuntimeError('La muestra original cambió. Conserva tus resultados y ejecuta --reset.')
    with exclusive_run(local):
        from pipeline.preparation import prepare, media_path
        if digest(load_input(root)) != digest(fixture):
            raise RuntimeError('La entrada cambió durante la ejecución. Vuelve a seleccionar las fotos.')
        catalog, _ = prepare(root, locked=True)
        rows = []
        for image_id in ids:
            record = catalog['images'][image_id]
            if record['quality']['status'] != 'approved' or record.get('duplicate_of') or not record.get('derivative'):
                print('Sin enviar; alerta, rechazo o duplicado:', image_id, flush=True)
                continue
            derivative = record['derivative']
            image = local / 'quality/cache' / derivative['file']
            sha = derivative['sha256']
            rows.append(({'imagen_id': image_id, 'source_version': record['quality_version'], 'sha256': sha,
                          'derivative': derivative}, image))
        if not rows:
            print('No hay imágenes listas para analizar. Abre Revisar alertas en la aplicación.')
            return 0
        # Leer otra vez dentro del bloqueo para no perder cambios de otra ejecución.
        results = read(results_path, results)
        if not compatible(fixture, results):
            raise RuntimeError('La muestra local no coincide. Ejecuta --reset.')
        # Actualizar el catálogo no obliga a perder respuestas de fotos que siguen iguales.
        results['images'] = {key: value for key, value in results['images'].items()
                             if key in fixture['snapshot']['images'] and
                             (not value.get('input_record_fingerprint') or value['input_record_fingerprint'] == digest(fixture['snapshot']['images'][key]))}
        for existing_id, value in results['images'].items():
            value.setdefault('input_record_fingerprint', digest(fixture['snapshot']['images'][existing_id]))
        results.update(base_fingerprint=digest(fixture), input_identity=input_identity(fixture))
        write(trial / 'gemini-authorization.json', {
            'allowed_image_ids': [row['imagen_id'] for row, _ in rows], 'model': model, 'project_id': project_id,
            'billing_tier_confirmed': 'free', 'confirmed_at': settings['confirmed_at'],
            'key_fingerprint': hashlib.sha256(key.encode()).hexdigest(), 'prompt_version': prompt_version})
        trial.mkdir(parents=True, exist_ok=True)
        (trial / 'prompt.txt').write_text(prompt + '\n', encoding='utf-8')
        write(trial / 'schema.json', schema)
        for row, image in rows:
            image_id = row['imagen_id']
            source_image = media_path(input_dir, image_id)
            if (hashlib.sha256(image.read_bytes()).hexdigest() != row['sha256'] or
                    hashlib.sha256(source_image.read_bytes()).hexdigest() != catalog['images'][image_id]['source_sha256']):
                raise RuntimeError('Una imagen cambió después de prepararla. Repite la preparación antes de enviar.')
            print('Analizando/reutilizando:', image_id, flush=True)
            observations, version = infer_fn(row, cfg, image, prompt, schema,
                transport=transport_schema(schema), root=root, data=trial, project_id=project_id)
            errors = sorted(validator.iter_errors(observations), key=lambda error: str(list(error.absolute_path)))
            if errors:
                path = '.'.join(str(part) for part in errors[0].absolute_path) or '(raíz)'
                write(trial / 'errors' / (image_id + '.json'), {
                    'type': 'SchemaValidationError', 'field': path,
                    'rule': errors[0].validator, 'generated_at': now()})
                raise RuntimeError(f'Respuesta incompatible con el esquema: {path}, regla {errors[0].validator}. No se activó. Revisa {trial}.')
            raw = read(trial / 'analysis/responses' / (image_id + '.json'), {})
            result = {'observations': observations, 'source_sha256': row['sha256'],
                      'input_record_fingerprint': digest(fixture['snapshot']['images'][image_id]),
                      'provenance': {'model': {'name': model, 'version': version, 'adapter': 'gemini_api'},
                                     'prompt_version': prompt_version, 'input_sha256': row['sha256'],
                                     'generated_at': raw.get('generado_en') or now()}}
            results['images'][image_id] = result
            # Verificar también los resúmenes antes de activar una respuesta nueva.
            apply_results(fixture, results)
            write(trial / 'validated' / (image_id + '.json'), result)
            write(results_path, results)
            print('Disponible en dIAra (pendiente de revisión):', image_id, flush=True)
    print('Recarga la página con F5. Día, mes, comparación y observaciones usan los resultados locales.')
    return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--setup', action='store_true', help='Configurar el proyecto local; no llama a Gemini.')
    actions.add_argument('--list', action='store_true', help='Listar IDs y fechas sin llamar a Gemini.')
    actions.add_argument('--reset', action='store_true', help='Volver a la muestra original; conserva el historial.')
    photos = parser.add_mutually_exclusive_group()
    photos.add_argument('--image', help='ID local, por ejemplo foto-001. Predeterminado: primera foto.')
    photos.add_argument('--day', help='Todas las fotos locales de una fecha YYYY-MM-DD.')
    photos.add_argument('--all', action='store_true', dest='all_images', help='Toda la muestra local, explícitamente.')
    parser.add_argument('--project-id', help='ID real del proyecto de Google de tu clave, para --setup.')
    parser.add_argument('--model', choices=['gemini-2.5-flash-lite', 'gemini-3.5-flash-lite'])
    parser.add_argument('--confirm-free-tier', action='store_true', help='Confirmas que verificaste el nivel gratuito en AI Studio. No es una consulta de facturación.')
    parser.add_argument('--dry-run', action='store_true', help='Mostrar la selección y salir sin usar Gemini.')
    parser.add_argument('--limit', type=int, default=1, help='Límite para la fuente pipeline; para prepared usa --image, --day o --all.')
    args = parser.parse_args(argv)
    if source(ROOT)['type'] == 'pipeline':
        if any((args.setup, args.list, args.reset, args.image, args.day, args.all_images,
                args.project_id, args.model, args.confirm_free_tier, args.dry_run)):
            raise RuntimeError('La fuente pipeline utiliza analyze --limit y su configuración de calidad y autorización. La selección por imagen o fecha corresponde a la fuente prepared.')
        if args.limit < 1:
            raise RuntimeError('--limit debe ser positivo.')
        from pipeline.analysis import analyze
        with exclusive_run(ROOT/'data/drive-job'):
            print('Inferencias realizadas:', analyze(read(ROOT / 'data/manifest.json', {'images': []}), read(ROOT / 'config.json'), args.limit))
        return 0
    if args.limit != 1:
        raise RuntimeError('Para imágenes preparadas selecciona --image, --day o --all.')
    fixture = load_input(ROOT)
    _, local = prepared_paths(ROOT)
    settings_path = ROOT / '.secrets/gemini.json'
    if args.list:
        for key, image in sorted(fixture['snapshot']['images'].items()):
            print(key, image['reference_datetime'], image['name'])
        return 0
    if args.reset:
        with exclusive_run(local):
            previous = read(local / 'results.json')
            if previous:
                write(local / 'history' / ('reset-' + digest([now(), previous])[:16] + '.json'), previous)
            write(local / 'results.json', {'base_fingerprint': digest(fixture), 'images': {}})
        print('Muestra original restaurada en dIAra. Recarga con F5. El historial se conserva.')
        return 0
    if args.dry_run:
        ids = selection(fixture['snapshot'], args.image, args.day, args.all_images)
        print('Sin solicitudes a Gemini. Fotos:', ', '.join(ids), '\nMáximo de solicitudes nuevas:', len(ids))
        return 0
    settings = read(settings_path, {})
    if args.setup:
        if not args.project_id or not args.confirm_free_tier:
            raise RuntimeError('--setup requiere --project-id y --confirm-free-tier, después de verificar el proyecto en AI Studio.')
        if not (ROOT / '.secrets/gemini_api_key.txt').is_file():
            raise RuntimeError('Guarda primero tu clave en .secrets/gemini_api_key.txt; nunca la pongas en el prompt.')
        key = (ROOT / '.secrets/gemini_api_key.txt').read_text(encoding='utf-8-sig').strip()
        if not key or any(c.isspace() for c in key):
            raise RuntimeError('La clave guardada no tiene un formato válido; su contenido no se muestra.')
        settings = {'project_id': args.project_id,
                    'model': args.model or read(ROOT / 'config.json')['model']['name'], 'confirmed_at': now(),
                    'key_fingerprint': hashlib.sha256(key.encode()).hexdigest()}
        write(settings_path, settings)
        print('Configuración local guardada. No se llamó a Gemini. Ya puedes ejecutar --image foto-001.')
        return 0
    if args.project_id or args.model:
        raise RuntimeError('Para cambiar proyecto o modelo usa --setup.')
    if args.confirm_free_tier and settings.get('project_id'):
        settings['confirmed_at'] = now()
        write(settings_path, settings)
    ids = selection(fixture['snapshot'], args.image, args.day, args.all_images)
    print(f'Prueba explícita con {len(ids)} foto(s). No se consulta Drive ni se modifica la muestra original.', flush=True)
    run(fixture, ids, settings)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (Exception, KeyboardInterrupt) as exc:
        # Respuestas y excepciones de terceros pueden contener datos sensibles.
        message = str(exc) if type(exc) is RuntimeError else 'Prueba detenida. No se activó la respuesta fallida ni se reintentó. Revisa el historial local o la configuración.'
        print(message, file=sys.stderr)
        sys.exit(1)
