# Contract: Live scene (version 1)

A live match is an ordinary match folder of feature 006 whose frames arrive over time. Everything not listed here is as in
`specs/006-viewer-and-track-format/spec.md` (FR-001 to FR-004).

## `meta.json`

Same fields as feature 006 plus the block

```json
"live": {
  "version": 1,
  "segmentFrames": 5,
  "fps": 25,
  "startedAt": "2026-12-05T13:58:00Z",
  "status": "live",
  "units": ["U1", "U2"],
  "slots": { "a": 18, "b": 18, "referee": 3 },
  "avatars": { "synthetic": "figure:<team>", "personal": [ { "id": "…", "team": "a", "atlas": { "low": "assets/…", "standard": "assets/…" }, "params": "assets/…" } ] }
}
```

`entities` lists the fixed pool of slots (18 per team, 3 referees, the ball) so a slot index is stable for the whole match. The
viewer rejects a `live.version` with a higher major number than it knows.

## Segment (binary)

All numbers little-endian. One segment covers `segmentFrames` consecutive frames.

| Offset | Type | Content |
|---|---|---|
| 0 | 4 bytes | magic `MSLS` |
| 4 | u8 | version (1) |
| 5 | u8 | flags (bit 0: poses present) |
| 6 | u16 | frames in this segment (5; the last of a match may be fewer) |
| 8 | u32 | index of the segment |
| 12 | u32 | first frame number |
| 16 | u16 | entity count (slots + ball) |
| 18 | u16 | present-player count `p` |
| 20 | u8[p] | the slots of the players present in this segment |
| … | int16[frames][entities][3] | positions, scale 0.01 m, `-32768` = not captured (feature 006 FR-001) |
| … | uint8[frames][entities] | flag plane: bit 0 inferred, bit 1 late-corrected, bit 2 not tracked |
| … | int16[frames][p][20][3] | skeleton joints in millimetres relative to the player's position (feature 006 FR-002 and FR-003) |

Size at 25 Hz with 25 persons present: positions about 0.3 kB, flags 0.1 kB, poses about 3 kB per frame, so about 75 kB/s or 0.6 Mbit/s
before compression, below the 1.5 Mbit/s limit (SC-004). The WebSocket extension for per-message compression is used on the
fusion-to-relay and relay-to-viewer links; absent poses compress to almost nothing.

## Control messages (JSON text frames, same socket)

| `t` | Fields | When |
|---|---|---|
| `status` | `state` (`live`, `ended`), `units` (ids contributing), `coverage` (list of pitch zones with fewer than two units), `lightPoor` (boolean) | on change and every 5 s |
| `identity` | `slot`, `avatar` (id or null), `confidence`, `source` | when an assignment changes |
| `avatars` | the current `personal` list of `meta.live.avatars` | before kick-off, when an avatar becomes ready, and when consent withdrawal removes one (FR-028, FR-029); viewers release removed assets and use the synthetic avatar |
| `clock` | `serverTime`, `frame` | every 5 s, so the viewer can place itself in time |
| `end` | `frames` | when the match ends |

Avatar assets are not part of the stream. A personal avatar is an atlas (512 px, at most 100 kB, level low; 1024 px, at most 300 kB,
level standard) and a small parameter file (hair, skin tone, face, body measurements); the mesh is the template figure preset that the
viewer already has, so a squad of 40 stays under about 12 MB at the standard level. They are fetched once, with the session token, from the asset
paths in the relay contract.

## Consolidation after the match

Segments are joined by frame number into `tracks.bin` and pose chunks (`poses.chunkFrames` = 1500); missing frames get the sentinel; the
flag plane becomes `meta.live.flags` ranges; `live.status` becomes `ended`. The result passes the existing reader without change
(feature 006 FR-008) and is what feature 008's output is compared with (FR-023).

## Versioning

Adding a field is not a version change. A changed layout raises `version`; the relay stores segments as received, so old matches keep
their version and the viewer keeps a reader for each released version.
