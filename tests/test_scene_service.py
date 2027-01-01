import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_service as service

SECRET = b"s" * 32


class Tokens(unittest.TestCase):
    def test_a_token_names_its_team_until_it_runs_out(self):
        token = service.sign("team-a", 100, SECRET)
        self.assertEqual(service.team_of(token, SECRET, 99), "team-a")
        self.assertIsNone(service.team_of(token, SECRET, 100))

    def test_a_changed_or_foreign_token_counts_for_nothing(self):
        token = service.sign("team-a", 100, SECRET)
        other = service.sign("team-b", 100, SECRET).split(".")[0] + "." + token.split(".")[1]
        for bad in (other, service.sign("team-a", 100, b"x" * 32), "", "a.b", token + "ä"):
            self.assertIsNone(service.team_of(bad, SECRET, 0), bad)

    def test_the_format_vereinsfunk_has_to_produce(self):
        self.assertEqual(service.sign("team-a", 100, SECRET), "eyJ0ZWFtIjoidGVhbS1hIiwiZXhwIjoxMDB9." + service.signature("eyJ0ZWFtIjoidGVhbS1hIiwiZXhwIjoxMDB9", SECRET))


class Requests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        data = Path(folder.name)
        (data / "games").mkdir()
        for game, team, day, scene in (("g1", "team-a", "2026-10-01", "s1"), ("g2", "team-a", "2026-11-01", "s2"), ("g3", "team-b", "2026-11-02", "s3")):
            (data / "games" / f"{game}.json").write_text(json.dumps(
                {"teamId": team, "opponentName": "Guests", "playedOn": day, "scenes": [{"id": scene, "matchMinute": 7}]}))
            (data / "scenes" / scene).mkdir(parents=True)
            (data / "scenes" / scene / "a.bin").write_bytes(bytes(range(10)))
        (data / "games" / "broken.json").write_text("{")
        (data / "games" / "nested.json").write_text("[" * 100000)
        (data / "games" / "undated.json").write_text(json.dumps({"teamId": "team-a", "opponentName": "Guests", "playedOn": None, "scenes": []}))
        (data / "scenes" / "s1" / "link.bin").symlink_to(data / "scenes" / "s3" / "a.bin")
        (data / "secret.txt").write_text("not a scene")
        self.server = service.Service(("127.0.0.1", 0), data, SECRET, "https://app.example")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, path, team="team-a", method="GET", **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        if team:
            headers["Authorization"] = f"Bearer {service.sign(team, int(time.time()) + 60, SECRET)}"
        connection.request(method, path, headers=headers)
        answer = connection.getresponse()
        return answer.status, dict(answer.getheaders()), answer.read()

    def test_lists_the_games_of_the_team_newest_first(self):
        status, headers, body = self.ask("/games")
        self.assertEqual((status, [game["id"] for game in json.loads(body)]), (200, ["g2", "g1"]))
        self.assertEqual(headers["Access-Control-Allow-Origin"], "https://app.example")
        self.assertEqual(json.loads(self.ask("/games/g1")[2])["scenes"], [{"id": "s1", "matchMinute": 7, "title": None}])

    def test_sends_a_file_whole_or_in_part(self):
        self.assertEqual(self.ask("/scenes/s1/a.bin")[2], bytes(range(10)))
        status, headers, body = self.ask("/scenes/s1/a.bin", Range="bytes=2-4")
        self.assertEqual((status, body, headers["Content-Range"]), (206, bytes([2, 3, 4]), "bytes 2-4/10"))
        self.assertEqual(self.ask("/scenes/s1/a.bin", Range="bytes=8-99")[2], bytes([8, 9]))
        self.assertEqual(self.ask("/scenes/s1/a.bin", Range="bytes=10-12")[0], 416)

    def test_hides_what_is_not_the_teams(self):
        for path in ("/games/g3", "/scenes/s3/a.bin", "/games/none", "/scenes/s1/none", "/scenes/s1/link.bin", "/scenes/s1/..", "/scenes/s1/../../secret.txt", "/secret.txt"):
            self.assertEqual(self.ask(path)[0], 404, path)

    def test_refuses_without_a_token_but_answers_the_browsers_question(self):
        self.assertEqual(self.ask("/games", team=None)[0], 401)
        status, headers, _ = self.ask("/games", team=None, method="OPTIONS")
        self.assertEqual((status, headers["Access-Control-Allow-Headers"]), (204, "Authorization, Range"))
        self.assertNotIn("Content-Length", headers)

    def test_answers_each_listed_origin_with_itself(self):
        with service.Service(("127.0.0.1", 0), Path("."), SECRET, "https://app.example, tauri://localhost") as listed:
            self.server.origins = listed.origins
        for origin, allowed in (("tauri://localhost", "tauri://localhost"), ("https://app.example", "https://app.example"), ("https://evil.example", "https://app.example")):
            for method in ("GET", "OPTIONS"):
                self.assertEqual(self.ask("/games", method=method, Origin=origin)[1]["Access-Control-Allow-Origin"], allowed, (method, origin))
        self.assertEqual(self.ask("/scenes/s1/a.bin", Origin="tauri://localhost", Range="bytes=0-1")[1]["Access-Control-Allow-Origin"], "tauri://localhost")

    def test_needs_an_origin(self):
        with self.assertRaises(ValueError):
            service.Service(("127.0.0.1", 0), Path("."), SECRET, " , ")

    def test_reads_the_scheme_in_any_case(self):
        token = service.sign("team-a", int(time.time()) + 60, SECRET)
        self.assertEqual(self.ask("/games", team=None, Authorization=f"bearer  {token}")[0], 200)

    def test_needs_a_long_secret(self):
        with self.assertRaises(ValueError):
            service.Service(("127.0.0.1", 0), Path("."), b"short", "https://app.example")


if __name__ == "__main__":
    unittest.main()
