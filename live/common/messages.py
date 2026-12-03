"""Unit <-> fusion messages (contracts/unit-protocol.md): MessagePack maps with a type `t` and a protocol version `v`."""
import math

import msgpack

PROTOCOL_VERSION = 1
MAX_MESSAGE_BYTES = 256 * 1024
MAX_PERSONS = 40
MAX_CROP_BYTES = 60 * 1024

# message type -> fields that must be present (besides `t` and `v`)
REQUIRED = {
    "hello": ("unit", "board", "software", "camera", "clock", "resume"),
    "result": ("seq", "frame", "time", "persons"),
    "health": (),
    "snapshot": ("id", "jpeg"),
    "crops": ("unit", "time", "items"),
    "event": ("kind", "time"),
    "ack": (),
    "control": ("cmd",),
    "config": (),
    "ballHint": ("time", "position"),
}


class MessageError(ValueError):
    """The message is malformed, of an unknown type, or breaks a limit."""


class MessageTooLarge(MessageError):
    pass


class VersionError(MessageError):
    pass


def _limit(msg):
    """Applies the content limits in place: at most MAX_PERSONS persons (most confident first), no crop over MAX_CROP_BYTES."""
    persons = msg.get("persons")
    if msg["t"] == "result":
        if not isinstance(persons, list) or any(not isinstance(person, dict) for person in persons):
            raise MessageError("result persons must be a list of maps")
        if len(persons) > MAX_PERSONS:
            for person in persons:
                confidence = person.get("conf", 0)
                if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not math.isfinite(confidence):
                    raise MessageError("person confidence must be a finite number")
            msg["persons"] = sorted(persons, key=lambda p: -p.get("conf", 0))[:MAX_PERSONS]
    if msg["t"] == "crops":
        items = msg["items"]
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise MessageError("crops items must be a list of maps")
        for item in items:
            jpeg = item.get("jpeg", b"")
            if not isinstance(jpeg, bytes):
                raise MessageError("crop jpeg must be bytes")
            if len(jpeg) > MAX_CROP_BYTES:
                raise MessageError(f"crop of {len(jpeg)} bytes is over the {MAX_CROP_BYTES} byte limit")


def _check(msg):
    if not isinstance(msg, dict):
        raise MessageError("a message is a map")
    kind = msg.get("t")
    if not isinstance(kind, str):
        raise MessageError("message type must be a string")
    if kind not in REQUIRED:
        raise MessageError(f"unknown message type {kind!r}")
    version = msg.get("v")
    if not isinstance(version, int):
        raise MessageError("missing protocol version")
    if version > PROTOCOL_VERSION:
        raise VersionError(f"protocol version {version} is newer than {PROTOCOL_VERSION}")
    missing = [name for name in REQUIRED[kind] if name not in msg]
    if missing:
        raise MessageError(f"{kind} lacks {', '.join(missing)}")
    _limit(msg)


def encode(msg):
    """Returns the MessagePack bytes of msg (version added when absent); raises MessageError or MessageTooLarge."""
    msg = dict(msg)
    msg.setdefault("v", PROTOCOL_VERSION)
    _check(msg)
    raw = msgpack.packb(msg, use_bin_type=True)
    if len(raw) > MAX_MESSAGE_BYTES:
        raise MessageTooLarge(f"message of {len(raw)} bytes is over {MAX_MESSAGE_BYTES}")
    return raw


def decode(raw):
    """Parses and checks raw bytes; more than MAX_PERSONS persons are cut down by confidence."""
    if len(raw) > MAX_MESSAGE_BYTES:
        raise MessageTooLarge(f"message of {len(raw)} bytes is over {MAX_MESSAGE_BYTES}")
    try:
        msg = msgpack.unpackb(raw, raw=False)
    except Exception as exc:        # msgpack raises several unrelated types for bad input
        raise MessageError(f"not a MessagePack message: {exc}") from exc
    _check(msg)
    return msg
