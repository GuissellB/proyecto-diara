"""Preparación, alertas, revisión y consulta HTTP sin servicios externos."""
import copy
import hashlib
import io
import json
import shutil
import tempfile
import threading
import unittest
import urllib.request
from http.server import HTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from backend.dataset import load_prepared, prepared_media, prepared_paths
from backend.storage import ROOT, now, read, validate, write
from pipeline.preparation import prepare, review
from pipeline.process import run
from pipeline.quality_core import evaluate


def image_bytes(color, exif_orientation=None):
    image = Image.new('RGB', (800, 600), color)
    if color == 'red':
        image.paste('blue', (0, 300, 800, 600))
    stream = io.BytesIO()
    exif = Image.Exif()
    if exif_orientation:
        exif[274] = exif_orientation
    image.save(stream, 'JPEG', exif=exif)
    return stream.getvalue()


class QualityFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ('config.json', 'prompts/actual.txt', 'schemas/observations.json','frontend/quality-report.html','frontend/quality-reference.html'):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        self.cfg = read(self.root / 'config.json')
        self.fixture = read(ROOT / 'data/entrada/snapshot.json')
        snapshot = self.fixture['snapshot']
        snapshot['images'] = {key: value for key, value in snapshot['images'].items() if key in ('foto-001', 'foto-002', 'foto-003')}
        snapshot['days'] = {'2026-04-17': snapshot['days']['2026-04-17']}
        snapshot['months'] = {'2026-04': snapshot['months']['2026-04']}
        snapshot['project']['months'] = [m for m in snapshot['project']['months'] if m['month'] == '2026-04']
        for image in snapshot['images'].values():
            image['observations'] = None
        snapshot['days']['2026-04-17']['counts']['inventoried'] = 3
        self.directory, self.local = prepared_paths(self.root)
        media = self.directory / 'media'
        media.mkdir(parents=True)
        (media / 'foto-001.jpg').write_bytes(image_bytes('red', 3))
        (media / 'foto-002.jpg').write_bytes(image_bytes('black'))
        (media / 'foto-003.jpg').write_bytes(image_bytes('red', 3))
        self.save()
        (self.root / '.secrets').mkdir()
        key = 'SYNTHETIC_KEY'
        (self.root / '.secrets/gemini_api_key.txt').write_text(key)
        self.settings = {'project_id': 'synthetic', 'model': 'gemini-2.5-flash-lite', 'confirmed_at': now(),
                         'key_fingerprint': hashlib.sha256(key.encode()).hexdigest()}
        self.observations = read(ROOT / 'data/entrada/snapshot.json')['snapshot']['images']['foto-001']['observations']

    def tearDown(self):
        self.tmp.cleanup()

    def save(self):
        write(self.directory / 'snapshot.json', self.fixture)
        write(self.root / 'config.json', self.cfg)

    def test_auto_source_uses_drive_after_connection_and_never_hides_a_stale_token(self):
        from backend.dataset import source
        self.cfg['data_source']['type']='auto'
        self.save()
        self.assertEqual(source(self.root)['type'],'prepared')
        (self.root/'.secrets/token.json').write_text('{}')
        self.assertEqual(source(self.root)['type'],'pipeline')
        self.assertEqual(source(self.root)['type'],'pipeline')  # La validez se comprueba al conectar, sin sustituir la fuente.

    def test_incremental_duplicates_and_originals_are_preserved(self):
        before = {p.name: p.read_bytes() for p in (self.directory / 'media').iterdir()}
        catalog, stats = prepare(self.root)
        self.assertEqual(stats['processed'], 3)
        self.assertEqual(catalog['images']['foto-003']['duplicate_of'], 'foto-001')
        self.assertEqual(catalog['images']['foto-002']['quality']['status'], 'review')
        self.assertEqual(catalog['images']['foto-001']['quality']['status'], 'approved')
        self.assertEqual(prepare(self.root)[1]['reused'], 3)
        for name, content in before.items():
            self.assertEqual((self.directory / 'media' / name).read_bytes(), content)
            self.assertEqual((self.local / 'quality/originals' / (hashlib.sha256(content).hexdigest()+'.bin')).read_bytes(), content)
        self.fixture['snapshot']['images']['foto-004'] = copy.deepcopy(self.fixture['snapshot']['images']['foto-001'])
        self.fixture['snapshot']['images']['foto-004']['imagen_id'] = 'foto-004'
        (self.directory / 'media/foto-004.jpg').write_bytes(image_bytes('green'))
        self.save()
        stats = prepare(self.root)[1]
        self.assertEqual((stats['processed'], stats['reused']), (1, 3))
        self.assertFalse((self.local / 'quality/registro.csv').exists())
        self.assertFalse((self.local / 'quality/alerts.json').exists())

    def test_fixed_rotation_overrides_exif_and_does_not_accumulate(self):
        self.cfg['data_source']['orientation'] = {'mode': 'fixed', 'degrees': 180}
        self.save()
        catalog, _ = prepare(self.root)
        file = self.local / 'quality/cache' / catalog['images']['foto-001']['derivative']['file']
        with Image.open(file) as image:
            self.assertGreater(image.getpixel((400, 20))[2], 200)
            self.assertNotIn(274, image.getexif())
        before = file.read_bytes()
        prepare(self.root)
        self.assertEqual(file.read_bytes(), before)
        # EXIF solo también gira exactamente una vez.
        image, _ = evaluate(image_bytes('red', 3))
        self.assertGreater(image.getpixel((400, 20))[2], 200)

    def test_new_catalog_image_preserves_previous_analysis_without_reset(self):
        infer = Mock(return_value=(self.observations, 'synthetic'))
        run(self.fixture, ['foto-001'], self.settings, root=self.root, infer_fn=infer)
        self.fixture['snapshot']['images']['foto-004'] = copy.deepcopy(self.fixture['snapshot']['images']['foto-001'])
        self.fixture['snapshot']['images']['foto-004']['imagen_id'] = 'foto-004'
        (self.directory / 'media/foto-004.jpg').write_bytes(image_bytes('green'))
        self.save()
        run(self.fixture, ['foto-004'], self.settings, root=self.root, infer_fn=infer)
        self.assertEqual(set(read(self.local / 'results.json')['images']), {'foto-001', 'foto-004'})
        snapshot = load_prepared(self.root)
        self.assertIsNotNone(snapshot['images']['foto-001']['observations'])
        self.assertIsNotNone(snapshot['images']['foto-004']['observations'])

    def test_roi_is_informative_and_darkness_remains_full_frame(self):
        self.cfg['quality']['roi_by_camera'] = {'CAM_01': [0, .5, 1, 1]}
        self.save()
        catalog, _ = prepare(self.root)
        q = catalog['images']['foto-001']['quality']
        self.assertEqual(q['roi_metrics']['height'], 300)
        self.assertEqual(q['metrics']['height'], 600)
        self.assertNotEqual(q['metrics']['mean_luminance'], q['roi_metrics']['mean_luminance'])
        self.assertEqual(q['measurement_scope'], 'original_full_before_transform')
        self.assertEqual(q['status'], 'approved')
        self.cfg['quality']['roi_by_camera']['CAM_01'] = [1, 0, 0, 1]
        self.save()
        with self.assertRaisesRegex(RuntimeError, 'ROI'):
            prepare(self.root)

    def test_darkness_alert_review_release_and_invalidation(self):
        prepare(self.root)
        infer = Mock(return_value=(self.observations, 'synthetic'))
        self.assertEqual(run(self.fixture, ['foto-002'], self.settings, root=self.root, infer_fn=infer), 0)
        infer.assert_not_called()
        review('foto-002', 'approved', 'La persona confirma utilidad para esta tarea.', 'Revisora de prueba', self.root)
        self.assertEqual(run(self.fixture, ['foto-002'], self.settings, root=self.root, infer_fn=infer), 1)
        self.assertEqual(infer.call_count, 1)
        self.assertIsNotNone(load_prepared(self.root)['images']['foto-002']['observations'])
        self.assertEqual(prepare(self.root)[0]['images']['foto-002']['quality']['status'], 'approved')
        (self.directory / 'media/foto-002.jpg').write_bytes(image_bytes((1, 1, 1)))
        self.assertIsNone(load_prepared(self.root)['images']['foto-002']['observations'])
        new = prepare(self.root)[0]['images']['foto-002']
        self.assertEqual(new['quality']['status'], 'review')
        self.assertNotIn('review', new)
        with self.assertRaisesRegex(RuntimeError, 'motivo'):
            review('foto-002', 'approved', '', 'Test', self.root)

    def test_corrupt_file_cannot_be_approved_or_sent(self):
        (self.directory / 'media/foto-002.jpg').write_bytes(b'broken')
        catalog, _ = prepare(self.root)
        self.assertIn('read_or_decode_error', catalog['images']['foto-002']['quality']['flags'])
        with self.assertRaisesRegex(RuntimeError, 'leer'):
            review('foto-002', 'approved', 'Prueba', 'Revisora', self.root)

    def test_hour_and_people_are_not_rejection_features(self):
        self.fixture['snapshot']['images']['foto-001']['reference_datetime'] = '2026-04-17T23:00:00'
        self.save()
        catalog, _ = prepare(self.root)
        self.assertEqual(catalog['images']['foto-001']['quality']['status'], 'approved')

    def test_changed_orientation_invalidates_manual_review(self):
        prepare(self.root)
        review('foto-002', 'approved', 'Útil para una tarea específica', 'Revisora', self.root)
        self.cfg['data_source']['orientation'] = {'mode': 'fixed', 'degrees': 180}
        self.save()
        self.assertEqual(load_prepared(self.root)['images']['foto-002']['quality']['flags'], ['preparation_required'])
        self.assertNotIn('review', prepare(self.root)[0]['images']['foto-002'])

    def test_tampered_derivative_is_not_served_and_is_rebuilt(self):
        catalog, _ = prepare(self.root)
        path = self.local / 'quality/cache' / catalog['images']['foto-001']['derivative']['file']
        path.write_bytes(b'tampered')
        self.assertNotEqual(prepared_media('foto-001', self.root), path)
        self.assertEqual(prepare(self.root)[1]['processed'], 1)
        with Image.open(prepared_media('foto-001', self.root)) as image:
            self.assertEqual(image.size, (800, 600))

    def test_http_view_and_summaries_exclude_rejected_evidence(self):
        from backend.server import Handler
        self.fixture['snapshot']['images']['foto-002']['observations'] = copy.deepcopy(self.observations)
        self.save()
        prepare(self.root)
        review('foto-002', 'rejected', 'No distingue la obra.', 'Revisora', self.root)
        with patch('backend.server.ROOT', self.root), patch('pipeline.gemini.infer', side_effect=AssertionError('No usar Gemini')):
            server = HTTPServer(('127.0.0.1', 0), Handler)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                base = f'http://127.0.0.1:{server.server_port}'
                with urllib.request.urlopen(base + '/api/snapshot') as response:
                    snapshot = json.load(response)
                day = snapshot['days']['2026-04-17']
                self.assertEqual(day['counts']['analyzed'], 0)
                self.assertEqual(day['imagenes_visualizador'], [])
                self.assertEqual(snapshot['months']['2026-04']['imagenes_visualizador'], [])
                self.assertIsNone(snapshot['project']['latest_analyzed_day'])
                self.assertEqual(snapshot['project']['status'], 'analysis_pending')
                validate('daily', day)
                validate('monthly', snapshot['months']['2026-04'])
                with urllib.request.urlopen(base + '/media/foto-002') as response:
                    self.assertEqual(response.status, 200)  # disponible para revisión
                with urllib.request.urlopen(base + '/api/range?from=2026-04-17&to=2026-04-18') as response:
                    self.assertNotIn('No usar Gemini', response.read().decode())
            finally:
                server.shutdown()
                worker.join()
                server.server_close()

    def test_opening_prepares_photos_without_gemini_and_reuses_them(self):
        from backend.server import main
        with patch('backend.server.ROOT',self.root),patch('backend.server.STARTUP',{}),patch('backend.server.serve') as serve,patch('sys.argv',['diara','--port','18765']),patch('pipeline.gemini.infer',side_effect=AssertionError('No llamar a Gemini al abrir')):
            main()
            serve.assert_called_once_with(18765,False)
        self.assertTrue((self.root/'data/reporte_limpieza.html').is_file())
        report=(self.root/'data/reporte_limpieza.html').read_text(encoding='utf-8')
        self.assertNotIn('Referencia histórica', report)
        self.assertNotIn('María Aguilar', report)
        self.assertIn('Prueba de encuadre con OpenCV', report)
        self.assertIn('Calidad de la imagen original', report)
        self.assertIn('Ejemplos del proyecto', report)
        self.assertEqual(prepare(self.root)[1]['reused'],3)

    def test_photos_without_observations_enter_gallery_and_alerts_stay_out(self):
        from backend.server import Handler
        prepare(self.root)
        with patch('backend.server.ROOT',self.root),patch('pipeline.gemini.infer',side_effect=AssertionError('No usar Gemini para mostrar fotografías')):
            server=HTTPServer(('127.0.0.1',0),Handler)
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            try:
                base=f'http://127.0.0.1:{server.server_port}'
                with urllib.request.urlopen(base+'/api/snapshot') as response:snapshot=json.load(response)
                self.assertEqual(snapshot['gallery']['days']['2026-04-17'],['foto-001'])
                self.assertEqual(snapshot['gallery']['counts']['ready'],1)
                self.assertEqual(snapshot['gallery']['counts']['review'],1)
                self.assertEqual(snapshot['gallery']['counts']['duplicates'],1)
                self.assertIsNone(snapshot['images']['foto-001']['observations'])
                self.assertEqual(snapshot['days']['2026-04-17']['counts']['analyzed'],0)
                with urllib.request.urlopen(base+'/calidad') as response:
                    self.assertIn('Reporte de limpieza',response.read().decode())
                with urllib.request.urlopen(base+snapshot['images']['foto-001']['media_url']) as response:self.assertEqual(response.status,200)
            finally:
                server.shutdown();worker.join();server.server_close()


if __name__ == '__main__':
    unittest.main()
