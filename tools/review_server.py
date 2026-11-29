#!/usr/bin/env python3
"""Local server for the review tool (the /review page of the web app): decide the disputed spots of a scene.

Bound to 127.0.0.1 only, standard library only (specs/003-own-reference/contracts/review-api.md). Serves the built web
app (only the review page and its /_nuxt assets), the scene video (with range requests for seeking) and the spots; every
answer is saved immediately to {det}.reference.json (temporary file, then rename). Frames never leave the machine.
The page must be built first: nix develop --command pnpm -C web generate

Usage:
    .venv/bin/python tools/review_server.py SCENEVIDEO DETECTIONS.json [--port 8766]
"""
import argparse
import json
import re
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import reference as ref  # noqa: E402

WEB = Path(__file__).resolve().parent.parent / "web" / ".output" / "public"   # the built web app
PAGE = "/review"
ASSET = re.compile(r"/_nuxt/([A-Za-z0-9._-]+)")
ASSET_TYPES = {".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
               ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
               ".webp": "image/webp", ".ico": "image/x-icon", ".woff": "font/woff", ".woff2": "font/woff2", ".map": "application/json"}
CHOICES = ("proposed", "swapped", "mapped", "unclear")
CHUNK = 1 << 20
MAX_ANSWER_BYTES = 64 << 10


class AnswerError(ValueError):
    """Answer does not fit the spot."""


class Review:
    """State of a scene: reference file, assignment of the analysis, video."""

    def __init__(self, video: str | Path, det_path: str | Path, web: Path = WEB):
        self.video, self.web = Path(video), web
        self.path = Path(f"{det_path}.reference.json")
        for needed, made_by in ((Path(f"{det_path}.identity.json"), "tools/veo_scene.py"), (self.path, "tools/review_spots.py")):
            if not needed.exists():
                sys.exit(f"{needed} is missing; run {made_by} first.")
        if not (web / "review" / "index.html").is_file():
            sys.exit(f"{web / 'review' / 'index.html'} is missing; build the web app first: nix develop --command pnpm -C web generate")
        self.identity = json.loads(Path(f"{det_path}.identity.json").read_text())
        det = json.loads(Path(det_path).read_text())
        self.fps, self.lens_size = det["fps"], det.get("lensSize")
        self.lock = threading.Lock()
        data = json.loads(self.path.read_text())
        self.scene, self.stamp = data["scene"], data["identityStamp"]
        self.spots, self.answers, self.seed = ref.from_json(data)

    def state(self) -> dict:
        latest = {}
        for a in self.answers:
            if not a.repeat:
                latest[a.spot] = a
        data = ref.to_json(self.scene, self.stamp, self.spots, [], self.seed)
        return {"scene": self.scene, "fps": self.fps, "lensSize": self.lens_size, "spots": data["spots"],
                "answers": {k: v.__dict__ for k, v in latest.items()}, "open": self.open()}

    def open(self) -> int:
        decided = {a.spot for a in self.answers if not a.repeat}
        return sum(1 for s in self.spots if s.id not in decided)

    def check(self, body: dict) -> ref.Answer:
        spot = next((s for s in self.spots if s.id == body.get("spot")), None)
        if spot is None:
            raise AnswerError("unknown spot")
        choice = body.get("choice")
        if choice not in CHOICES:
            raise AnswerError(f"Answer must be one of {', '.join(CHOICES)}")
        before = {p.letter for p in spot.before}
        after = {p.letter for p in spot.after}
        mapping = body.get("mapping") or {}
        if choice == "mapped":
            if set(mapping) != after or any(v not in before | {"other", "unclear"} for v in mapping.values()):
                raise AnswerError("Assignment must map every letter after to one before, “other” or “unclear”")
        if choice == "swapped" and len(spot.before) != 2:
            raise AnswerError("“swapped” only works with two participants")
        numbers = body.get("numbers") or {}
        for letter, number in numbers.items():
            if letter not in before | after or not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= 99:
                raise AnswerError("Numbers: letter of the spot and whole number 1–99")
        repeat = body.get("repeat", False)
        if not isinstance(repeat, bool):   # bool("false") would store a first answer as a repeat
            raise AnswerError("repeat must be true or false")
        anchors = {p.letter: p.anchor for p in spot.before + spot.after}
        return ref.Answer(spot.id, choice, dict(mapping) if choice == "mapped" else {}, dict(numbers), anchors,
                          datetime.now(timezone.utc).isoformat(timespec="seconds"), repeat)

    def answer(self, body: dict) -> dict:
        a = self.check(body)
        with self.lock:
            data = ref.to_json(self.scene, self.stamp, self.spots, self.answers + [a], self.seed)
            ref.save(self.path, data)
            self.answers.append(a)   # only once it is on disk: memory never runs ahead of the file
            warnings = ref.conflicts(self.identity, ref.persons(self.identity, self.spots, self.answers))
            return {"ok": True, "warnings": warnings, "open": self.open()}


def handler(review: Review):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):   # no access logs on the console
            pass

        def send(self, code: int, body: bytes, kind: str, extra: dict | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def json(self, code: int, data: dict) -> None:
            self.send(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def own_origins(self) -> tuple:
            port = self.server.server_port
            return f"http://127.0.0.1:{port}", f"http://localhost:{port}"

        def addressed_here(self) -> bool:
            """A request names this machine by its loopback address. A foreign web page that points its own host name at 127.0.0.1 (DNS
            rebinding) would otherwise read the video and the spots through the browser."""
            return f"http://{self.headers.get('Host')}" in self.own_origins()

        def do_GET(self):
            if not self.addressed_here():
                return self.send(403, b"only from the own computer", "text/plain; charset=utf-8")
            path = self.path.split("?")[0]
            if path == "/":
                return self.send(302, b"", "text/plain; charset=utf-8", {"Location": PAGE})
            if path in (PAGE, PAGE + "/"):
                return self.send(200, (review.web / "review" / "index.html").read_bytes(), "text/html; charset=utf-8")
            if m := ASSET.fullmatch(path):   # one plain file name, never a path: no way out of the folder
                asset = review.web / "_nuxt" / m.group(1)
                if asset.is_file():
                    return self.send(200, asset.read_bytes(), ASSET_TYPES.get(asset.suffix, "application/octet-stream"))
            if path == "/spots":
                return self.json(200, review.state())
            if path == "/video":
                return self.video()
            self.send(404, b"not found", "text/plain; charset=utf-8")

        def video(self):
            size = review.video.stat().st_size
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            if m and (m.group(1) or m.group(2)):
                if m.group(1):   # open end: at most CHUNK bytes per response
                    start = int(m.group(1))
                    end = min(int(m.group(2)) if m.group(2) else start + CHUNK - 1,
                              start + CHUNK - 1, size - 1)
                else:
                    start, end = max(0, size - min(int(m.group(2)), CHUNK)), size - 1
                if start >= size or end < start:
                    return self.send(416, b"", "video/mp4", {"Content-Range": f"bytes */{size}"})
                with open(review.video, "rb") as f:
                    f.seek(start)
                    body = f.read(end - start + 1)
                return self.send(206, body, "video/mp4", {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{size}"})
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            if self.command != "HEAD":
                with open(review.video, "rb") as f:
                    while chunk := f.read(CHUNK):
                        self.wfile.write(chunk)

        def do_POST(self):
            if not self.addressed_here():
                return self.send(403, b"only from the own computer", "text/plain; charset=utf-8")
            if self.path != "/answer":
                return self.send(404, b"not found", "text/plain; charset=utf-8")
            origin = self.headers.get("Origin")
            if origin and origin not in self.own_origins():
                return self.json(403, {"ok": False, "error": "foreign origin"})
            if self.headers.get_content_type() != "application/json":
                return self.json(415, {"ok": False, "error": "Content-Type must be application/json"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > MAX_ANSWER_BYTES:
                    return self.json(413, {"ok": False, "error": "Answer is too large"})
                body = json.loads(self.rfile.read(length) or b"{}")
                return self.json(200, review.answer(body))
            except (AnswerError, json.JSONDecodeError, AttributeError, TypeError, ValueError) as error:
                return self.json(400, {"ok": False, "error": str(error)})
    return Handler


def make_server(review: Review, port: int = 8766) -> ThreadingHTTPServer:
    """Server for this machine only (127.0.0.1)."""
    return ThreadingHTTPServer(("127.0.0.1", port), handler(review))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("detections")
    ap.add_argument("--port", type=int, default=8766)
    args = ap.parse_args(argv)
    review = Review(args.video, args.detections)
    server = make_server(review, args.port)
    print(f"{len(review.spots)} spots, {review.open()} open. Open in the browser: http://127.0.0.1:{server.server_port}{PAGE} "
          "(stop with Ctrl+C; every answer is saved immediately)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
