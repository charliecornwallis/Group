#!/usr/bin/env python3
"""Preview the exported site locally before publishing.

    python3 _tools/preview.py            # then open http://localhost:8000/Group/
    python3 _tools/preview.py --port 8080

Pages contain absolute https://charliecornwallis.github.io/Group/ links, so
this server rewrites them to localhost on the fly (files are not changed).
GitHub Pages' 404 page is imitated with 404.html.  Stop with Ctrl+C.
"""
import argparse, http.server, json, os, posixpath, urllib.parse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BASE = json.load(open(os.path.join(ROOT, '_tools', 'config.json'), encoding='utf-8'))['base_url']
PREFIX = urllib.parse.urlparse(BASE).path            # /Group/
REWRITE = ('.html', '.xml', '.css', '.js')


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def _local(self):
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if not path.startswith(PREFIX):
            return None
        rel = posixpath.normpath(path[len(PREFIX):]).lstrip('/')
        if rel in ('', '.'):
            rel = 'index.html'
        full = os.path.join(ROOT, rel)
        if os.path.isdir(full):
            if not path.endswith('/'):
                return ('redirect', path + '/')
            full = os.path.join(full, 'index.html')
        if rel.startswith(('.git', '_tools')) or not os.path.isfile(full):
            return ('404', os.path.join(ROOT, '404.html'))
        return ('ok', full)

    def do_GET(self):
        if urllib.parse.urlparse(self.path).path in ('/', ''):
            self.send_response(302); self.send_header('Location', PREFIX); self.end_headers(); return
        hit = self._local()
        if hit is None:
            self.send_error(404); return
        kind, target = hit
        if kind == 'redirect':
            self.send_response(301); self.send_header('Location', target); self.end_headers(); return
        status = 200 if kind == 'ok' else 404
        if not os.path.isfile(target):
            self.send_error(404); return
        data = open(target, 'rb').read()
        if target.endswith(REWRITE):
            host = 'http://%s%s' % (self.headers.get('Host', 'localhost'), PREFIX)
            data = data.replace(BASE.encode(), host.encode()) \
                       .replace(BASE.replace('/', '\\/').encode(), host.replace('/', '\\/').encode())
        self.send_response(status)
        self.send_header('Content-Type', self.guess_type(target))
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    do_HEAD = do_GET


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8000)
    port = ap.parse_args().port
    print('Previewing %s at http://localhost:%d%s  (Ctrl+C to stop)' % (ROOT, port, PREFIX))
    http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()
