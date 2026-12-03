# Contract: Unit ⇄ Fusion protocol (version 1)

Transport: one WebSocket per unit, opened by the unit to `ws://<fusion>:<port>/unit`; the fusion server defaults to port 8781. Frames are MessagePack maps. Every message has
`t` (type) and the connection starts with `hello`. The protocol version is `v`; fusion refuses a higher major version.

## Unit → fusion

| `t` | Fields | Notes |
|---|---|---|
| `hello` | `v`, `unit`, `board`, `software`, `camera` (serial, size, fps), `calibration` (id or none), `clock` (unit time ns), `resume` (highest sent `seq`) | first message; fusion answers with `ack` |
| `result` | `seq`, `frame`, `time` (capture time, fusion-clock ns), `late` (bool), `persons[]`, `ball[]`, `exposureMs`, `gain` | one per analysed frame; `seq` rises by one per message |
| `health` | the Health record of data-model.md | every second |
| `snapshot` | `id`, `jpeg` (at most 240 kB, scaled to 1920 px) | only on request, for the ready check and drift check; leaves room for MessagePack framing within the 256 kB message limit |
| `crops` | `unit`, `time`, `items[]` (`trk`, `frame`, `box`, `facing`, `purpose`, `jpeg`) | cut-out images of persons for number reading and recognition (Phase C); each `jpeg` at most 60 kB; see Behaviour |
| `event` | `kind` (`mark`, `throttled`, `storageLow`, `batteryLow`), `time`, `detail` | `mark` answers the operator's flash mark |

`persons[]` item: `box` = `[x, y, w, h]` in pixels (uint16), `conf` (uint8, 0 to 255), `kp` = 17 × `[x, y, c]` in COCO order
(x, y uint16 in pixels, c uint8), `col` (uint8 wire value: 0 red, 1 green, 2 yellow, 255 = other; decode 255 as the feature 007 internal value `-1`) and `trk` (the unit-local track
number, the same one that `crops` use). `ball[]` item: `x`, `y`, `r` (radius in pixels), `conf`. A typical result is about 1 to 2 kB.

## Fusion → unit

| `t` | Fields | Notes |
|---|---|---|
| `ack` | `seq` (highest contiguous durably recoverable result) | every second and after `hello`; fusion advances `seq` only after each result and required recovery state are durable; the unit may then drop everything up to `seq` from its outbox |
| `control` | `cmd` (`start`, `stop`, `setExposure`, `snapshot`, `mark`), `args` | `start` and `stop` carry the shared start time so all units begin recording at the same moment |
| `config` | `analysisFps`, `crops[]`, `detector`, `thresholds` | tuning without a new deployment |
| `ballHint` | `time` (fusion-clock ns for the last fused position), `position` (3D pitch coordinates in metres), `predicted` (predicted position in metres) and `predictedAt` (fusion-clock ns) | sent up to 5 times per second while a fused ball estimate is available; units project `predicted` into the image and search nearby |

## Behaviour

- **Outbox**: the unit writes every `result` to a file-backed outbox before sending. It keeps at least 5 minutes (FR-006). Until the first fresh `ballHint`, the unit searches the full frame at a lower rate; after one arrives it prioritizes full-resolution crops near the projected predicted position. After a break it
  reconnects with exponential back-off (1 s to 30 s), sends `hello` with `resume`, and resends everything after the last `ack`, setting
  `late` for results older than 2 s.
- **Ordering**: fusion processes results by `time`, not by arrival; results older than 5 s are used only to correct recorded history, not
  the live frame.
- **Time**: the unit sets its clock from fusion's NTP service before `hello`. `time` is capture time on the fusion scale; the fixed
  capture delay of the camera is a unit setting measured with the flash test (R6).
- **Crops**: the unit tracks persons lightly (box overlap) to give each a local track number `trk`. Per track it sends at most one crop
  every 2 s, chosen by size and sharpness; a back crop (`facing` = `back`, `purpose` = `number`) when the keypoints show the person facing
  away and the person is at least 120 px tall. The average of results plus crops stays at or below 4 Mbit/s (FR-005); over that, the unit
  sends fewer and smaller crops before it drops results. Crops are not kept in the outbox: an old crop is not resent after a break.
- **Limits**: a MessagePack message over 256 kB, including framing, is rejected; more than 40 persons per result is truncated by confidence.
- **Errors**: `ack` with `error` = `version`, `unitUnknown` or `clockOff` (clock more than 100 ms away) closes the connection with the
  reason; the unit logs it and retries.
- **Security**: the local network is the operator's own router; fusion accepts only unit ids that the operator listed and a pre-shared
  key from the unit's configuration (not in git). Nothing but results, crops and health leaves the unit during a match, and only to the fusion laptop on the local network
  (FR-005).
