"""Delivers the games and scenes of a team to a viewer that holds a valid access token (specs/039-viewer-as-module, FR-005).

vereinsfunk checks who may see a team and signs a short-lived token; this service only checks the signature, so it needs no accounts.

    MATCHSPACE_DATA=/srv/matchspace MATCHSPACE_SECRET=... MATCHSPACE_ORIGIN=https://app.example python3 tools/scene_service.py

The data folder, filled by the operator:

    games/GAME.json    {"teamId", "opponentName", "playedOn": "2026-11-01", "scenes": [{"id", "matchMinute", "title"?}]}
    scenes/SCENE/...   the folder "web" a scene was built into (copy with rsync -L: it contains links)

Requests carry "Authorization: Bearer TOKEN":

    GET /games                  the games of the team in the token
    GET /games/GAME             one game with its scenes
    GET /scenes/SCENE/FILE      a file of a scene, whole or one byte range

MATCHSPACE_ORIGIN names the addresses whose pages may read the answers, separated by commas. An installed app of the other
application has its own, for a Tauri app "tauri://localhost" (Linux, macOS, iOS) and "http://tauri.localhost" (Windows, Android).

Tests: tests/test_scene_service.py.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

#: A name of a game, scene or file: no separators, and no leading dot, so no way out of the data folder.
NAME = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")
RANGE = re.compile(r"bytes=(\d+)-(\d*)")
TYPES = {".json": "application/json", ".jpg": "image/jpeg", ".webp": "image/webp"}
BLOCK = 1 << 16
#: A shorter secret could be guessed from a token.
SECRET_BYTES = 32


def encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def signature(payload: str, secret: bytes) -> str:
    return encode(hmac.new(secret, payload.encode(), hashlib.sha256).digest())


def sign(team: str, expires: int, secret: bytes) -> str:
    """A token as vereinsfunk makes it: base64url(JSON {team, exp}) "." base64url(HMAC-SHA256 of the first part)."""
    payload = encode(json.dumps({"team": team, "exp": expires}, separators=(",", ":")).encode())
    return f"{payload}.{signature(payload, secret)}"


def team_of(token: str, secret: bytes, now: float) -> str | None:
    """The team a token is for, None when it is not signed by us or has run out."""
    payload, _, signed = token.partition(".")
    if not hmac.compare_digest(signed.encode(), signature(payload, secret).encode()):
        return None
    try:
        claims = json.loads(decode(payload))
        return claims["team"] if claims["exp"] > now and isinstance(claims["team"], str) else None
    except (ValueError, KeyError, TypeError):
        return None


def games_of(data: Path, team: str) -> dict[str, dict]:
    """Id to content of every game of the team. A file that cannot be read is reported and left out."""
    games = {}
    for file in sorted((data / "games").glob("*.json")):
        if not NAME.fullmatch(file.stem):
            continue
        try:
            game = json.loads(file.read_text())
            if game["teamId"] == team:
                if date.fromisoformat(game["playedOn"]).isoformat() != game["playedOn"]:  # the list is sorted by this text
                    raise ValueError("playedOn is not YYYY-MM-DD")
                games[file.stem] = {"opponentName": game["opponentName"], "playedOn": game["playedOn"], "scenes": [
                    {"id": scene["id"], "matchMinute": scene["matchMinute"], "title": scene.get("title")} for scene in game["scenes"]]}
        except (OSError, ValueError, KeyError, TypeError, RecursionError) as cause:
            print(f"{file.name} cannot be read: {cause!r}", file=sys.stderr)
    return games


def wanted_part(header: str | None, size: int) -> tuple[int, int] | None:
    """First and last byte of one range, None for the whole file (also for a header that asks for something else). Raises when the range lies
    outside the file."""
    asked = RANGE.fullmatch(header or "")
    if not asked:
        return None
    first, last = int(asked[1]), min(int(asked[2] or size - 1), size - 1)
    if first > last:
        raise ValueError("outside the file")
    return first, last


class Service(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, data: Path, secret: bytes, origin: str):
        if len(secret) < SECRET_BYTES:
            raise ValueError(f"the secret needs at least {SECRET_BYTES} bytes")
        origins = [entry.strip() for entry in origin.split(",") if entry.strip()]
        if not origins:
            raise ValueError("no origin may read the answers")
        super().__init__(address, Handler)
        self.data, self.secret, self.origins = data, secret, origins


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def common(self, status: int, length: int) -> None:
        self.send_response(status)
        asked = self.headers.get("Origin")  # the header takes one address, so it answers with the one that asked
        self.send_header("Access-Control-Allow-Origin", asked if asked in self.server.origins else self.server.origins[0])
        self.send_header("Vary", "Origin")
        self.send_header("Cache-Control", "private, no-cache")
        if status != 204:
            self.send_header("Content-Length", str(length))

    def answer(self, status: int, content=None, headers=()) -> None:
        body = b"" if content is None else json.dumps(content).encode()
        self.common(status, len(body))
        if body:
            self.send_header("Content-Type", "application/json")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):  # the browser asks before it sends the token from another address
        self.answer(204, headers=[("Access-Control-Allow-Methods", "GET"), ("Access-Control-Allow-Headers", "Authorization, Range"),
                                  ("Access-Control-Max-Age", "600")])

    def do_GET(self):
        kind, _, token = self.headers.get("Authorization", "").partition(" ")
        team = team_of(token.strip(" "), self.server.secret, time.time()) if kind.lower() == "bearer" else None
        if team is None:
            return self.answer(401, headers=[("WWW-Authenticate", "Bearer")])
        parts = self.path.split("?")[0].strip("/").split("/")
        if not all(NAME.fullmatch(part) for part in parts):
            return self.answer(404)
        games = games_of(self.server.data, team)
        if parts == ["games"]:
            listed = [{"id": key, "opponentName": game["opponentName"], "playedOn": game["playedOn"], "sceneCount": len(game["scenes"])}
                      for key, game in games.items()]
            return self.answer(200, sorted(listed, key=lambda game: game["playedOn"], reverse=True))
        if len(parts) == 2 and parts[0] == "games" and parts[1] in games:
            return self.answer(200, {"id": parts[1], **games[parts[1]]})
        # another team's scene looks exactly like one that does not exist
        if len(parts) == 3 and parts[0] == "scenes" and any(scene["id"] == parts[1] for game in games.values() for scene in game["scenes"]):
            return self.send_file(self.server.data / "scenes" / parts[1] / parts[2])
        return self.answer(404)

    def send_file(self, path: Path) -> None:
        try:
            if not path.resolve().is_relative_to(path.parent.resolve()):  # a link out of the scene's folder
                return self.answer(404)
            file = path.open("rb")
        except OSError:
            return self.answer(404)
        with file:
            size = os.fstat(file.fileno()).st_size
            try:
                part = wanted_part(self.headers.get("Range"), size)
            except ValueError:
                return self.answer(416, headers=[("Content-Range", f"bytes */{size}")])
            first, last = part or (0, size - 1)
            left = last - first + 1
            self.common(206 if part else 200, left)
            self.send_header("Content-Type", TYPES.get(path.suffix, "application/octet-stream"))
            self.send_header("Accept-Ranges", "bytes")
            if part:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            self.end_headers()
            file.seek(first)
            while left > 0 and (block := file.read(min(left, BLOCK))):
                self.wfile.write(block)
                left -= len(block)
            if left:  # the file shrank: the client must not read the next answer as the rest of this one
                self.close_connection = True


def main() -> None:
    try:
        data, secret, origin = Path(os.environ["MATCHSPACE_DATA"]), os.environ["MATCHSPACE_SECRET"].encode(), os.environ["MATCHSPACE_ORIGIN"]
    except KeyError as missing:
        sys.exit(f"set {missing.args[0]}")
    address = (os.environ.get("MATCHSPACE_HOST", "127.0.0.1"), int(os.environ.get("MATCHSPACE_PORT", "8770")))
    with Service(address, data, secret, origin) as service:
        print(f"scenes of {data} at http://{address[0]}:{service.server_port}", flush=True)
        service.serve_forever()


if __name__ == "__main__":
    main()
