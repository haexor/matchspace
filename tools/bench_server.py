#!/usr/bin/env python3
"""Kleiner Webserver für den Bild-KI-Bericht (tools/photo_ai_bench.py bericht): liefert den Ordner aus und nimmt die Sterne aus dem Bericht an (POST /sterne
-> sterne.json im Ordner), damit sie nicht nur im Browser liegen. Aufruf: python tools/bench_server.py ORDNER [--port 8778]"""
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
            if self.path != "/sterne":
                return self.send_error(404)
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
            target = Path(directory) / "sterne.json"
            tmp = target.with_suffix(".json.tmp")
            tmp.write_bytes(body)
            tmp.replace(target)
            self.send_response(204)
            self.end_headers()
    return functools.partial(H, directory=str(directory))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ordner")
    ap.add_argument("--port", type=int, default=8778)
    a = ap.parse_args()
    http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler(a.ordner)).serve_forever()
