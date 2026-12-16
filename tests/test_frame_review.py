import hashlib
import tempfile
import unittest
from pathlib import Path
from backend.storage import read, write
from backend.dataset import load_project, project_media
from backend.frame_review import review_data, confirm


class FrameReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root/'data/proyectos/demo'
        (self.folder/'media').mkdir(parents=True)
        self.path = self.root/'data/analysis/frame-decisions.json'
        images = {}
        for key in ('a','b','c','d'):
            content = ('sample-' + key).encode()
            (self.folder/'media'/(key+'.jpg')).write_bytes(content)
            quality = {'status':'approved','flags':[]}
            if key in ('b','c'):
                quality = {'status':'review','flags':['scene_out_of_scope']}
            if key=='d':
                quality = {'status':'review','flags':['read_or_decode_error']}
            images[key] = dict(imagen_id=key,source_version='v1',quality=quality,
                reference_date='2026-03-04',reference_datetime='2026-03-04T11:00:00',
                camera_id='cam',prepared_sha256=hashlib.sha256(content).hexdigest())
        write(self.folder/'snapshot.json', {'snapshot':{'project':{'proyecto_id':'demo','nombre':'Proyecto'},'images':images}})

    def view(self):
        return load_project('demo',self.root)

    def body(self, action, keys):
        rows = review_data(self.view(),self.root)['rows']
        tokens = {r['id']:r['token'] for r in rows}
        return dict(action=action,project='demo',items=[dict(id=k,token=tokens[k]) for k in keys])

    def test_review_preserves_drive_links_without_guessing_unknown_sources(self):
        snapshot = self.view()
        snapshot['images']['drive_ex_01'] = dict(snapshot['images']['a'], source_kind='drive')
        snapshot['images']['drive_ex_02'] = dict(snapshot['images']['a'])
        snapshot['images']['a']['source_uri'] = 'https://drive.google.com/file/d/explicit/view'
        snapshot['gallery']['image_ids'] = ['drive_ex_01', 'drive_ex_02', 'a']
        links = {row['id']: row['origin'] for row in review_data(snapshot, self.root)['rows']}
        self.assertEqual(links['drive_ex_01'], 'https://drive.google.com/file/d/ex_01/view')
        self.assertIsNone(links['drive_ex_02'])
        self.assertEqual(links['a'], snapshot['images']['a']['source_uri'])

    def test_preview_and_filter_are_read_only(self):
        gallery = self.view()['gallery']
        self.assertEqual(gallery['days']['2026-03-04'],['a'])
        self.assertIsNone(project_media('demo','b',self.root))
        self.assertTrue(project_media('demo','b',self.root,for_review=True))
        self.assertTrue(self.body('valid','b')['items'][0]['token'])
        self.assertFalse(self.path.exists())

    def test_group_rejection_approval_and_restoration(self):
        original=(self.folder/'snapshot.json').read_bytes()
        confirm(self.view(),self.body('invalid','ab'),self.root)
        self.assertFalse(self.view()['gallery']['days'])
        self.assertIsNone(project_media('demo','a',self.root))
        confirm(self.view(),self.body('valid','ab'),self.root)
        self.assertEqual(self.view()['gallery']['counts']['ready'],2)
        self.assertIsNotNone(project_media('demo','b',self.root))
        confirm(self.view(),self.body('reset','ab'),self.root)
        self.assertEqual(self.view()['gallery']['days']['2026-03-04'],['a'])
        self.assertEqual(len(read(self.path)['history']),3)
        self.assertEqual((self.folder/'snapshot.json').read_bytes(),original)

    def test_stale_mixed_or_unreadable_batch_never_partly_applies(self):
        for items in ('aa','ad'):
            with self.assertRaises(ValueError):
                confirm(self.view(),self.body('valid',items),self.root)
            self.assertFalse(self.path.exists())
        body = self.body('valid','bc')
        confirm(self.view(),self.body('invalid','c'),self.root)
        with self.assertRaises(ValueError):
            confirm(self.view(),body,self.root)
        self.assertNotIn('b',read(self.path)['projects']['demo'])
        body = self.body('valid','b')
        (self.folder/'media/b.jpg').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            confirm(self.view(),body,self.root)

    def test_changed_version_does_not_inherit_approval(self):
        confirm(self.view(),self.body('valid','b'),self.root)
        path = self.folder/'snapshot.json'
        doc = read(path)
        doc['snapshot']['images']['b']['source_version']='v2'
        write(path,doc)
        self.assertNotIn('b',self.view()['gallery']['days']['2026-03-04'])

    def test_more_than_500_in_one_confirmation(self):
        from unittest.mock import patch
        snapshot=self.view()
        from backend.frame_review import token
        keys=[str(i) for i in range(501)]
        row=snapshot['images']['a']
        snapshot['images']={k:dict(row,imagen_id=k) for k in keys}
        snapshot['gallery']['image_ids']=keys
        items=[dict(id=k,token=token(snapshot['images'][k])) for k in keys]
        with patch('backend.dataset.project_media',return_value=self.folder/'media/a.jpg'):
            result=confirm(snapshot, dict(project='demo',action='invalid',items=items),self.root)
        self.assertEqual(result['saved'],501)
        self.assertEqual(len(read(self.path)['history']),1)
