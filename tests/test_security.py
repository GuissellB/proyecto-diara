import tempfile
import threading
import unittest
import urllib.request
from http.server import HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from scripts.check_secrets import findings
from backend.server import Handler
from backend.storage import write

class SecurityTests(unittest.TestCase):
    def test_preflight_detects_credentials_without_requiring_real_keys(self):
        self.assertTrue(findings('.secrets/token.json',b'{}'))
        self.assertTrue(findings('token-backup.json',b'{}'))
        self.assertTrue(findings('.env',b'{}'))
        self.assertTrue(findings('src/example.py',('AIza'+'x'*35).encode()))
        self.assertTrue(findings('config.json',b'{"refresh_token": "'+b'x'*30+b'"}'))
        self.assertFalse(findings('README.md',b'Place credentials.json in .secrets/'))
    def test_backend_does_not_serve_secrets_or_path_escape(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            write(root/'.secrets/token.json',{'TEST_ONLY':'PRIVATE_TEST_MARKER'})
            write(root/'data/manifest.json',{'images':[{'imagen_id':'escape','derivative':{'file':'../../.secrets/token.json'}}]})
            with patch('backend.server.ROOT',root),patch('backend.server.DATA',root/'data'):
                server=HTTPServer(('127.0.0.1',0),Handler)
                worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
                try:
                    for path in ['/.secrets/token.json','/credentials.json','/data/manifest.json','/media/escape','/../.secrets/token.json']:
                        with self.assertRaises(HTTPError) as result:urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}'+path,timeout=5)
                        self.assertEqual(result.exception.code,404)
                        self.assertNotIn(b'PRIVATE_TEST_MARKER',result.exception.read())
                finally:server.shutdown();worker.join();server.server_close()
