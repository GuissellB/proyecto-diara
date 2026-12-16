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
from unittest.mock import patch

from backend.storage import ROOT, digest, now, read, validate, write
from pipeline.process import exclusive_run, run, selection
from pipeline.results import apply_results
from backend.dataset import prepared_paths


class ProcessingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.local = None
        self.fixture = read(ROOT / 'data/entrada/snapshot.json')
        for name in ('config.json', 'prompts/actual.txt', 'schemas/observations.json', 'data/entrada/snapshot.json',
                     'data/entrada/media/foto-001.jpg', 'data/entrada/media/foto-002.jpg', 'data/entrada/media/foto-008.jpg'):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        _, self.local = prepared_paths(self.root)
        (self.root / '.secrets').mkdir()
        self.key = 'SYNTHETIC_TEST_KEY'
        (self.root / '.secrets/gemini_api_key.txt').write_text(self.key, encoding='utf-8')
        self.settings = {'project_id': 'synthetic-project', 'model': 'gemini-2.5-flash-lite',
                         'confirmed_at': now(), 'key_fingerprint': hashlib.sha256(self.key.encode()).hexdigest()}
        self.observations = copy.deepcopy(self.fixture['snapshot']['images']['foto-001']['observations'])
        self.observations.update(description='Respuesta sintética para verificar la integración.', people_visible=123)

    def tearDown(self):
        self.temp.cleanup()

    def fake(self, *args, **kwargs):
        return copy.deepcopy(self.observations), 'synthetic-model-version'

    def execute(self, ids=None, infer_fn=None):
        return run(self.fixture, ids or ['foto-001'], self.settings, root=self.root, local=self.local,
                   infer_fn=self.fake if infer_fn is None else infer_fn)

    def test_selection_day_includes_multiple_photos_and_default_is_one(self):
        snapshot = self.fixture['snapshot']
        self.assertEqual(len(selection(snapshot)), 1)
        self.assertIn(selection(snapshot)[0], snapshot['images'])
        daily=selection(snapshot, day='2026-04-17')
        self.assertTrue({'foto-001','foto-002','foto-003','foto-004'}.issubset(daily))
        self.assertEqual(set(daily),{key for key,row in snapshot['images'].items() if row['reference_date']=='2026-04-17'})
        self.assertEqual(len(selection(snapshot, all_images=True)), len(snapshot['images']))
        with self.assertRaises(RuntimeError): selection(snapshot, image='../invalid')
        with self.assertRaises(RuntimeError): selection(snapshot, day='2000-01-01')
        with self.assertRaisesRegex(RuntimeError, 'no contiene'): selection({'images': {}})

    def test_valid_response_updates_photo_day_month_ranges_and_pending_state(self):
        before = digest(self.fixture)
        self.execute()
        result = apply_results(self.fixture, read(self.local / 'results.json'))
        snapshot = result['snapshot']
        image = snapshot['images']['foto-001']
        self.assertEqual(image['observations']['people_visible'], 123)
        self.assertEqual(image['analysis_review']['status'], 'pending')
        self.assertEqual(snapshot['days']['2026-04-17']['metrics']['people_per_capture_range'][1], 123)
        self.assertIn('123', snapshot['months']['2026-04']['summary'])
        self.assertEqual(snapshot['prompt_experiment']['updated_images'], 1)
        from backend.periods import range_result
        self.assertIn('123', range_result(snapshot, '2026-04-17', '2026-04-30')['summary'])
        for day in snapshot['days'].values(): validate('daily', day)
        for month in snapshot['months'].values(): validate('monthly', month)
        self.assertEqual(digest(self.fixture), before)
        self.assertEqual(digest(read(self.root / 'data/entrada/snapshot.json')), before)

    def test_previously_unanalyzed_photo_enters_view_and_counts(self):
        self.assertIsNone(self.fixture['snapshot']['images']['foto-008']['observations'])
        self.execute(['foto-008'])
        snapshot = apply_results(self.fixture, read(self.local / 'results.json'))['snapshot']
        day = snapshot['days']['2026-04-23']
        self.assertEqual(day['counts']['analyzed'], 4)
        self.assertEqual(day['counts']['omitted'], day['counts']['inventoried'] - 4)
        self.assertIn('foto-008', day['imagenes_visualizador'])
        project_day = next(d for d in snapshot['project']['days'] if d['date'] == day['date'])
        self.assertEqual(project_day['counts']['analyzed'], 4)

    def test_invalid_response_keeps_last_valid_result(self):
        self.execute()
        before = (self.local / 'results.json').read_bytes()
        with self.assertRaisesRegex(RuntimeError, 'esquema'):
            self.execute(infer_fn=lambda *a, **k: ({'description': 'incomplete'}, 'test'))
        self.assertEqual((self.local / 'results.json').read_bytes(), before)
        self.assertFalse((self.local / 'running.lock').exists())
        self.assertTrue(list((self.local / 'history').glob('*/errors/foto-001.json')))

    def test_partial_batch_preserves_success_and_stops_on_failure(self):
        def infer(row, *args, **kwargs):
            if row['imagen_id'] == 'foto-002': raise RuntimeError('synthetic failure')
            return self.fake()
        with self.assertRaisesRegex(RuntimeError, 'synthetic failure'):
            self.execute(['foto-001', 'foto-002'], infer)
        self.assertEqual(set(read(self.local / 'results.json')['images']), {'foto-001'})

    def test_same_prompt_reuses_api_response_changed_prompt_sends_again(self):
        response = {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [
            {'text': json.dumps(self.observations)}]}}], 'modelVersion': 'synthetic-model',
            'usageMetadata': {'totalTokenCount': 10}}
        def reply(request, timeout):
            self.assertNotIn(self.key, request.full_url)
            self.assertEqual(request.get_header('X-goog-api-key'), self.key)
            return io.BytesIO(json.dumps(response).encode())
        from pipeline.gemini import infer
        with patch('pipeline.gemini.urllib.request.urlopen', side_effect=reply) as api:
            self.execute(infer_fn=infer)
            self.execute(infer_fn=infer)
            self.assertEqual(api.call_count, 1)
            prompt = self.root / 'prompts/actual.txt'
            prompt.write_text(prompt.read_text(encoding='utf-8') + '\nInstrucción sintética adicional.', encoding='utf-8')
            self.execute(infer_fn=infer)
            self.assertEqual(api.call_count, 2)
        self.assertEqual(len(list((self.local / 'history').glob('*/prompt.txt'))), 2)

    def test_changed_key_or_expired_confirmation_blocks_before_api(self):
        self.settings['key_fingerprint'] = 'incorrect'
        with self.assertRaisesRegex(RuntimeError, 'clave cambió'): self.execute()
        self.settings['confirmed_at'] = '2000-01-01T00:00:00+00:00'
        with self.assertRaisesRegex(RuntimeError, 'expiró'): self.execute()
        self.assertFalse((self.local / 'results.json').exists())

    def test_changed_base_fixture_requires_reset_and_run_lock_is_exclusive(self):
        self.execute()
        self.fixture['snapshot']['project']['nombre'] = 'Changed fixture'
        with self.assertRaises(RuntimeError): self.execute()
        self.fixture = read(ROOT / 'data/entrada/snapshot.json')
        with exclusive_run(self.local):
            with self.assertRaisesRegex(RuntimeError, 'Ya hay'): self.execute()

    def test_running_server_reads_updated_results_without_restart(self):
        from backend.server import Handler
        from pipeline.preparation import prepare
        prepare(self.root)
        with patch('backend.server.ROOT', self.root):
            server = HTTPServer(('127.0.0.1', 0), Handler)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                url = f'http://127.0.0.1:{server.server_port}/api/snapshot'
                with urllib.request.urlopen(url, timeout=5) as response: initial = json.load(response)
                self.assertNotEqual(initial['images']['foto-001']['observations']['description'], self.observations['description'])
                self.execute()
                with urllib.request.urlopen(url, timeout=5) as response: updated = json.load(response)
                self.assertEqual(updated['images']['foto-001']['observations']['description'], self.observations['description'])
                self.assertEqual(updated['days']['2026-04-17']['metrics']['people_per_capture_range'][1], 123)
                with urllib.request.urlopen(url.replace('/api/snapshot', '/api/range?from=2026-04-17&to=2026-04-18'), timeout=5) as response:
                    interval = json.load(response)
                self.assertIn('123', interval['summary'])
                from pipeline.process import main
                with patch('pipeline.process.ROOT', self.root):
                    main(['--reset'])
                with urllib.request.urlopen(url, timeout=5) as response: restored = json.load(response)
                self.assertEqual(restored, initial)
                self.assertTrue(list((self.local / 'history').glob('reset-*.json')))
            finally:
                server.shutdown(); worker.join(); server.server_close()

    def test_configured_input_changes_images_without_another_server_and_isolates_results(self):
        from backend.server import Handler
        self.execute()
        first_results = self.local
        config = read(self.root / 'config.json')
        other = json.loads(json.dumps(self.fixture).replace('foto-001', 'cam-b-001'))
        other['snapshot']['project']['nombre'] = 'Segundo conjunto preparado'
        write(self.root / 'data/otra_entrada/snapshot.json', other)
        media = self.root / 'data/otra_entrada/media'
        media.mkdir()
        image_bytes = (self.root / 'data/entrada/media/foto-001.jpg').read_bytes() + b'SYNTHETIC_INPUT_MARKER'
        (media / 'cam-b-001.jpg').write_bytes(image_bytes)
        with patch('backend.server.ROOT', self.root):
            server = HTTPServer(('127.0.0.1', 0), Handler)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                base = f'http://127.0.0.1:{server.server_port}'
                config['data_source']['path'] = 'data/otra_entrada'
                write(self.root / 'config.json', config)
                with urllib.request.urlopen(base + '/api/snapshot', timeout=5) as response: snapshot = json.load(response)
                self.assertEqual(snapshot['project']['nombre'], 'Segundo conjunto preparado')
                self.assertNotIn('foto-001', snapshot['images'])
                with urllib.request.urlopen(base + '/media/cam-b-001', timeout=5) as response:
                    self.assertEqual(response.read(), image_bytes)
                _, second_results = prepared_paths(self.root)
                self.assertNotEqual(first_results, second_results)
                run(other, ['cam-b-001'], self.settings, root=self.root, infer_fn=self.fake)
                self.assertEqual(set(read(second_results / 'results.json')['images']), {'cam-b-001'})
                self.assertEqual(set(read(first_results / 'results.json')['images']), {'foto-001'})
                config['data_source']['path'] = 'data/entrada'
                write(self.root / 'config.json', config)
                with urllib.request.urlopen(base + '/api/snapshot', timeout=5) as response: original = json.load(response)
                self.assertEqual(original['images']['foto-001']['observations']['description'], self.observations['description'])
            finally:
                server.shutdown(); worker.join(); server.server_close()

    def test_prepared_media_does_not_expose_paths_outside_input(self):
        from backend.dataset import prepared_media
        for image_id in ('../secret', '..', '/foto-001', 'foto-001.jpg', 'unknown'):
            self.assertIsNone(prepared_media(image_id, self.root))
        self.assertEqual(prepared_media('foto-001', self.root), self.root / 'data/entrada/media/foto-001.jpg')

    def test_pipeline_source_uses_the_same_analyze_entry(self):
        from pipeline.process import main
        config = read(self.root / 'config.json')
        config['data_source'] = {'type': 'pipeline'}
        write(self.root / 'config.json', config)
        manifest = {'images': []}
        write(self.root / 'data/manifest.json', manifest)
        with patch('pipeline.process.ROOT', self.root), patch('pipeline.analysis.analyze', return_value=1) as analyze:
            main(['--limit', '1'])
            analyze.assert_called_once_with(manifest, config, 1)
            with self.assertRaises(RuntimeError): main(['--all'])


if __name__ == '__main__':
    unittest.main()
