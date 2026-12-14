"""Preparación local v1: métricas descriptivas y alerta de oscuridad, sin inferencia."""
import io
import math

VERSION = 'calidad-imagen-v1'
TRANSFORM = 'orientacion-origen-fit1600-v3'
DARKNESS = 'alerta-oscuridad-v1'


def orientation(row, cfg, prepared=False):
    settings = cfg.get('quality', {}).get('orientation', {})
    if prepared:
        settings = cfg.get('data_source', {}).get('orientation', {'mode': 'already_prepared'})
    mode = settings.get('mode', 'exif')
    angle = settings.get('degrees', 0)
    cameras = settings.get('by_camera', {})
    images = settings.get('by_image', {})
    if not prepared and not settings and row.get('camera_id') in cfg.get('rotation_by_camera', {}):
        mode, angle = 'fixed', cfg['rotation_by_camera'][row['camera_id']]
    if row.get('camera_id') in cameras:
        mode, angle = 'fixed', cameras[row['camera_id']]
    if row['imagen_id'] in images:
        mode, angle = 'fixed', images[row['imagen_id']]
    if mode not in ('exif', 'fixed', 'already_prepared') or type(angle) is not int or angle not in (0, 90, 180, 270):
        raise RuntimeError('Orientación inválida: usa exif, already_prepared o fixed y grados 0/90/180/270.')
    return {'mode': mode, 'degrees': angle if mode == 'fixed' else 0}


def roi_for(row, cfg):
    quality = cfg.get('quality', {})
    value = quality.get('roi_by_image', {}).get(row['imagen_id'],
            quality.get('roi_by_camera', {}).get(row.get('camera_id')))
    if value is not None and (not isinstance(value, list) or len(value) != 4 or
            any(type(v) not in (float, int) or not math.isfinite(v) for v in value) or
            not (0 <= value[0] < value[2] <= 1 and 0 <= value[1] < value[3] <= 1)):
        raise RuntimeError('ROI inválida: [izquierda, arriba, derecha, abajo] entre 0 y 1.')
    return value


def measure(image):
    import cv2
    import numpy as np
    gray = np.asarray(image.convert('L'))
    return {'mean_luminance': float(gray.mean()), 'luminance_std': float(gray.std()),
            'laplacian_variance': float(cv2.Laplacian(gray, cv2.CV_64F).var()),
            'fraction_0_to_5': float((gray <= 5).mean()),
            'fraction_250_to_255': float((gray >= 250).mean()),
            'width': image.width, 'height': image.height}


def evaluate(content, thresholds=None, policy=None, roi=None):
    from PIL import Image, ImageOps
    thresholds = thresholds or {}
    policy = policy or {'mode': 'exif', 'degrees': 0}
    with Image.open(io.BytesIO(content)) as raw:
        raw.verify()
    with Image.open(io.BytesIO(content)) as raw:
        exif = raw.getexif()
        exif_orientation = exif.get(274)
        capture = exif.get(36867) or exif.get(306)
        # Misma base que el experimento: píxeles completos del origen antes de transformar.
        metrics = measure(raw)
        if policy['mode'] == 'exif':
            image = ImageOps.exif_transpose(raw).convert('RGB')
        else:
            image = raw.convert('RGB')
            if policy['mode'] == 'fixed':
                image = image.rotate(policy['degrees'], expand=True)
        # No se aplican EXIF y giro fijo juntos. El derivado no conserva EXIF de orientación.
        image.info.pop('exif', None)
        dark = metrics['mean_luminance'] < 20 and metrics['fraction_0_to_5'] >= .25
        flags = ['probable_severe_darkness'] if dark else []
        informative = []
        if metrics['laplacian_variance'] < thresholds.get('blur_variance', 60):
            informative.append('probable_blur')
        if metrics['width'] < thresholds.get('min_width', 640):
            informative.append('low_resolution')
        report = {'status': 'review' if dark else 'approved', 'flags': flags,
                  'informational_flags': informative, 'metrics': metrics,
                  'version': VERSION, 'measurement_scope': 'original_full_before_transform',
                  'darkness_rule_version': DARKNESS,
                  'exif_datetime_raw': str(capture) if capture else None,
                  'exif_orientation': int(exif_orientation) if exif_orientation is not None else None,
                  'orientation': policy, 'roi': roi, 'roi_metrics': None,
                  'reasons': ['Oscuridad intensa: revisar utilidad; no se elimina el original.'] if dark else
                             ['Sin alertas técnicas bloqueantes; no certifica contenido, privacidad ni utilidad por tarea.']}
        if roi is not None:
            box = (int(roi[0]*image.width), int(roi[1]*image.height),
                   int(roi[2]*image.width), int(roi[3]*image.height))
            if box[2] <= box[0] or box[3] <= box[1]:
                raise RuntimeError('La ROI no contiene píxeles a esta resolución.')
            report['roi_metrics'] = measure(image.crop(box))
        return image.copy(), report
