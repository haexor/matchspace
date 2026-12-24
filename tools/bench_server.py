#!/usr/bin/env python3
"""Small web server for the image AI report (tools/photo_ai_bench.py report): serves the folder and accepts the stars from the report (POST /stars
-> stars.json in the folder) so they do not live only in the browser. Usage: python tools/bench_server.py FOLDER [--port 8778]"""
import argparse
import functools
import http.server
import json
from pathlib import Path


MAX_STARS_BYTES = 1 << 20


def handler(directory):
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def addressed_here(self) -> bool:
            """The folder holds crops of the players. A foreign web page that points its own host name at 127.0.0.1 must get nothing."""
            port = self.server.server_port
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def do_GET(self):
            if not self.addressed_here():
                return self.send_error(403)
            super().do_GET()

        def do_HEAD(self):
            if not self.addressed_here():
                return self.send_error(403)
            super().do_HEAD()

        def do_POST(self):
            if not self.addressed_here():
                return self.send_error(403)
            if self.path != "/stars":
                return self.send_error(404)
            if self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):   # a foreign page must not overwrite the stars
                return self.send_error(403)
            try:
                length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                return self.send_error(400)
            if not 0 <= length <= MAX_STARS_BYTES:
                return self.send_error(413)
            body = self.rfile.read(length)
            try:
                json.loads(body)
            except ValueError:
                return self.send_error(400)
            target = Path(directory) / "stars.json"
            tmp = target.with_suffix(".json.tmp")
            tmp.write_bytes(body)
            tmp.replace(target)
            self.send_response(204)
            self.end_headers()
    return functools.partial(H, directory=str(directory))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder")
    ap.add_argument("--port", type=int, default=8778)
    a = ap.parse_args()
    http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler(a.folder)).serve_forever()
