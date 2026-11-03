import hashlib
import io
import json
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from pipeline.gemini import check_authorization,infer,GeminiError
from backend.storage import write

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.data=self.root/'data'
        self.key='SYNTHETIC_TEST_KEY';(self.root/'.secrets').mkdir();(self.root/'.secrets/gemini_api_key.txt').write_text(self.key)
        self.row={'imagen_id':'TEST','source_version':'v1','sha256':'h1','derivative':{'file':'test.jpg'}}
        self.cfg={'model':{'name':'gemini-2.5-flash-lite','version':'gemini-2.5-flash-lite','external_send_authorized':True,'free_only':True},'prompt_version':'TEST'}
        self.auth={'allowed_image_ids':['TEST'],'model':'gemini-2.5-flash-lite','project_id':'diara-piloto-local','billing_tier_confirmed':'free',
            'prompt_version':'TEST',
            'confirmed_at':datetime.now(timezone.utc).isoformat(),'key_fingerprint':hashlib.sha256(self.key.encode()).hexdigest()}
        write(self.data/'gemini-authorization.json',self.auth)
        self.patches=[patch('pipeline.gemini.ROOT',self.root),patch('pipeline.gemini.DATA',self.data)]
        for p in self.patches:p.start()
        self.image=self.root/'test.jpg';self.image.write_bytes(b'TEST_IMAGE_NOT_REAL')
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    def test_guard_denies_other_images_and_paid(self):
        self.assertEqual(check_authorization(self.row,self.cfg),self.key)
        with self.assertRaises(RuntimeError):check_authorization({**self.row,'imagen_id':'OTHER'},self.cfg)
        self.auth['billing_tier_confirmed']='paid';write(self.data/'gemini-authorization.json',self.auth)
        with self.assertRaises(RuntimeError):check_authorization(self.row,self.cfg)
    def test_new_prompt_needs_fresh_trial_authorization(self):
        self.cfg['prompt_version']='NEW_INSTRUCTIONS'
        with self.assertRaisesRegex(RuntimeError,'instrucciones cambiaron'):check_authorization(self.row,self.cfg)
    def test_quota_stops_without_retry(self):
        err=HTTPError('https://example.test',429,'quota',{},io.BytesIO(json.dumps({'error':{'details':[{'violations':[{'quotaId':'GenerateRequestsPerDayPerProjectPerModel-FreeTier'}]}]}}).encode()))
        with patch('pipeline.gemini.urllib.request.urlopen',side_effect=err) as call:
            with self.assertRaises(GeminiError):infer(self.row,self.cfg,self.image,'TEST',{})
            with self.assertRaises(RuntimeError):infer(self.row,self.cfg,self.image,'TEST',{})
            self.assertEqual(call.call_count,1)
    def test_response_cached_and_secret_only_in_header(self):
        result={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"test": true}'}]}}],'modelVersion':'TEST_MODEL','usageMetadata':{'totalTokenCount':10}}
        def reply(request,timeout):
            self.assertNotIn(self.key,request.full_url)
            self.assertEqual(request.get_header('X-goog-api-key'),self.key)
            payload=json.loads(request.data);self.assertEqual(payload['generationConfig']['thinkingConfig']['thinkingBudget'],0)
            return io.BytesIO(json.dumps(result).encode())
        with patch('pipeline.gemini.urllib.request.urlopen',side_effect=reply) as call:
            self.assertEqual(infer(self.row,self.cfg,self.image,'TEST',{})[0],{'test':True})
            infer(self.row,self.cfg,self.image,'TEST',{})
            self.assertEqual(call.call_count,1)
    def test_model35_uses_its_agreed_name_and_thinking_level(self):
        self.cfg['model']['name']='gemini-3.5-flash-lite';self.auth['model']='gemini-3.5-flash-lite'
        write(self.data/'gemini-authorization.json',self.auth)
        result={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"test": true}'}]}}],'modelVersion':'gemini-3.5-flash-lite'}
        def reply(request,timeout):
            self.assertIn('/models/gemini-3.5-flash-lite:generateContent',request.full_url)
            payload=json.loads(request.data)
            self.assertEqual(payload['generationConfig']['thinkingConfig'],{'thinkingLevel':'minimal'})
            return io.BytesIO(json.dumps(result).encode())
        with patch('pipeline.gemini.urllib.request.urlopen',side_effect=reply):
            self.assertEqual(infer(self.row,self.cfg,self.image,'TEST',{})[1],'gemini-3.5-flash-lite')
    def test_explicit_transport_uses_response_schema_and_cache_identity(self):
        result={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"test": true}'}]}}]}
        transport={'type':'OBJECT','properties':{'test':{'type':'BOOLEAN'}}}
        def reply(request,timeout):
            generation=json.loads(request.data)['generationConfig']
            self.assertEqual(generation['responseSchema'],transport)
            self.assertNotIn('responseJsonSchema',generation)
            return io.BytesIO(json.dumps(result).encode())
        with patch('pipeline.gemini.urllib.request.urlopen',side_effect=reply) as call:
            infer(self.row,self.cfg,self.image,'TEST',{},transport=transport)
            infer(self.row,self.cfg,self.image,'TEST',{},transport=transport)
            self.assertEqual(call.call_count,1)
