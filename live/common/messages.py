"""Unit <-> fusion messages (contracts/unit-protocol.md): MessagePack maps with a type `t` and a protocol version `v`."""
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
    if msg["t"] == "result" and isinstance(persons, list) and len(persons) > MAX_PERSONS:
        msg["persons"] = sorted(persons, key=lambda p: -p.get("conf", 0))[:MAX_PERSONS]
    if msg["t"] == "crops":
        for item in msg["items"]:
            if len(item.get("jpeg", b"")) > MAX_CROP_BYTES:
                raise MessageError(f"crop of {len(item['jpeg'])} bytes is over the {MAX_CROP_BYTES} byte limit")


def _check(msg):
    if not isinstance(msg, dict):
        raise MessageError("a message is a map")
    kind = msg.get("t")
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
