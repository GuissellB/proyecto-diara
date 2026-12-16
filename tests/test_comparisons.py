"""Resultados guardados: pareja exacta, aislamiento de proyectos y cero inferencias."""
import copy
import http.client
import json
import shutil
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from backend.comparisons import comparison_result, saved_pairs
from backend.dataset import load_project, project_media
from backend.storage import ROOT


class SavedComparisonTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        shutil.copyfile(ROOT/'config.json',self.root/'config.json')
        self.project='puente-maria-aguilar'
        shutil.copytree(ROOT/'data/entrada'/self.project,self.root/'data/entrada'/self.project)
        self.snapshot=load_project(self.project,self.root)
        self.change,self.unchanged=self.snapshot['comparisons']
        self.a,self.b=self.change['before']['imagen_id'],self.change['after']['imagen_id']

    def test_refreshed_pair_precedes_original_only_when_valid(self):
        from backend.storage import write
        refreshed = copy.deepcopy(self.change)
        refreshed['refresh'] = True
        refreshed['comparison']['summary'] = 'Actualizado'
        path = self.root/'data/comparisons.json'
        write(path, {'comparisons': [refreshed]})
        self.assertEqual(self.result()['summary'], 'Actualizado')
        refreshed['before']['prepared_sha256'] = 'cambio'
        write(path, {'comparisons': [refreshed]})
        self.assertEqual(self.result()['summary'], self.change['comparison']['summary'])

    def test_comparison_reports_local_permission_error_before_sending(self):
        from backend.server import Handler
        with patch('backend.server.snapshot', return_value=self.snapshot), \
             patch('pipeline.process.exclusive_run', side_effect=PermissionError('private/path')), \
             patch('pipeline.period_analysis.Analyzer.send') as send, \
             ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
            try:
                body = json.dumps(dict(project=self.project, before=self.a, after=self.b))
                headers = {'Origin': f'http://127.0.0.1:{server.server_port}', 'Content-Type': 'application/json'}
                conn.request('POST', '/api/comparison', body, headers)
                response = conn.getresponse()
                message = json.loads(response.read())['error']
                self.assertEqual(response.status, 503)
                self.assertIn('permiso', message)
                self.assertNotIn('private/path', message)
                send.assert_not_called()
            finally:
                conn.close()
                server.shutdown()
                thread.join()

    def test_local_project_precedes_sample_and_keeps_its_media_separate(self):
        local = self.root/'data/proyectos'/self.project
        local.mkdir(parents=True)
        shutil.copyfile(self.root/'data/entrada'/self.project/'snapshot.json', local/'snapshot.json')
        self.assertIsNone(project_media(self.project, self.a, self.root))
        self.assertEqual(load_project(self.project,self.root)['gallery']['counts']['ready'],0)
        (local/'media').mkdir()
        name = self.a+'.jpg'
        shutil.copyfile(self.root/'data/entrada'/self.project/'media'/name, local/'media'/name)
        self.assertEqual(project_media(self.project,self.a,self.root),local/'media'/name)
        self.assertEqual(load_project(self.project,self.root)['gallery']['counts']['ready'],1)

    def test_updated_index_does_not_serve_a_photo_now_in_review(self):
        self.assertIsNotNone(project_media(self.project,self.a,self.root))
        path=self.root/'data/entrada'/self.project/'snapshot.json'
        doc=json.loads(path.read_text(encoding='utf8'))
        doc['snapshot']['images'][self.a]['quality']['status']='review'
        path.write_text(json.dumps(doc),encoding='utf8')
        self.assertIsNone(project_media(self.project,self.a,self.root))

    def test_framing_notice_is_scoped_to_pair_and_escapes_model_text(self):
        from backend.comparisons import framing_alerts, framing_notice
        from pipeline.quality_report import framing_section
        for text in ('Diferencia de iluminación', 'Sin cambios de encuadre',
                     'El encuadre no cambia', 'Encuadre fijo', 'Diferencias de color'):
            self.assertIsNone(framing_notice({'limitations':[text]}))
        self.change['comparison']['limitations']=['Diferencia en el encuadre y ángulo de toma <prueba>']
        self.assertEqual(self.result()['framing_notice']['level'],'partial')
        self.change['comparison'].update(comparison_status='insufficient_comparison',
            limitations=['Encuadre completamente distinto que impide comparar <prueba>'])
        self.assertEqual(self.result()['framing_notice']['level'],'insufficient')
        self.assertEqual(len(framing_alerts(self.snapshot,self.root/'data')),1)
        html=framing_section(self.snapshot,self.root)
        self.assertIn('&lt;prueba&gt;',html)
        self.assertNotIn('<prueba>',html)
        self.assertEqual(self.snapshot['images'][self.a]['quality']['status'],'approved')
        self.change['review_status']='rejected'
        self.assertFalse(framing_section(self.snapshot,self.root))

    def test_review_queue_omits_unavailable_media_and_does_not_hide_other_photos(self):
        path=self.root/'data/entrada'/self.project/'snapshot.json'
        doc=json.loads(path.read_text(encoding='utf8'))
        doc['snapshot']['images'][self.a]['quality']['status']='review'
        path.write_text(json.dumps(doc),encoding='utf8')
        result=load_project(self.project,self.root)
        self.assertEqual(result['quality_queues']['images'],[self.a])
        self.assertNotIn('media_url',result['images'][self.a])
        self.assertEqual(result['gallery']['counts']['ready'],3)

    def result(self,snapshot=None,a=None,b=None):
        return comparison_result(snapshot or self.snapshot,a or self.a,b or self.b,self.root/'data')

    def test_exact_pairs_return_original_response_without_editorial_override(self):
        for saved in (self.change,self.unchanged):
            result=self.result(a=saved['before']['imagen_id'],b=saved['after']['imagen_id'])
            raw=''.join(part.get('text','') for part in saved['raw_response']['candidates'][0]['content']['parts'] if not part.get('thought'))
            self.assertEqual(raw,saved['response_text'])
            self.assertEqual(result['comparison'],json.loads(raw))
            self.assertEqual(result['summary'],json.loads(raw)['summary'])
            self.assertEqual(result['provenance']['usage_metadata'],saved['usage_metadata'])
            self.assertEqual(result['provenance']['request_count'],saved['request_count'])
            self.assertEqual(result['provenance']['new_requests'],0)
            self.assertIn('sin edición',result['provenance']['response_origin'])
        self.snapshot['comparisons'][0]['presentation']={'summary':'Un texto editado no debe sustituir el original.'}
        self.assertEqual(self.result()['summary'],self.change['comparison']['summary'])

    def test_pair_picker_only_lists_unique_current_photos_for_this_project(self):
        snapshot = copy.deepcopy(self.snapshot)
        records = snapshot['comparisons']
        records.append(copy.deepcopy(records[0]))
        pairs = saved_pairs(snapshot, self.root/'data')
        self.assertEqual(len(pairs), 2)
        self.assertIn({'before': self.a, 'after': self.b}, pairs)
        records[0]['review_status'] = 'rejected'
        records[1]['project_id'] = 'otro'
        records[2]['after']['source_version'] = 'anterior'
        self.assertEqual(saved_pairs(snapshot, self.root/'data'), [])

    def test_same_day_control_is_not_reported_as_progress(self):
        result=self.result(a=self.unchanged['before']['imagen_id'],b=self.unchanged['after']['imagen_id'])
        self.assertEqual(result['comparison']['comparison_status'],'no_identifiable_construction_change')
        self.assertEqual(result['comparison']['changes'],[])
        self.assertIn('sin identificarse cambios constructivos claros',result['summary'])

    def test_unsaved_pair_remains_pending_without_inventing_a_summary(self):
        result=self.result(a=self.a,b=self.unchanged['after']['imagen_id'])
        self.assertEqual(result['status'],'pending')
        self.assertEqual(result['provenance']['new_requests'],0)
        self.assertNotIn('comparison',result)

    def test_source_or_prepared_version_changes_invalidate_saved_result(self):
        for field in ('prepared_sha256','source_version','reference_datetime'):
            snapshot=copy.deepcopy(self.snapshot)
            snapshot['images'][self.a][field]=('2025-10-21T10:03:06' if field=='reference_datetime' else 'changed')
            self.assertEqual(self.result(snapshot)['status'],'pending')

    def test_cross_project_result_is_never_reused(self):
        snapshot=copy.deepcopy(self.snapshot);snapshot['project']['proyecto_id']='otro-proyecto'
        self.assertEqual(self.result(snapshot)['status'],'pending')

    def test_reverse_identical_or_blocked_images_are_rejected(self):
        for a,b in ((self.b,self.a),(self.a,self.a),('missing',self.b)):
            with self.assertRaises(ValueError):self.result(a=a,b=b)
        snapshot=copy.deepcopy(self.snapshot)
        snapshot['gallery']['days'][snapshot['images'][self.a]['reference_date']]=[]
        with self.assertRaises(ValueError):self.result(snapshot)

    def test_tampered_project_media_is_not_served_or_compared(self):
        file=self.root/'data/entrada'/self.project/'media'/(self.a+'.jpg')
        file.write_bytes(b'invalid replacement')
        self.assertIsNone(project_media(self.project,self.a,self.root))
        snapshot=load_project(self.project,self.root)
        self.assertEqual(snapshot['gallery']['counts']['ready'],3)
        with self.assertRaises(ValueError):self.result(snapshot)
        with self.assertRaises(ValueError):load_project('../limoncito',self.root)

    def test_presentation_starts_at_catalog_without_sync(self):
        from backend import server
        with patch('sys.argv', ['server','--presentation','--port','0','--open-browser']), \
             patch.object(server,'prepare_on_open') as prepare, \
             patch.object(server,'snapshot',return_value=self.snapshot) as load, \
             patch.object(server,'serve') as serve:
            server.main()
            prepare.assert_not_called()
            self.assertEqual([c.kwargs['project'] for c in load.call_args_list],[None,self.project])
            serve.assert_called_once_with(0,True,'projects.html')

    def test_http_navigation_reads_saved_results_without_drive_or_gemini(self):
        from backend.server import Handler
        with patch('backend.server.ROOT',self.root),patch('backend.server.DATA',self.root/'data'),patch('pipeline.gemini.infer',side_effect=AssertionError('No inference')),patch('pipeline.drive.Drive',side_effect=AssertionError('No Drive')):
            server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                conn.request('GET','/api/snapshot?project='+self.project)
                response=conn.getresponse();snapshot=json.loads(response.read())
                self.assertEqual(response.status,200)
                self.assertEqual(snapshot['project']['proyecto_id'],self.project)
                self.assertEqual(snapshot['gallery']['counts']['ready'],4)
                self.assertIn({'before': self.a, 'after': self.b}, snapshot['saved_pairs'])
                conn.request('GET','/api/comparison?project='+self.project+'&before='+self.a+'&after='+self.b)
                response=conn.getresponse();result=json.loads(response.read())
                self.assertEqual(response.status,200);self.assertEqual(result['status'],'available')
                conn.request('GET',snapshot['images'][self.a]['media_url'])
                response=conn.getresponse();self.assertTrue(response.read().startswith(b'\xff\xd8'));self.assertEqual(response.status,200)
                conn.close()
            finally:
                server.shutdown();thread.join();server.server_close()


if __name__=='__main__':unittest.main()
