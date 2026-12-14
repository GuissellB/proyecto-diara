"""Fixtures sintéticas aisladas, nunca resultados reales de Limoncito."""
import copy
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pipeline.inventory import dates, source_version, sample, inventory
from backend.storage import config, read, write, validate, envelope
from pipeline.quality import inspect_bytes, quality, review
from pipeline.analysis import analyze, analysis_key
from pipeline.aggregate import build

class FixtureDrive:
    def __init__(self):
        image=Image.new('RGB',(800,600),'white'); b=io.BytesIO();image.save(b,'JPEG');self.bytes=b.getvalue()
        self.calls=0
        self.meta={str(i):{'id':str(i),'name':f'IMG_CAM_01_20260417_12000{i}.jpg','mimeType':'image/jpeg','parents':['day'],'version':'1','modifiedTime':'2026-04-17T18:00:00Z','size':str(len(self.bytes))} for i in [1,2]}
    def children(self,folder):
        if folder=='root':return [{'id':'day','name':'2026-04-17','mimeType':'application/vnd.google-apps.folder'},{'id':'excluded','name':'imagenes_tratadas','mimeType':'application/vnd.google-apps.folder'}]
        if folder=='excluded':raise AssertionError('Excluded folder was read')
        return list(self.meta.values())
    def metadata(self,image_id):return self.meta[image_id]
    def content(self,image_id):self.calls+=1;return self.bytes

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=Path(self.tmp.name)
        self.patches=[patch('pipeline.'+m+'.DATA',self.data) for m in ['inventory','quality','analysis','aggregate']]
        for p in self.patches:p.start()
        self.cfg=config();self.cfg['drive_folder_id']='root'
        self.cfg['model']={'adapter':'disabled','name':None,'version':None,'agreed':False,'external_send_authorized':False}
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    def test_dates(self):
        value=dates('IMG_CAM_01_20260702_144330.jpg','/2026-07-02');self.assertEqual(value['reference_datetime'],'2026-07-02T14:43:30');self.assertIsNone(value['timezone']);self.assertIsNone(value['captured_at'])
        self.assertIn('date_discrepancy',dates('IMG_CAM_01_20260702_144330.jpg','/2026-07-01')['date_flags'])
        self.assertIn('invalid_filename_date',dates('IMG_CAM_01_20260230_144330.jpg','/2026-02-30')['date_flags'])
        bridge=dates('20251006-230504.jpg','/20251006')
        self.assertEqual(bridge['reference_datetime'],'2025-10-06T23:05:04')
        self.assertIsNone(bridge['camera_id'])
    def fixture(self):
        drive=FixtureDrive();manifest=inventory(drive,self.cfg)
        for row in manifest['images']:row['selected']=True
        return drive,manifest
    def test_inventory_quality_duplicates_cache_and_source_change(self):
        drive,manifest=self.fixture();self.assertTrue(manifest['inventory_complete']);self.assertEqual(len(manifest['excluded_folders']),1)
        self.assertIsNone(manifest['images'][0]['sha256']);quality(drive,manifest,self.cfg)
        self.assertEqual(drive.calls,2);self.assertEqual(manifest['images'][0]['quality']['status'],'approved')
        self.assertEqual(manifest['images'][1]['duplicate_of'],'drive_1')
        for row in manifest['images']:validate('image_asset',row)
        quality(drive,manifest,self.cfg);self.assertEqual(drive.calls,2)
        with self.assertRaises(ValueError):review(manifest,'drive_2','approved','duplicado','local_reviewed')
        review(manifest,'drive_1','approved','encuadre revisado','local_reviewed')
        drive.meta['1']['version']='2';new=inventory(drive,self.cfg);row=new['images'][0]
        self.assertEqual(row['quality']['status'],'review');self.assertIsNone(row['derivative'])
    def test_corrupt_and_dark(self):
        with self.assertRaises(Exception):inspect_bytes(b'broken',self.cfg['quality'])
        im=Image.new('RGB',(800,600),'black');b=io.BytesIO();im.save(b,'PNG');_,q=inspect_bytes(b.getvalue(),self.cfg['quality']);self.assertIn('probable_severe_darkness',q['flags']);self.assertEqual(q['status'],'review')
    def test_sampling_three_months(self):
        rows=[]
        for month in ['04','05','06']:
            for day in [1,10,20,28]:
                for hour in [7,10,12,15,21]:
                    name=f'IMG_CAM_01_2026{month}{day:02}_{hour:02}0000.jpg';rows.append({**dates(name,''),'imagen_id':name,'name':name,'selected':False})
        result=sample(envelope(images=rows,inventory_complete=True),self.cfg)
        self.assertEqual(sum(r['selected'] for r in result['images']),36)
        self.assertTrue(any(int(r['reference_datetime'][11:13])==21 for r in rows if r['selected']))
        with self.assertRaises(ValueError):sample(envelope(images=rows[:5]),self.cfg)
    def test_disabled_model_does_not_send(self):
        with self.assertRaisesRegex(RuntimeError,'Modelo no acordado'):analyze({'images':[]},self.cfg)
    def test_sampling_respects_configured_night_hours_without_three_month_requirement(self):
        self.cfg.update(months=[], camera=None, sampling_hours=[20,6])
        rows=[{**dates(f'20251006-{hour:02}0000.jpg',''),'imagen_id':str(hour),'selected':False} for hour in [2,12,23]]
        sampled=sample(envelope(images=rows,inventory_complete=True),self.cfg)
        self.assertEqual({r['imagen_id'] for r in sampled['images'] if r['selected']},{'2','23'})
    def test_drive_fixed_orientation_does_not_add_exif_rotation(self):
        drive,manifest=self.fixture()
        image=Image.new('RGB',(800,600),'red');image.paste('blue',(0,300,800,600))
        exif=Image.Exif();exif[274]=3;stream=io.BytesIO();image.save(stream,'JPEG',exif=exif)
        drive.bytes=stream.getvalue()
        quality(drive,manifest,self.cfg)
        with Image.open(self.data/'cache'/manifest['images'][0]['derivative']['file']) as result:
            self.assertGreater(result.getpixel((400,20))[2],200)
        quality(drive,manifest,self.cfg)
        self.assertEqual(drive.calls,2)
    def test_schema_unknown_and_zero(self):
        obs={'description':'Fixture sintética','people_visible':None,'machinery':[],'activities':[],'ppe':{'helmet':'not_determinable','vest':'not_determinable','limitations':[]},'visible_weather':None,'apparent_stage':None,'activity_status':'indeterminada','limitations':['Fixture'],'uncertain_observations':[]}
        validate('observations-v1',obs);obs['people_visible']=0;validate('observations-v1',obs)
        obs['physical_progress']=50
        with self.assertRaises(Exception):validate('observations-v1',obs)
    def test_aggregate_partial_review_invalidation(self):
        drive,manifest=self.fixture();quality(drive,manifest,self.cfg);row=manifest['images'][0];review(manifest,row['imagen_id'],'approved','fixture revisada','local_reviewed')
        obs={'description':'Fixture sintética solo para test.','people_visible':2,'machinery':[],'activities':[{'label':'personas_visibles','certainty':'observed','evidence':'fixture'}],'ppe':{'helmet':'not_determinable','vest':'not_determinable','limitations':[]},'visible_weather':None,'apparent_stage':None,'activity_status':'indeterminada','limitations':['Fixture'],'uncertain_observations':[]}
        a=envelope(imagen_id=row['imagen_id'],source_version=row['source_version'],sha256=row['sha256'],cache_key=analysis_key(row,self.cfg),model={'name':'TEST','version':'TEST','adapter':'ollama_local'},prompt_version=self.cfg['prompt_version'],input_transform=row['derivative'],human_review={'status':'approved','reason':'test'},observations=obs)
        validate('image_analysis',a);write(self.data/'analysis/images'/f"{row['imagen_id']}.json",a)
        project=build(manifest,self.cfg);self.assertEqual(project['latest_analyzed_day'],'2026-04-17')
        m=read(self.data/'analysis/months/2026-04.json');self.assertEqual(m['coverage']['calendar_days'],30);self.assertEqual(m['coverage']['analyzed_days'],1);self.assertTrue(m['partial'])
        d=read(self.data/'analysis/days/2026-04-17.json');self.assertEqual(d['metrics']['people_per_capture_range'],[2,2]);self.assertEqual(d['counts']['analyzed'],1)
        a['human_review']['status']='rejected';write(self.data/'analysis/images'/f"{row['imagen_id']}.json",a)
        project=build(manifest,self.cfg);self.assertIsNone(project['latest_analyzed_day']);self.assertTrue(list((self.data/'history/daily').glob('*.json')))
        a['human_review']['status']='pending';write(self.data/'analysis/images'/f"{row['imagen_id']}.json",a)
        preview=build(manifest,self.cfg,preview=True)
        self.assertEqual(preview['latest_analyzed_day'],'2026-04-17')
        self.assertIsNone(read(self.data/'proyecto.json')['latest_analyzed_day'])
        self.assertEqual(read(self.data/'analysis/images'/f"{row['imagen_id']}.json")['human_review']['status'],'pending')
        self.assertIsNone(build(manifest,self.cfg)['latest_analyzed_day'])
    def test_empty_data(self):
        project=build({'images':[],'inventory_complete':False},self.cfg);self.assertEqual(project['months'],[]);self.assertEqual(project['status'],'analysis_pending')
    def test_cached_rotation_keeps_hash_and_is_idempotent(self):
        from pipeline.quality import rotate_cached
        self.cfg['rotation_by_camera']={}
        drive,manifest=self.fixture()
        im=Image.new('RGB',(800,600),'red');im.paste('blue',(0,300,800,600));buf=io.BytesIO();im.save(buf,'JPEG');drive.bytes=buf.getvalue()
        quality(drive,manifest,self.cfg)
        row=manifest['images'][0];before=row['sha256'];old=row['derivative']['file']
        self.cfg['rotation_by_camera']={'CAM_01':180}
        self.assertEqual(rotate_cached(manifest,self.cfg),2)
        with Image.open(self.data/'cache'/row['derivative']['file']) as corrected:
            self.assertGreater(corrected.getpixel((400,20))[2],200)
        self.assertEqual(row['sha256'],before);self.assertNotEqual(row['derivative']['file'],old)
        self.assertEqual(rotate_cached(manifest,self.cfg),0)
        quality(drive,manifest,self.cfg);self.assertEqual(drive.calls,2)
    def test_rejected_day_does_not_mean_inactive(self):
        drive,manifest=self.fixture();quality(drive,manifest,self.cfg)
        for row in manifest['images']:review(manifest,row['imagen_id'],'rejected','fixture no útil','local_reviewed')
        build(manifest,self.cfg);day=read(self.data/'analysis/days/2026-04-17.json')
        self.assertEqual(day['status'],'rejected');self.assertEqual(day['metrics']['activity_status'],'sin_evidencia_utilizable');self.assertIn('No implica ausencia',day['summary'])
    def test_incomplete_inventory_records_folder_error(self):
        class ErrorDrive(FixtureDrive):
            def children(self,folder):
                if folder=='day':raise PermissionError('fixture')
                return super().children(folder)
        result=inventory(ErrorDrive(),self.cfg);self.assertFalse(result['inventory_complete']);self.assertEqual(result['errors'][0]['folder_id'],'day')
    def test_exif_discrepancy_requires_review(self):
        drive,manifest=self.fixture()
        image=Image.new('RGB',(800,600),'white'); exif=Image.Exif();exif[36867]='2026:04:16 12:00:00';b=io.BytesIO();image.save(b,'JPEG',exif=exif);drive.bytes=b.getvalue()
        quality(drive,manifest,self.cfg);row=manifest['images'][0]
        self.assertIn('exif_date_discrepancy',row['date_flags']);self.assertEqual(row['capture_source'],'exif_unverified_camera_clock')
        with self.assertRaises(ValueError):review(manifest,row['imagen_id'],'approved','fixture','local_reviewed')
        # inventory refresh must not silently drop the EXIF flag
        refreshed=inventory(drive,self.cfg);self.assertIn('exif_date_discrepancy',refreshed['images'][0]['date_flags'])

if __name__=='__main__':unittest.main()
