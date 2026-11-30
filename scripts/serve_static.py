#!/usr/bin/env python3
"""Tiny static server with gzip/Brotli negotiation for the generated sites."""
import functools, http.server, mimetypes, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Vary', 'Accept-Encoding')
        super().end_headers()
    def send_head(self):
        path = self.translate_path(self.path)
        p = Path(path)
        if p.is_dir():
            p = p / 'index.html'
        if not p.is_file():
            return super().send_head()
        enc = self.headers.get('Accept-Encoding', '').lower()
        body_path = None; encoding = None
        if 'br' in enc and p.with_name(p.name + '.br').is_file():
            body_path = p.with_name(p.name + '.br'); encoding = 'br'
        elif 'gzip' in enc and p.with_name(p.name + '.gz').is_file():
            body_path = p.with_name(p.name + '.gz'); encoding = 'gzip'
        if body_path is None:
            return super().send_head()
        ctype = mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
        if p.name.endswith('.json'):
            ctype = 'application/json; charset=utf-8'
        f = body_path.open('rb')
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Encoding', encoding)
        self.send_header('Content-Length', str(body_path.stat().st_size))
        self.send_header('Cache-Control', 'public, max-age=3600')
        self.end_headers()
        return f
if __name__ == '__main__':
    os.chdir(ROOT)
    handler = functools.partial(Handler, directory=str(ROOT))
    http.server.ThreadingHTTPServer(('127.0.0.1', 8765), handler).serve_forever()