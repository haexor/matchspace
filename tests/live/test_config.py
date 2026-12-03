import tempfile
import unittest
from pathlib import Path

from live.common import config


class ConfigTests(unittest.TestCase):
    def test_reads_the_variables_with_defaults(self):
        cfg = config.load_config({"LIVE_OPERATOR_KEY": "op-secret", "LIVE_RELAY_URL": "wss://relay.example"})
        self.assertEqual(cfg.operator_key, "op-secret")
        self.assertEqual(cfg.relay_url, "wss://relay.example")
        self.assertEqual(cfg.max_viewers, 500)
        self.assertIsNone(cfg.unit_key)

    def test_numbers_are_parsed(self):
        cfg = config.load_config({"LIVE_MAX_VIEWERS": "120", "LIVE_RELAY_PORT": "9001"})
        self.assertEqual(cfg.max_viewers, 120)
        self.assertEqual(cfg.relay_port, 9001)

    def test_bad_number_is_an_error(self):
        with self.assertRaises(config.ConfigError):
            config.load_config({"LIVE_MAX_VIEWERS": "many"})

    def test_empty_values_count_as_unset(self):
        cfg = config.load_config({"LIVE_OPERATOR_KEY": "", "LIVE_MAX_VIEWERS": ""})
        self.assertIsNone(cfg.operator_key)
        self.assertEqual(cfg.max_viewers, 500)

    def test_secrets_never_appear_in_text(self):
        cfg = config.load_config({"LIVE_OPERATOR_KEY": "op-secret", "LIVE_UNIT_KEY": "unit-secret"})
        for text in (repr(cfg), str(cfg), f"{cfg}"):
            self.assertNotIn("op-secret", text)
            self.assertNotIn("unit-secret", text)

    def test_require_names_the_missing_variable(self):
        cfg = config.load_config({})
        with self.assertRaises(config.ConfigError) as ctx:
            cfg.require("operator_key")
        self.assertIn("LIVE_OPERATOR_KEY", str(ctx.exception))

    def test_secret_file_inside_a_repository_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / ".git").mkdir(parents=True)
            key = repo / "key.txt"
            key.write_text("hunter2\n")
            with self.assertRaises(config.ConfigError):
                config.read_secret_file(key)

    def test_secret_file_outside_a_repository_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp) / "key.txt"
            key.write_text("hunter2\n")
            self.assertEqual(config.read_secret_file(key), "hunter2")


if __name__ == "__main__":
    unittest.main()
