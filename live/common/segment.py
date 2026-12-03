"""Live scene segment codec (contracts/live-scene.md): one segment holds up to 5 consecutive frames, all numbers little-endian."""
import struct
from dataclasses import dataclass

import numpy as np

MAGIC = b"MSLS"
VERSION = 1
SEGMENT_FRAMES = 5
MAX_SEGMENT_BYTES = 1024 * 1024
NOT_CAPTURED = -32768
POSITION_SCALE = 0.01          # metres per unit
JOINTS = 20
FLAG_INFERRED = 1
FLAG_LATE = 2
FLAG_NOT_TRACKED = 4
_HEADER = struct.Struct("<4sBBHIIHH")     # magic, version, flags, frames, index, first frame, entities, present players
_POSES_PRESENT = 1


class SegmentError(ValueError):
    pass


@dataclass
class Segment:
    index: int
    first_frame: int
    positions: np.ndarray            # (frames, entities, 3) metres; NaN = not captured
    flags: np.ndarray                # (frames, entities) uint8, FLAG_* bits
    slots: list                      # slots of the players present (also those that have poses)
    poses: np.ndarray | None = None  # (frames, len(slots), 20, 3) int16 millimetres relative to the player's position

    @property
    def frames(self):
        return self.positions.shape[0]

    @property
    def entities(self):
        return self.positions.shape[1]


def encode(seg):
    frames, entities = seg.positions.shape[:2]
    if not 1 <= frames <= SEGMENT_FRAMES:
        raise SegmentError(f"a segment holds 1 to {SEGMENT_FRAMES} frames, not {frames}")
    if seg.positions.shape != (frames, entities, 3) or seg.flags.shape != (frames, entities):
        raise SegmentError("positions and flags do not match")
    if len(seg.slots) > 255 or any(not isinstance(s, int) or isinstance(s, bool) or not 0 <= s <= 255 or s >= entities for s in seg.slots):
        raise SegmentError("slots must refer to entities in the segment, with at most 255 present players")
    pos = np.where(np.isnan(seg.positions), NOT_CAPTURED, np.clip(np.round(seg.positions / POSITION_SCALE), -32767, 32767)).astype("<i2")
    parts = [b"", bytes(seg.slots), pos.tobytes(), np.ascontiguousarray(seg.flags, dtype=np.uint8).tobytes()]
    flags = 0
    if seg.poses is not None:
        if seg.poses.shape != (frames, len(seg.slots), JOINTS, 3):
            raise SegmentError("poses do not match the frames and the present players")
        flags |= _POSES_PRESENT
        parts.append(np.clip(seg.poses, -32768, 32767).astype("<i2").tobytes())
    parts[0] = _HEADER.pack(MAGIC, VERSION, flags, frames, seg.index, seg.first_frame, entities, len(seg.slots))
    raw = b"".join(parts)
    if len(raw) > MAX_SEGMENT_BYTES:
        raise SegmentError(f"segment of {len(raw)} bytes is over {MAX_SEGMENT_BYTES}")
    return raw


def decode(raw):
    if len(raw) < _HEADER.size:
        raise SegmentError("segment is shorter than its header")
    magic, version, flags, frames, index, first_frame, entities, players = _HEADER.unpack_from(raw)
    if magic != MAGIC:
        raise SegmentError("not a live scene segment")
    if version > VERSION:
        raise SegmentError(f"segment version {version} is newer than {VERSION}")
    if not 1 <= frames <= SEGMENT_FRAMES:
        raise SegmentError(f"a segment holds 1 to {SEGMENT_FRAMES} frames, not {frames}")
    has_poses = bool(flags & _POSES_PRESENT)
    n_pos, n_flag, n_pose = frames * entities * 3, frames * entities, frames * players * JOINTS * 3
    expected = _HEADER.size + players + n_pos * 2 + n_flag + (n_pose * 2 if has_poses else 0)
    if len(raw) != expected:
        raise SegmentError(f"segment has {len(raw)} bytes, expected {expected}")
    at = _HEADER.size
    slots = list(raw[at:at + players])
    if any(slot >= entities for slot in slots):
        raise SegmentError("slots must refer to entities in the segment")
    at += players
    pos = np.frombuffer(raw, "<i2", n_pos, at).reshape(frames, entities, 3)
    at += n_pos * 2
    positions = np.where(pos == NOT_CAPTURED, np.nan, pos * POSITION_SCALE)
    seg_flags = np.frombuffer(raw, np.uint8, n_flag, at).reshape(frames, entities).copy()
    at += n_flag
    poses = np.frombuffer(raw, "<i2", n_pose, at).reshape(frames, players, JOINTS, 3).astype(np.int16) if has_poses else None
    return Segment(index, first_frame, positions, seg_flags, slots, poses)
