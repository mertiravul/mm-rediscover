"""Live race: serves the race page on http://localhost:8765 and runs demo.py for real when you pick a lemma.

Run from the repository root:  python slides/race/race_server.py
Then open http://localhost:8765 . Clicking a lemma starts `demo.py --pick <label>` on this machine, streams its
output into the page while Stitch and RePair compute, then animates the race from that fresh result.
"""
import json
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import make_race  # noqa: E402

PY = sys.executable  # run demo.py with the same Python (and venv) as this server
PORT = 8765


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='text/html; charset=utf-8'):
        b = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == '/ping':
            return self.send(200, 'ok', 'text/plain')
        if u.path == '/':
            return self.send(200, make_race.page(live=True))
        if u.path == '/run':
            pick = urllib.parse.parse_qs(u.query).get('pick', [''])[0]
            labels = [m['label'] for m in make_race.menu()]
            if pick not in labels:
                return self.send(400, 'unknown pick', 'text/plain')
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Accel-Buffering', 'no')
            self.end_headers()
            cmd = [PY, '-u', 'demo.py', '--pick', pick, '--delay', '0', '--no-color']
            proc = subprocess.Popen(cmd, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            try:
                for line in proc.stdout:
                    self.wfile.write(line.encode()); self.wfile.flush()
                proc.wait()
                cache = REPO / f'results/demo_cache/run_pick_{pick}_i40.json'
                if proc.returncode == 0 and cache.exists():
                    run = make_race.convert(json.load(open(cache)), cache.name)
                    run['label'] = 'LIVE: ' + run['label']
                    self.wfile.write(('\n@@RESULT ' + json.dumps(run, ensure_ascii=False) + '\n').encode())
                else:
                    self.wfile.write(f'\n@@FAILED exit {proc.returncode}\n'.encode())
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                proc.kill()
            return
        self.send(404, 'not found', 'text/plain')


if __name__ == '__main__':
    import threading, webbrowser
    try:
        srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    except OSError:
        print(f'Already running. Opening http://localhost:{PORT}', flush=True)
        webbrowser.open(f'http://localhost:{PORT}')
        sys.exit(0)
    print(f'Race server: http://localhost:{PORT}   (Ctrl-C to stop)', flush=True)
    if '--no-open' not in sys.argv:
        threading.Timer(0.5, lambda: webbrowser.open(f'http://localhost:{PORT}')).start()
    srv.serve_forever()
