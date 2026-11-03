from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from backend.server import Handler
from backend.storage import ROOT, read
import json

DEMO = ROOT / 'data' / 'demo'
FIXTURE = read(DEMO / 'snapshot.json')
SNAPSHOT = FIXTURE['snapshot']

class DemoHandler(Handler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/api/snapshot':
            return self.send_bytes(json.dumps(SNAPSHOT, ensure_ascii=False).encode(), 'application/json; charset=utf-8')
        if url.path == '/api/range':
            from urllib.parse import parse_qs
            query = parse_qs(url.query)
            key = query.get('from', [''])[0] + '|' + query.get('to', [''])[0]
            result = FIXTURE['ranges'].get(key)
            if result is None:
                return self.send_json_error(400, 'Intervalo no incluido en la muestra.')
            return self.send_bytes(json.dumps(result, ensure_ascii=False).encode(), 'application/json; charset=utf-8')
        if url.path.startswith('/media/'):
            photo_id = url.path.removeprefix('/media/')
            if photo_id not in SNAPSHOT['images']:
                return self.send_error(404)
            file = DEMO / 'media' / (photo_id + '.jpg')
            return self.send_bytes(file.read_bytes(), 'image/jpeg') if file.is_file() else self.send_error(404)
        return super().do_GET()

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    with ThreadingHTTPServer(('127.0.0.1', parser.parse_args().port), DemoHandler) as server:
        print(f'Demo: http://127.0.0.1:{server.server_port}/?preview=1', flush=True)
        server.serve_forever()
