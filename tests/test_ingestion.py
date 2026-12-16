"""Recepción incremental, selección y recuperación sin conexión a Google."""
import copy
import hashlib
import io
import tempfile
import unittest
import json
import threading
import shutil
import urllib.request
from http.server import HTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
from backend.storage import ROOT, config, read, write, validate
from pipeline.ingestion import sync_drive
from pipeline.process import exclusive_run
from pipeline.quality import review, review_queues


def photo(color):
    image=Image.new('RGB',(80,60),color)
    buf=io.BytesIO()
    image.save(buf,'PNG')
    return buf.getvalue()


class MemoryDrive:
    def __init__(self):
        self.meta={}
        self.bytes={}
        self.downloads=[]
        self.fail_folder=None
        self.fail_content=set()
        self.listings=0

    def add(self,image_id,hour,color='red',folder='day',name=None):
        content=photo(color)
        self.bytes[image_id]=content
        self.meta[image_id]={'id':image_id,'name':name or f'IMG_CAM_01_20260417_{hour:02}0000.png',
                             'mimeType':'image/png','parents':[folder],'version':'1',
                             'modifiedTime':'2026-04-17T00:00:00Z','size':str(len(content)),
                             'md5Checksum':hashlib.md5(content).hexdigest()}

    def children(self,folder):
        self.listings+=1
        if folder==self.fail_folder:
            raise PermissionError('synthetic access failure')
        if folder=='root':
            return [{'id':'day','name':'2026-04-17','mimeType':'application/vnd.google-apps.folder'}]+[copy.deepcopy(m) for m in self.meta.values() if m['parents']==['root']]
        return [copy.deepcopy(m) for m in self.meta.values() if m['parents']==[folder]]

    def metadata(self,image_id):
        return copy.deepcopy(self.meta[image_id])

    def content(self,image_id):
        self.downloads.append(image_id)
        if image_id in self.fail_content:
            raise OSError('synthetic read failure')
        return self.bytes[image_id]


class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.data=self.root/'data'
        self.data.mkdir()
        self.patches=[patch('pipeline.'+name+'.DATA',self.data) for name in ('inventory','quality','ingestion')]
        for p in self.patches:p.start()
        self.no_gemini=patch('pipeline.gemini.infer',side_effect=AssertionError('No usar Gemini en calidad'))
        self.mock_gemini=self.no_gemini.start()
        self.cfg=config()
        self.cfg.update(drive_folder_id='root',months=['2026-04'])
        self.cfg['ingestion']={'months':[],'photos_per_day':3,'max_images_per_run':50}
        write(self.root/'config.json',self.cfg)
        self.drive=MemoryDrive()

    def tearDown(self):
        self.mock_gemini.assert_not_called()
        self.no_gemini.stop()
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()

    def manifest(self):
        return read(self.data/'manifest.json')

    def row(self,image_id):
        return next(r for r in self.manifest()['images'] if r['drive_file_id']==image_id)

    def test_four_photos_by_position_after_quality_even_when_intervals_vary(self):
        self.cfg['ingestion']['photos_per_day'] = 4
        hours = [6, 7, 8, 9, 10, 11, 18, 21]
        for i, hour in enumerate(hours):
            self.drive.add(str(i), hour, (140, 100, 10 * i))
        self.drive.add('duplicate', 22, (140, 100, 0))
        self.drive.add('dark', 23, 'black')
        stats = sync_drive(self.drive, self.cfg)['counts']
        self.assertEqual(stats['quality_current'], 10)
        self.assertEqual(stats['duplicates'], 1)
        self.assertEqual(stats['quality_review'], 1)
        selected = read(self.data/'temporal-selection.json')['days'][0]['selected_ids']
        self.assertEqual(selected, ['drive_0', 'drive_2', 'drive_5', 'drive_7'])

    def test_new_images_are_prepared_before_sampling_and_repeated_run_reuses(self):
        for i,color in enumerate(['red','green','blue','yellow','purple'],1):
            self.drive.add(str(i),i*4,color)
        first=sync_drive(self.drive,self.cfg)
        self.assertEqual(first['quality_run']['downloads'],5)
        self.assertEqual(first['counts']['quality_current'],5)
        self.assertEqual(first['counts']['selected'],3)
        selected=read(self.data/'temporal-selection.json')
        self.assertEqual(selected['days'][0]['selected_ids'],['drive_1','drive_3','drive_5'])
        self.assertIsNone(selected['days'][0]['missing_expected_images'])
        self.assertTrue(selected['provisional'])
        version=selected['selection_version']
        self.assertEqual(sync_drive(self.drive,self.cfg)['quality_run']['downloads'],0)
        self.assertEqual(read(self.data/'temporal-selection.json')['selection_version'],version)
        self.drive.add('6',23,'orange')
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['quality_run']['downloads'],1)
        self.assertEqual(self.drive.downloads,['1','2','3','4','5','6'])
        self.assertTrue((self.data/'history/events.jsonl').read_text(encoding='utf-8'))
        for row in self.manifest()['images']:validate('image_asset',row)

    def test_darkness_review_persists_and_source_change_reopens_it(self):
        self.drive.add('1',23,'black')
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['quality']['status'],'review')
        self.assertEqual(len(review_queues(self.manifest())['images']),1)
        manifest=self.manifest()
        review(manifest,'drive_1','approved','Útil para una tarea específica',reviewer='Revisora',cfg=self.cfg)
        self.assertTrue(self.row('1')['selected'])
        self.assertEqual(self.row('1')['privacy_status'],'not_reviewed')
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['quality']['status'],'approved')
        self.assertEqual(len(self.drive.downloads),1)
        self.drive.meta['1']['version']='2'
        self.drive.bytes['1']=photo((1,1,1))
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['quality']['status'],'review')
        self.assertNotIn('review',self.row('1'))
        self.assertTrue((self.data/'history/events.jsonl').read_text(encoding='utf-8'))

    def test_preparation_limit_resumes_without_downloading_previous_images(self):
        for i in range(1,6):self.drive.add(str(i),i,'red')
        self.assertEqual(sync_drive(self.drive,self.cfg,max_images=2)['status'],'partial')
        self.assertEqual(len(self.drive.downloads),2)
        sync_drive(self.drive,self.cfg,max_images=2)
        self.assertEqual(len(self.drive.downloads),4)
        final=sync_drive(self.drive,self.cfg,max_images=2)
        self.assertEqual(len(self.drive.downloads),5)
        self.assertEqual(final['status'],'complete')

    def test_incomplete_inventory_retains_history_and_recovers(self):
        self.drive.add('1',10,'red')
        self.drive.add('2',12,'blue',folder='root')
        sync_drive(self.drive,self.cfg)
        self.drive.fail_folder='day'
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['status'],'inventory_incomplete')
        self.assertEqual(len(self.manifest()['images']),2)
        self.assertEqual(self.row('1')['source_status'],'unconfirmed')
        self.assertFalse(self.row('1')['selected'])
        self.drive.fail_folder=None
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['source_status'],'present')
        self.assertEqual(len(self.drive.downloads),2)

    def test_missing_file_is_retained_without_claiming_deletion_or_inactivity(self):
        self.drive.add('1',10)
        sync_drive(self.drive,self.cfg)
        del self.drive.meta['1']
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['source_status'],'not_observed')
        self.assertFalse(self.row('1')['selected'])
        self.assertTrue(list((self.data/'originals').glob('*.bin')))

    def test_missing_derivative_is_restored_locally_without_losing_review(self):
        self.drive.add('1',23,'black')
        sync_drive(self.drive,self.cfg)
        review(self.manifest(),'drive_1','approved','Útil',reviewer='Revisora',cfg=self.cfg)
        row=self.row('1')
        (self.data/'cache'/row['derivative']['file']).unlink()
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['quality']['status'],'approved')
        self.assertTrue((self.data/'cache'/self.row('1')['derivative']['file']).is_file())
        self.assertEqual(len(self.drive.downloads),1)

    def test_unreadable_source_is_saved_once_and_requires_review(self):
        self.drive.add('1',10)
        self.drive.bytes['1']=b'not an image'
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['processing']['status'],'invalid_file')
        sync_drive(self.drive,self.cfg)
        self.assertEqual(len(self.drive.downloads),1)
        self.assertEqual(len(review_queues(self.manifest())['images']),1)
        with self.assertRaises(ValueError):review(self.manifest(),'drive_1','approved','No se puede aprobar',cfg=self.cfg)

    def test_empty_file_has_no_preview_and_points_to_parent_folder_for_recovery(self):
        from backend.server import snapshot
        self.drive.add('1',10)
        self.drive.bytes['1']=b''
        self.drive.meta['1'].update(size='0',md5Checksum=hashlib.md5(b'').hexdigest())
        sync_drive(self.drive,self.cfg)
        with patch('backend.server.ROOT',self.root),patch('backend.server.DATA',self.data),patch('pipeline.analysis.DATA',self.data),patch('backend.server.config',return_value=self.cfg):
            value=snapshot(drive=True)
        image=value['images']['drive_1']
        self.assertIsNone(image['media_url'])
        self.assertEqual(image['source_file']['size_bytes'],0)
        self.assertEqual(image['source_file']['folder_url'],'https://drive.google.com/drive/folders/day')
        self.assertNotIn('drive_1',[key for ids in value['gallery']['days'].values() for key in ids])
        self.assertEqual(sync_drive(self.drive,self.cfg)['quality_run']['downloads'],0)

    def test_source_access_error_is_not_a_manual_photo_quality_alert(self):
        self.drive.add('1',10)
        self.drive.fail_content={'1'}
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['status'],'partial')
        self.assertEqual(review_queues(self.manifest())['images'],[])
        self.assertEqual(len(review_queues(self.manifest())['source_errors']),1)
        self.drive.fail_content=set()
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.row('1')['quality']['status'],'approved')

    def test_interruption_keeps_completed_photo_and_releases_lock(self):
        self.drive.add('1',10,'red')
        self.drive.add('2',11,'blue')
        def interrupt(row,stats):
            if stats['processed']==1:raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):sync_drive(self.drive,self.cfg,progress=interrupt)
        self.assertEqual(read(self.data/'ingestion-report.json')['status'],'interrupted')
        self.assertFalse((self.data/'drive-job/running.lock').exists())
        sync_drive(self.drive,self.cfg)
        self.assertEqual(self.drive.downloads,['1','2'])

    def test_parallel_run_does_not_touch_drive(self):
        with exclusive_run(self.data/'drive-job'):
            with self.assertRaisesRegex(RuntimeError,'Ya hay'):sync_drive(self.drive,self.cfg)
        self.assertEqual(self.drive.listings,0)

    def test_compact_bridge_names_and_night_are_kept_with_unknown_camera(self):
        self.drive.add('1',23,'red',folder='root',name='20251006-230504.jpg')
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['counts']['selected'],1)
        row=self.row('1')
        self.assertIsNone(row['camera_id'])
        self.assertEqual(row['reference_date'],'2025-10-06')
        self.assertTrue(read(self.data/'temporal-selection.json')['days'][0]['camera_identity_unconfirmed'])

    def test_inventory_only_never_downloads_and_scope_cannot_silently_change(self):
        self.drive.add('1',10)
        sync_drive(self.drive,self.cfg,inventory_only=True)
        self.assertEqual(self.drive.downloads,[])
        other=copy.deepcopy(self.cfg)
        other['drive_folder_id']='another-source'
        before=(self.data/'ingestion-report.json').read_bytes()
        with self.assertRaisesRegex(RuntimeError,'otra fuente'):sync_drive(self.drive,other)
        self.assertEqual((self.data/'ingestion-report.json').read_bytes(),before)

    def test_drive_review_api_keeps_prepared_application_and_serves_local_images(self):
        from backend.server import Handler
        # La comprobación usa su propia muestra, aunque el equipo real ya esté conectado.
        self.cfg['data_source']['type']='prepared'
        write(self.root/'config.json',self.cfg)
        shutil.copytree(ROOT/'data/entrada',self.data/'entrada')
        self.drive.add('1',10,'black')
        self.drive.add('2',11,'red')
        sync_drive(self.drive,self.cfg)
        with patch('backend.server.ROOT',self.root),patch('backend.server.DATA',self.data),patch('pipeline.aggregate.DATA',self.data),patch('pipeline.analysis.DATA',self.data),patch('backend.server.config',return_value=self.cfg):
            server=HTTPServer(('127.0.0.1',0),Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                base=f'http://127.0.0.1:{server.server_port}'
                with urllib.request.urlopen(base+'/api/snapshot') as response:prepared=json.load(response)
                self.assertEqual(len(prepared['images']),len(read(self.data/'entrada/snapshot.json')['snapshot']['images']))
                with urllib.request.urlopen(base+'/api/snapshot?source=drive&preview=1') as response:drive=json.load(response)
                self.assertEqual(set(drive['images']),{'drive_1','drive_2'})
                url=drive['images']['drive_1']['media_url']
                self.assertEqual(url,'/media/drive/drive_1')
                with urllib.request.urlopen(base+url) as response:self.assertEqual(response.status,200)
                self.assertEqual(len(self.drive.downloads),2)
            finally:
                server.shutdown();thread.join();server.server_close()

    def test_cache_eviction_does_not_starve_backlog_or_redownload_evaluated_photos(self):
        self.cfg['cache_max_mb']=0
        for i,color in enumerate(['red','green','blue','yellow','purple'],1):self.drive.add(str(i),i,color)
        sync_drive(self.drive,self.cfg,max_images=3)
        sync_drive(self.drive,self.cfg,max_images=3)
        self.assertEqual(len(self.drive.downloads),5)
        sync_drive(self.drive,self.cfg,max_images=3)
        self.assertEqual(len(self.drive.downloads),5)
        for row in self.manifest()['images']:
            if row['selected']:self.assertTrue((self.data/'cache'/row['derivative']['file']).is_file())

    def test_measurement_configuration_change_uses_existing_originals(self):
        self.drive.add('1',10)
        sync_drive(self.drive,self.cfg)
        self.cfg['quality']['roi_by_camera']={'CAM_01':[0,.5,1,1]}
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['quality_run']['processed'],1)
        self.assertEqual(result['quality_run']['downloads'],0)
        self.assertEqual(self.row('1')['quality']['roi_metrics']['height'],30)

    def test_drive_review_command_does_not_switch_prepared_source_or_change_privacy(self):
        from pipeline.preparation_cli import main
        self.drive.add('1',10,'black')
        sync_drive(self.drive,self.cfg)
        with patch('pipeline.preparation_cli.ROOT',self.root),patch('pipeline.drive.Drive',side_effect=AssertionError('No consultar Drive al guardar revisión')):
            main(['quality-review','drive_1','approved','--drive','--reason','Útil para la tarea','--reviewer','Revisora'])
        self.assertEqual(self.row('1')['review']['reviewer'],'Revisora')
        self.assertEqual(self.row('1')['privacy_status'],'not_reviewed')
        self.assertTrue(self.row('1')['selected'])
        self.assertEqual(read(self.root/'config.json')['data_source'],self.cfg['data_source'])

    def test_period_limits_preparation_and_can_expand_without_repeating(self):
        self.cfg['ingestion']['months']=['2026-04']
        self.drive.add('1',10,'red')
        self.drive.add('2',10,'blue',folder='root',name='20251006-100000.png')
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['counts']['observed'],2)
        self.assertEqual(result['counts']['quality_current'],1)
        self.assertEqual(result['counts']['in_scope'],1)
        self.assertEqual(result['counts']['outside_period'],1)
        self.assertEqual(result['counts']['selected'],1)
        self.assertEqual(len(self.drive.downloads),1)
        self.cfg['ingestion']['months']=[]
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['counts']['quality_current'],2)
        self.assertEqual(len(self.drive.downloads),2)
        self.assertEqual(result['quality_run']['reused'],1)

    def test_complete_run_advances_through_batches_without_restarting(self):
        for i in range(1,6):self.drive.add(str(i),i,'red')
        result=sync_drive(self.drive,self.cfg,max_images=2,complete=True)
        self.assertEqual(result['status'],'complete')
        self.assertEqual(result['quality_run']['processed'],5)
        self.assertEqual(result['quality_run']['batches'],3)
        self.assertEqual(self.drive.downloads,['1','2','3','4','5'])
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['quality_run']['downloads'],0)
        self.assertEqual(result['quality_run']['reused'],5)

    def test_failed_photo_is_attempted_once_and_does_not_starve_other_batches(self):
        for i in range(1,6):self.drive.add(str(i),i,'red')
        self.drive.fail_content={'1'}
        result=sync_drive(self.drive,self.cfg,max_images=2,complete=True)
        self.assertEqual(result['status'],'partial')
        self.assertEqual(result['counts']['quality_pending'],1)
        self.assertEqual(result['quality_run']['source_errors'],1)
        self.assertEqual(self.drive.downloads,['1','2','3','4','5'])
        self.drive.fail_content=set()
        result=sync_drive(self.drive,self.cfg)
        self.assertEqual(result['status'],'complete')
        self.assertEqual(self.drive.downloads,['1','2','3','4','5','1'])

    def test_invalid_period_is_rejected_before_connecting_to_drive(self):
        self.cfg['ingestion']['months']=['2026-13']
        with self.assertRaisesRegex(RuntimeError,'meses'):
            sync_drive(self.drive,self.cfg)
        self.assertEqual(self.drive.listings,0)

    def test_reconnect_reuses_google_application_when_old_authorization_is_invalid(self):
        from pipeline.drive import Drive
        from google.auth.exceptions import RefreshError
        secret=self.root/'.secrets'
        secret.mkdir()
        (secret/'token.json').write_text('{}')
        (secret/'credentials.json').write_text('{}')
        old=Mock(expired=True,refresh_token='synthetic')
        old.refresh.side_effect=RefreshError('synthetic invalid grant')
        new=Mock(valid=True)
        new.to_json.return_value='{"synthetic_new_authorization":true}'
        flow=Mock()
        flow.run_local_server.return_value=new
        with patch('pipeline.drive.ROOT',self.root),patch('google.oauth2.credentials.Credentials.from_authorized_user_file',return_value=old),patch('google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file',return_value=flow) as application,patch('googleapiclient.discovery.build'):
            Drive(authenticate=True,open_browser=False)
        self.assertEqual(application.call_args.args[0],str(secret/'credentials.json'))
        self.assertTrue(read(secret/'token.json')['synthetic_new_authorization'])

    def test_invalid_authorization_without_manual_connection_keeps_old_token(self):
        from pipeline.drive import Drive
        from google.auth.exceptions import RefreshError
        secret=self.root/'.secrets'
        secret.mkdir()
        (secret/'token.json').write_text('{}')
        old=Mock(expired=True,refresh_token='synthetic')
        old.refresh.side_effect=RefreshError('synthetic invalid grant')
        with patch('pipeline.drive.ROOT',self.root),patch('google.oauth2.credentials.Credentials.from_authorized_user_file',return_value=old),patch('google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file') as application:
            with self.assertRaisesRegex(RuntimeError,'CONECTAR_DRIVE'):
                Drive()
            application.assert_not_called()
        self.assertEqual((secret/'token.json').read_text(),'{}')
