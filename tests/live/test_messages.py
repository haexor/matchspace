import unittest

import msgpack

from live.common import messages


def person(conf):
    return {"box": [1, 2, 3, 4], "conf": conf, "kp": [[0, 0, 0]] * 17, "col": 0, "trk": conf}


class MessageTests(unittest.TestCase):
    def test_round_trip_adds_version(self):
        raw = messages.encode({"t": "ack", "seq": 7})
        msg = messages.decode(raw)
        self.assertEqual(msg["t"], "ack")
        self.assertEqual(msg["seq"], 7)
        self.assertEqual(msg["v"], messages.PROTOCOL_VERSION)

    def test_unknown_type_is_refused(self):
        with self.assertRaises(messages.MessageError):
            messages.encode({"t": "nonsense"})
        with self.assertRaises(messages.MessageError):
            messages.decode(msgpack.packb({"t": "nonsense", "v": 1}))

    def test_missing_field_is_refused(self):
        with self.assertRaises(messages.MessageError):
            messages.encode({"t": "result", "seq": 1})

    def test_higher_major_version_is_refused(self):
        raw = msgpack.packb({"t": "ack", "v": messages.PROTOCOL_VERSION + 1, "seq": 1})
        with self.assertRaises(messages.VersionError):
            messages.decode(raw)

    def test_message_over_256_kb_is_refused(self):
        too_big = {"t": "snapshot", "id": 1, "jpeg": b"x" * (256 * 1024)}
        with self.assertRaises(messages.MessageTooLarge):
            messages.encode(too_big)
        with self.assertRaises(messages.MessageTooLarge):
            messages.decode(b"\x00" * (256 * 1024 + 1))

    def test_more_than_40_persons_keep_the_most_confident(self):
        persons = [person(c) for c in range(60)]
        msg = {"t": "result", "seq": 1, "frame": 1, "time": 1, "persons": persons}
        out = messages.decode(messages.encode(msg))
        self.assertEqual(len(out["persons"]), messages.MAX_PERSONS)
        self.assertEqual(min(p["conf"] for p in out["persons"]), 20)

    def test_truncation_also_applies_when_decoding(self):
        persons = [person(c % 250) for c in range(50)]
        raw = msgpack.packb({"t": "result", "v": 1, "seq": 1, "frame": 1, "time": 1, "persons": persons})
        self.assertEqual(len(messages.decode(raw)["persons"]), messages.MAX_PERSONS)

    def test_crop_over_60_kb_is_refused(self):
        item = {"trk": 1, "frame": 1, "box": [0, 0, 1, 1], "facing": "front", "purpose": "identity", "jpeg": b"x" * (60 * 1024 + 1)}
        with self.assertRaises(messages.MessageError):
            messages.encode({"t": "crops", "unit": "U1", "time": 1, "items": [item]})

    def test_crop_at_the_limit_passes(self):
        item = {"trk": 1, "frame": 1, "box": [0, 0, 1, 1], "facing": "front", "purpose": "identity", "jpeg": b"x" * (60 * 1024)}
        out = messages.decode(messages.encode({"t": "crops", "unit": "U1", "time": 1, "items": [item]}))
        self.assertEqual(len(out["items"][0]["jpeg"]), 60 * 1024)

    def test_garbage_is_refused(self):
        with self.assertRaises(messages.MessageError):
            messages.decode(b"\xc1\xc1")
        with self.assertRaises(messages.MessageError):
            messages.decode(msgpack.packb([1, 2]))


if __name__ == "__main__":
    unittest.main()
