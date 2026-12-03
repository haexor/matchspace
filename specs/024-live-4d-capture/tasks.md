---

description: "Task list for Live 4D Match Capture"
---

# Tasks: Live 4D Match Capture

**Input**: Design documents from `specs/024-live-4d-capture/` (plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md)

**Prerequisites**: plan.md, spec.md (clarified 2026-12-03), research.md R1 to R18

**Tests**: Included. The project constitution requires tests with every behaviour change, in files separate from production code:
Python tests in `tests/live/test_<module>.py` (`unittest`, no pytest), viewer tests as `*.test.ts` next to the module (Vitest). Write
each test first and see it fail.

**Organization**: Tasks are grouped by user story. Story order is the spec's priority order and the plan's phases:
US1 = Phase A, US2 = Phase B, US3 = Phase C, US4 = Phase D, US5 = Phase E.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1 to US5, only in story phases
- All paths are relative to the repository root

## Notes for every task that adds a new named function, module or command

- Run `graphify query "<intent>"` first and prefer extending an existing candidate (constitution: graphify-first authoring). Candidates
  found at planning: `tools/detection_ground.py`, `tools/team_detect.py`, `tools/body_colour.py`, `tools/pose_limits.py`,
  `tools/scene_fill.py`, `tools/ball_physics.py`, `tools/ball_gapfill.py`, `tools/jersey_reader.py`, `tools/atomic_write.py`,
  `tools/veo_camera.py`, `web/app/lib/scene/track.ts`, `web/app/lib/scene/quality.ts`.
- Units run on edge boards and MUST NOT import from `tools/`; only `live/fusion`, `live/eval` and `live/enrol` may reuse `tools/`
  functions (plan: Structure Decision).
- Files stay at 500 lines or less. Code, file names, switches and data values are English; viewer texts go through i18n (de and en).
- No local absolute paths, no secrets, no references to tools or models used to write the code, in any committed file.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Directory skeleton, requirement sets, configuration names

- [x] T001 Create the package skeleton `live/{common,unit,calib,fusion,enrol,relay,eval}/__init__.py` (the per-role requirement sets are the extras of T002, so no `requirements` package) and `tests/live/__init__.py` per plan.md Project Structure
- [x] T002 [P] Write `live/pyproject.toml` with pinned optional-dependency extras per role (`unit`, `fusion`, `relay`, `enrol`, `eval`) (R16, plan Technical Context; the constitution asks for `pyproject.toml` in distributable projects); a board extra is added by T028
- [x] T003 [P] Add the variable names `LIVE_OPERATOR_KEY`, `LIVE_UNIT_KEY`, `LIVE_RELAY_URL`, `LIVE_RELAY_DATA`, `LIVE_RELAY_PORT`, `LIVE_MAX_VIEWERS` (default 500) to `.env.example` without values (contracts/relay.md, contracts/unit-protocol.md)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared types and codecs that every story uses

**⚠️ CRITICAL**: No story work can begin until this phase is complete

- [x] T004 [P] Unit protocol messages in `live/common/messages.py` with tests in `tests/live/test_messages.py`: `hello`, `result`, `health`, `snapshot`, `crops`, `event`, `ack`, `control`, `config` as MessagePack maps with `t` and `v` (contracts/unit-protocol.md); reject a message over 256 kB; truncate more than 40 persons per result by confidence; reject a higher major `v`; refuse a `crops` item over 60 kB
- [x] T005 [P] Time base in `live/common/timebase.py` with tests in `tests/live/test_timebase.py`: UTC nanoseconds, per-unit offset and drift model fitted from two marks, conversion unit time to fusion time (data-model.md Unit.clock)
- [x] T006 [P] Frame-source interface in `live/common/frame_source.py` with tests in `tests/live/test_frame_source.py`: one interface, two sources (V4L2 camera, recorded file for replay); each frame carries a number and a capture time; the test builds a small synthetic video itself
- [x] T007 [P] Configuration loader in `live/common/config.py` with tests in `tests/live/test_config.py`: reads the `LIVE_*` variables, refuses to read secrets from files in the repository, never prints a secret
- [x] T008 [P] Live scene segment codec in `live/common/segment.py` with tests in `tests/live/test_segment.py`: encode and decode exactly as contracts/live-scene.md (magic `MSLS`, version 1, `segmentFrames` 5, positions int16 scale 0.01 with `-32768` for not captured, flag plane bit 0 inferred, bit 1 late-corrected, bit 2 not tracked, poses int16 in millimetres, present-player slot list); round trip, sentinel, shorter last segment, size under 1 MB
- [x] T009 [P] Atomic file writes and rotating files for units in `live/common/files.py` with tests in `tests/live/test_files.py` (the unit must not import `tools/atomic_write.py`)
- [x] T010 [P] Health record and warning rules in `live/common/health.py` with tests in `tests/live/test_health.py`: fields `batteryPercent`, `batteryMinutesLeft`, `storageFreeGB`, `temperatureC`, `analysisFps`, `droppedFrames`, `outboxSeconds`, `linkRttMs`; warn at battery below 20 %, storage below 10 GB, temperature above the board's throttle point minus 5 °C, analysis below 10 fps, outbox above 60 s; unit lost after 10 s without a record (data-model.md)

**Checkpoint**: Foundation ready — story work can begin

---

## Phase 3: User Story 1 - Record and evaluate with two units (Priority: P1) 🎯 MVP

**Goal**: Two self-contained units record a match with a common time axis; an evaluation report says how well players, ball and keypoints
are found, how accurate two-camera 3D positions are, and which edge board is fast enough (spec story 1, SC-001, SC-002, SC-005, SC-006, SC-009).

**Independent Test**: Record one 90-minute home match with two units, run `python -m live.eval report` per candidate board, and read
`python -m live.eval compare` (quickstart.md Phase A).

### Implementation for User Story 1

- [x] T011 [P] [US1] UVC capture in `live/unit/capture.py` with tests in `tests/live/test_capture.py` (fake device): MJPEG 3840×2160 at 30 frames/s, exposure about 1/500 s (exposure unit 0.1 ms, range 1 to 66 ms) and gain fixed through UVC controls, automatic white balance left on (R2)
- [x] T012 [P] [US1] Recorder in `live/unit/recorder.py` with tests in `tests/live/test_recorder.py`: copy the MJPEG frames unchanged into Matroska (no re-encoding) and write a frame-time index (frame number, capture time); the test measures missing time and fails over 1 s in a 90-minute simulated run (SC-002)
- [x] T013 [US1] Unit `record` command in `live/unit/__main__.py` and the boot service `live/unit/systemd/live-unit-record.service` (contracts/cli.md: `python -m live.unit record --device DEV --out DIR --unit-id ID [--fps 30]`); restart on failure; depends on T011, T012
- [x] T014 [P] [US1] Flash and clock mark detector in `live/eval/flash.py` with tests in `tests/live/test_flash.py`: finds the flash or running-clock frames at the start and end of a recording and returns offset and drift between two units (R6)
- [x] T015 [P] [US1] Lens intrinsics in `live/calib/intrinsics.py` with tests in `tests/live/test_intrinsics.py` (synthetic checkerboard images): matrix, distortion, RMS in pixels, stored per camera serial (data-model.md Intrinsics)
- [x] T016 [P] [US1] Extrinsics from pitch lines and goal posts in `live/calib/extrinsics.py` with tests in `tests/live/test_extrinsics.py` (synthetic pitch projected through a known camera): perspective-n-point with a pinhole and radial distortion; generalise the line detector of `tools/veo_camera.py` (graphify first), do not import it on a unit
- [x] T017 [US1] Calibration report and verdict in `live/calib/report.py` and command `live/calib/__main__.py` with tests in `tests/live/test_calib_report.py`: lines found against expected, median and 90th-percentile deviation in pixels; verdict `ok` when the median is at most 3 px and the 90th percentile at most 8 px at 3840 px width, otherwise `weak` or `failed`; exit code 3 when `failed` (contracts/cli.md); depends on T015, T016
- [x] T018 [P] [US1] Detector interface and ONNX Runtime backend in `live/unit/detector.py` with tests in `tests/live/test_detector.py` (stub model): persons with box, confidence and 17 COCO keypoints, ball candidates; backend chosen by a switch so TensorRT or RKNN can be added (R1, R3)
- [x] T019 [P] [US1] Candidate model set for the harness in `live/eval/models.py` with tests in `tests/live/test_eval_models.py`: the YOLO11 family and `yolo11x-pose` already used by the repository, plus an RT-DETR-class detector and an RTMPose-class pose model; each entry records its licence for the decision in T028 (R3)
- [x] T020 [US1] Robust triangulation in `live/fusion/triangulate.py` with tests in `tests/live/test_triangulate.py` (synthetic two-view and six-view points with noise and outliers): DLT with RANSAC from at least two calibrated views, returns point and reprojection error; used by evaluation now and by fusion in T040 and T041; depends on T017
- [x] T021 [P] [US1] Reference file loader in `live/eval/reference.py` with tests in `tests/live/test_eval_reference.py`: known pitch coordinates (pitch markings, a person on marked positions) with times
- [x] T022 [US1] Evaluation metrics in `live/eval/metrics.py` with tests in `tests/live/test_eval_metrics.py` (synthetic ground truth): detection rate by distance band, ball rate, keypoint rate, 3D error (median and 90th percentile) against the references, time offset between units; depends on T014, T020, T021
- [x] T023 [P] [US1] Board benchmark in `live/eval/bench.py` with tests in `tests/live/test_bench.py` (fake sensors): frames per second, power draw where the board exposes it, temperature over a 90-minute run, throttling detection, and the CPU cost of encoding person crops (SC-006)
- [x] T024 [US1] Evaluation report and compare commands in `live/eval/report.py` and `live/eval/__main__.py` with tests in `tests/live/test_eval_report.py`: `report` writes the EvaluationReport from the same 90-minute run (data-model.md) and exits 3 when SC-005 or SC-006 is missed, `compare` prints one line per board (contracts/cli.md); depends on T018, T019, T022, T023
- [x] T025 [P] [US1] Hardware reference in `docs/live-capture/hardware.md` from research.md R17: camera and 8 to 11 mm M12 lens, edge board, SSD, battery for 2.5 hours at 15 to 20 W (74 to 99 Wh), 5 m mast with guy lines, travel router, mobile uplink router; mark prices as estimates; add a section on the enrolment area with its own capture equipment (cameras of the owner's choice, plain backdrop, diffuse light, battery) and the photo requirements of the avatar build (person at least 1080 px high, front and back, arms slightly away from the body; confirmed in T068)
- [x] T026 [US1] Set-up-on-the-day guide in `docs/live-capture/README.md`: mast placement outside the lines, router outside the pitch, time service, flash test, ready check, ending a recording; target 30 minutes for two people (SC-001)
- [ ] T027 [US1] Pilot recording of a home match with two units and evaluation on every candidate board (quickstart.md Phase A); write the numbers and the report summary into `specs/024-live-4d-capture/checks.md` and list what failed; also record the set-up time of two people (SC-001) and, with `iperf3`, the throughput between the router and every unit position for results plus crops (up to 4 Mbit/s per unit)
- [ ] T028 [US1] Decision record `docs/adr/0004-edge-board-choice.md` with the evaluation result, the chosen board and why (R1 rule, SC-009), and add the extra for the chosen board to `live/pyproject.toml`; the owner accepts the report before US2 starts

**Checkpoint**: Two synchronised, calibrated recordings and a board decision exist; story 1 delivers value on its own

---

## Phase 4: User Story 2 - Live scene from two units to any viewer (Priority: P2)

**Goal**: The two units analyse their own picture, the laptop fuses the results, the relay serves the live scene, and a viewer plays it
from any viewpoint within 3 s (spec story 2, FR-004 to FR-019, FR-033 to FR-036, SC-003 to SC-008, SC-015).

**Independent Test**: Replay mode first (quickstart.md Phase B steps 1 to 3), then a 90-minute two-unit match with a viewer at home and one
on a phone.

### Unit analysis and link

- [ ] T029 [P] [US2] Analyser in `live/unit/analyser.py` with tests in `tests/live/test_analyser.py` (stub detector): frame to `UnitResult` with persons (box, 17 keypoints, colour class) and ball candidates; takes every frame it can keep up with; reports `analysisFps` (FR-004, SC-006)
- [ ] T030 [P] [US2] Colour class per person in `live/unit/colour.py` with tests in `tests/live/test_colour.py`: internal values 0 red, 1 green, 2 yellow, -1 other as in feature 007; encode `other` as wire value 255 per contracts/unit-protocol.md; reimplement the idea of `tools/body_colour.py` without importing it
- [ ] T031 [P] [US2] Crop strategy in `live/unit/crops.py` with tests in `tests/live/test_crops.py`: scaled full frame plus a second pass on crops of the far half of the pitch from the calibration; ball detected in full-resolution crops near the latest `ballHint` from fusion, plus a full-frame pass at a lower rate until the first hint arrives (R4)
- [ ] T032 [US2] Outbox in `live/unit/outbox.py` with tests in `tests/live/test_outbox.py`: write each `result` to disk before sending, keep at least 5 minutes, resend everything after the last `ack`, set `late` for results older than 2 s, survive a restart (FR-006)
- [ ] T033 [US2] Unit client in `live/unit/client.py` with tests in `tests/live/test_unit_client.py` (fake fusion server): WebSocket, `hello` with `resume`, exponential back-off 1 s to 30 s, `ack` handling, `control` commands `start`, `stop`, `setExposure`, `snapshot`, `mark`, `config`; sends `event` messages (`mark`, `throttled`, `storageLow`, `batteryLow`); refuses to send anything but results, crops and health during a match (FR-005); depends on T032
- [ ] T034 [P] [US2] Unit health reporter in `live/unit/health.py` with tests in `tests/live/test_unit_health.py`: reads battery, storage, temperature, outbox and link, sends a record every second (T010); when storage is below 10 GB or the battery below 10 % it lowers the analysis rate first and never the recording (spec edge cases)
- [ ] T035 [US2] Unit `run` and `replay` commands in `live/unit/__main__.py` and `live/unit/systemd/live-unit-run.service` (contracts/cli.md); `replay` feeds a recorded video through the same analysis; depends on T029, T033, T034

### Calibration during the match

- [ ] T036 [P] [US2] Drift check in `live/calib/drift.py` with tests in `tests/live/test_drift.py`: every 30 s compare current line positions with the calibration, close the validity range and flag the unit and time range on a change (FR-010, data-model.md Calibration.drift)
- [ ] T036a [P] [US2] Recalibration in `live/calib/recalibrate.py` with tests in `tests/live/test_recalibrate.py`: while a unit is flagged re-estimate its extrinsics from the pitch lines, give the verdict, and mark the unit usable again when it is `ok`; fusion excludes the unit meanwhile (FR-010, T045); depends on T017, T036

### Fusion

- [ ] T037 [P] [US2] Unit receiver in `live/fusion/receiver.py` with tests in `tests/live/test_receiver.py`: WebSocket server at `/unit`, accepts only listed unit ids with the pre-shared key, `ack` every second, closes with `version`, `unitUnknown` or `clockOff` (clock more than 100 ms off), orders results by capture time, uses results older than 5 s only to correct history; receives `crops` and hands them to T070a and T070b; the socket server does no heavy computation (constitution: no CPU-heavy work on the event loop)
- [ ] T038 [P] [US2] Offsets in `live/fusion/offsets.py` with tests in `tests/live/test_offsets.py` (synthetic offset): start from the flash marks (T014), refine during the match by minimising reprojection error on ball and well-seen players, report the residual (FR-008)
- [ ] T039 [US2] Ground position and association in `live/fusion/association.py` with tests in `tests/live/test_association.py`: ground point from the lowest keypoints through each unit's calibration, assignment across units in the pitch plane (Hungarian), motion model across time; a player seen by two units appears once (spec edge case); depends on T020
- [ ] T040 [US2] Skeleton in `live/fusion/skeleton.py` with tests in `tests/live/test_skeleton.py`: robust triangulation of 2D keypoints from at least two units; with one unit, fit the pose to the ground position under the joint limits of `tools/pose_limits.py`; every skeleton passes limb lengths, joint limits and the speed limit, no placeholder bodies (FR-012); depends on T020, T039
- [ ] T041 [P] [US2] Ball in `live/fusion/ball.py` with tests in `tests/live/test_fusion_ball.py`: ray intersection from two units; with one unit, intersect with the flight physics of `tools/ball_physics.py`; without evidence the ball is `notTracked`, never at an impossible position (FR-011, edge cases); depends on T020
- [ ] T042 [US2] Gap rules in `live/fusion/gaps.py` with tests in `tests/live/test_gaps.py`: a briefly unseen player or ball stays in the scene, marked `inferred`, following `tools/scene_fill.py` and `tools/ball_gapfill.py`; nothing vanishes or reappears elsewhere (FR-014)
- [ ] T043 [P] [US2] On-pitch filter in `live/fusion/pitch_filter.py` with tests in `tests/live/test_pitch_filter.py`: pitch polygon plus the role cue of `tools/team_detect.py`; referees get slots, substitutes, coaches and spectators are dropped (FR-015)
- [ ] T044 [US2] Slot pool in `live/fusion/slots.py` with tests in `tests/live/test_slots.py`: fixed pool of 18 slots per team, 3 referees and the ball (`meta.live.slots`), stable slot per track, team from the colour class (FR-013)
- [ ] T045 [US2] Fusion scheduler in `live/fusion/pipeline.py` with tests in `tests/live/test_pipeline.py` (replayed results): 40 ms slots at 25 Hz, wait at most 300 ms for the slowest unit, late results correct the next slots; the computation runs in a worker process fed by a queue, not on the socket event loop; units whose calibration is flagged (T036a) are excluded; depends on T037 to T044
- [ ] T046 [US2] Scene writer in `live/fusion/scene_writer.py` with tests in `tests/live/test_scene_writer.py`: `meta.json` with the `live` block and `live/seg-<index>.bin` per contracts/live-scene.md, written atomically; keeps the complete live scene locally (FR-017, FR-036); depends on T008, T045
- [ ] T046a [US2] Fusion restart in `live/fusion/state.py` with tests in `tests/live/test_state.py`: durably record every accepted result before advancing its `ack`; checkpoint the slots, identity assignments and last segment index every 5 s; after a restart recover acknowledged results from durable state and catch up from the units' outboxes (spec edge case: the laptop restarts); depends on T046
- [ ] T047 [US2] Uplink in `live/fusion/uplink.py` with tests in `tests/live/test_uplink.py` (fake relay): publisher socket, backlog and catch-up after a break, lowers the update rate before it stops, average at most 1.5 Mbit/s (FR-016, FR-017, SC-004); depends on T046
- [ ] T048 [US2] Operator API in `live/fusion/operator_api.py` with tests in `tests/live/test_operator_api.py`: units with Health records, ready check with snapshot and calibration verdict, start and stop all units with a shared start time, flash mark, share link and QR data, rotate password, end match, end viewer access, uplink status; local token printed at start (contracts/viewer.md); a `failed` unit blocks going live unless accepted explicitly; depends on T017, T037
- [ ] T049 [US2] Fusion `run` command in `live/fusion/__main__.py` (contracts/cli.md: `python -m live.fusion run --match ID --units U1,U2 --relay URL [--unit-port N] [--local-only] [--data DIR]` (unit server defaults to port 8781)); depends on T045 to T048

### Relay

- [ ] T050 [P] [US2] Relay access in `live/relay/access.py` with tests in `tests/live/test_relay_access.py`: generate a password shown once on match creation or rotation, return the new password in that response, store only a salted scrypt hash, wrong passwords slowed down 1 s doubling to 5 min per address with reset after success, session token random 128-bit kept in memory, rotation returns the new plaintext only in its response, invalidates all sessions within 60 s; end-access also closes existing sessions and blocks new viewers, while ending a match permits replay re-authentication (FR-033, FR-034)
- [ ] T051 [P] [US2] Relay storage in `live/relay/storage.py` with tests in `tests/live/test_relay_storage.py`: write each segment to disk before forwarding, index by segment number, resume from the highest index (contracts/relay.md)
- [ ] T052 [US2] Relay server and command in `live/relay/server.py` and `live/relay/__main__.py` with tests in `tests/live/test_relay_server.py`: operator API (create match, rotate password, end match, end viewer access, delete ended match, avatar removal and upload), publisher socket, viewer socket (`auth` within 5 s, `ok`, `denied` with close code 4401, newest segments then live stream, `seek` only after the match, slow viewer closed with 4429, segment at most 1 MB, control message at most 16 kB, viewer cap `LIVE_MAX_VIEWERS`), `/healthz`; a test scans the logs and fails if a password or message body appears; refuses viewer and publisher connections that did not arrive over TLS (forwarded protocol header) except on loopback (FR-037); depends on T050, T051
- [ ] T053 [P] [US2] Container description in `live/relay/Dockerfile` for the operator's server (deployment itself is outside this repository)
- [ ] T053a [P] [US2] Deployment note in `docs/live-capture/relay-deployment.md`: TLS-terminating reverse proxy in front of the relay, public ports `https` and `wss` only, forwarded-protocol header, certificate renewal, the `LIVE_*` variables (FR-037, contracts/relay.md)

### Viewer

- [ ] T054 [P] [US2] Segment reader in `web/app/lib/live/segment.ts` with `web/app/lib/live/segment.test.ts`: reads the layout of contracts/live-scene.md, rejects a higher major `live.version`, shares int16 scales with `web/app/lib/scene/track.ts`
- [ ] T054a [P] [US2] Contract test with shared fixtures: `tests/live/fixtures/segment-*.bin` written by `live/common/segment.py` (T008) and read by `web/app/lib/live/segment.contract.test.ts`; both fail if the layout of contracts/live-scene.md changes on one side only; depends on T008, T054
- [ ] T055 [P] [US2] Jitter buffer in `web/app/lib/live/jitter.ts` with `web/app/lib/live/jitter.test.ts`: renders a fixed delay behind the newest segment (default 1 s), interpolates, shrinks while full and grows when dry
- [ ] T056 [P] [US2] Socket client in `web/app/lib/live/client.ts` with `web/app/lib/live/client.test.ts`: first message `{t:"auth", pw}`, states `connecting`, `needPassword`, `denied`, `live`, `delayed` (no segment for 2 s), `reconnecting`, `ended`, `full`; reads the password from the address fragment `#pw=` and removes it from the address bar; refuses an unencrypted `ws://` connection except on localhost (FR-037) (contracts/viewer.md)
- [ ] T057 [P] [US2] Status model in `web/app/lib/live/status.ts` with `web/app/lib/live/status.test.ts`: units contributing, coverage hint, poor-light note (FR-019), fed by the flags of T057a
- [ ] T057a [P] [US2] Quality flags in `live/fusion/quality.py` with tests in `tests/live/test_quality.py`: coverage is poor where a 5 m by 5 m area is seen by fewer than two units for more than 2 s; light is poor when the detection confidence stays below one half for 10 s (FR-019 starting values); both are sent in the `status` message (data-model.md Status flags)
- [ ] T058 [P] [US2] Level-of-detail controller in `web/app/lib/live/lod.ts` with `web/app/lib/live/lod.test.ts`: drop one level above 33 ms mean over 5 s, may rise below 20 ms for 30 s, override by `quality=low|standard|high`; uses `web/app/lib/scene/frame-meter.ts` and `quality.ts` (FR-035)
- [ ] T059 [US2] Live track adapter in `web/app/lib/live/live-track.ts` with `web/app/lib/live/live-track.test.ts`: feeds the existing match scene from live segments through the interface of `web/app/lib/scene/track.ts` (graphify first); synthetic figure of the team kit for every slot; depends on T054, T055
- [ ] T060 [US2] Page `web/app/pages/live.vue` with `web/app/components/live/StatusBar.vue` and `PasswordForm.vue`, and texts `live.*` in `web/i18n/locales/de.json` and `en.json` (contracts/viewer.md): password form when the fragment is absent or wrong, free, follow, first-person and top views as on `/`, status bar, no rewind during the match, `<html data-frame-ms>`; does not touch `web/app/pages/index.vue`; depends on T056 to T059
- [ ] T061 [US2] Operator console `web/app/pages/operator.vue` with `web/app/components/live/UnitList.vue`, `ReadyCheck.vue`, `ShareLink.vue` (QR from a small pinned library whose licence is checked in this task), `UplinkStatus.vue`, and texts `operator.*` in `web/i18n/locales/de.json` and `en.json`: units with warnings, ready check, start and stop all, flash mark, share, rotate and end, uplink (contracts/viewer.md); a unit missing for 10 s turns red (SC-008); depends on T048

### Integration and pilot

- [ ] T062 [US2] Replay integration test in `tests/live/test_integration_replay.py`: relay on loopback, fusion, two `replay` units and the Python codec of T008 as the viewer-side reader; asserts first segment within 5 s, a restart of fusion resumes at the last segment (T046a), a four-minute unit outage loses nothing in the recording and the scene catches up within 60 s, password rotation and end-access close sessions within 60 s, match end permits authenticated replay, and deletion removes an ended match; depends on T035, T049, T052
- [ ] T063 [P] [US2] Latency measurement in `live/eval/latency.py` with tests in `tests/live/test_latency.py`: reads an on-screen clock from camera frames and the viewer screenshot (`tools/viewer_shot.py`) and reports delay typical and at the 95th percentile (SC-003)
- [ ] T064 [US2] Pilot: 90-minute two-unit live match with a viewer at home and one on an average phone (quickstart.md Phase B step 4); record SC-003 to SC-008 and SC-015, the data rate per unit (FR-005) and the position error against reference points (SC-005, T021) in `specs/024-live-4d-capture/checks.md`; the owner judges before US3 starts

**Checkpoint**: A live, password-protected 4D scene with synthetic avatars from any viewpoint, on two units

---

## Phase 5: User Story 3 - Personal avatars from a one-time enrolment (Priority: P2)

**Goal**: Each player is measured once next to the pitch; live shows the personal avatar where consent and a good identification exist,
the synthetic one everywhere else (spec story 3, FR-026 to FR-032, SC-011 to SC-014).

**Independent Test**: Enrol a squad, run a live match or a replay, check the right avatars, the synthetic fallback and the deletion rules
(quickstart.md Phase C).

- [ ] T065 [P] [US3] Records and consent in `live/enrol/records.py` with tests in `tests/live/test_enrol_records.py`: EnrolmentRecord per data-model.md with consent `recorded | withdrawn`, `givenBy` `player | guardian`, avatar states `captured → building → built → accepted → published`, a failed build returns to `captured`; only `accepted` avatars are published; publishing needs consent `recorded`; the newest valid record is used (FR-028, FR-032); stored under `data/work/enrol/`, git-ignored
- [ ] T065a [P] [US3] Person crops on the unit in `live/unit/person_crops.py` with tests in `tests/live/test_person_crops.py`: a light local tracker gives each person a track number `trk`; per track at most one crop every 2 s, chosen by size and sharpness; a back crop (`facing` back, `purpose` number) when the keypoints show the person facing away and the person is at least 120 px tall; each JPEG at most 60 kB; results plus crops stay within an average of 4 Mbit/s per unit, fewer and smaller crops before results are dropped (FR-005, contracts/unit-protocol.md)
- [ ] T066 [P] [US3] Retention in `live/enrol/retention.py` with tests in `tests/live/test_enrol_retention.py` (dated test files): delete raw images as soon as the avatar is accepted and "at the latest 7 days after enrolment"; withdrawal removes avatar and identification data "within 24 hours"; `python -m live.enrol retention [--dry-run]` (SC-014)
- [ ] T067a [P] [US3] Image intake in `live/enrol/intake.py` with tests in `tests/live/test_enrol_intake.py`: accept the front and back images from any camera of the enrolment area as uploads or file imports (`python -m live.enrol import --record ID --front FILE --back FILE`); check that both exist, the person is at least 1080 px high and the number is visible; reject with a reason otherwise; the match units are not used (FR-026, FR-027)
- [ ] T067 [US3] Enrolment service in `live/enrol/server.py` with tests in `tests/live/test_enrol_server.py`: sessions per player, front and back image intake (T067a), number and team, consent entry, status; served by the fusion node on the local network; depends on T065, T067a
- [ ] T068 [US3] Avatar build driver in `live/enrol/build.py` with tests in `tests/live/test_enrol_build.py` (stubs): calls `tools/photo_ai.py`, `tools/looks_from_photo.py` and the template build with the front and back images, keeps the operator's accept step; `python -m live.enrol build|accept|withdraw` (contracts/cli.md); depends on T065, T066
- [ ] T069 [P] [US3] Identification data in `live/enrol/identification.py` with tests in `tests/live/test_identification.py`: a compact appearance vector from the front and back views plus a version, computed before the raw images are deleted; choose and record the descriptor in research.md R9; the laptop computes the same descriptor from live crops (T070a)
- [ ] T070a [P] [US3] Appearance on the laptop in `live/fusion/appearance.py` with tests in `tests/live/test_appearance.py`: compute the same appearance vector as T069 from live crops on the laptop GPU, per unit-local track; crops are processed and discarded, never stored (FR-024); stay within the laptop GPU budget measured in T076 and T078; depends on T069
- [ ] T070b [P] [US3] Shirt numbers on the laptop in `live/fusion/numbers.py` with tests in `tests/live/test_numbers.py`: read numbers from back crops with `tools/jersey_reader.py`, aggregate the readings per track over time with a confidence, and keep a number once it is readable (research.md R9)
- [ ] T070 [US3] Identity matching in `live/fusion/identity.py` with tests in `tests/live/test_identity.py` (replayed tracks with known truth): score from appearance distance (T070a), team colour and, where readable, the aggregated number (T070b); best matching with a confidence; confidence below 70 gives no assignment, the synthetic avatar and a flag; an assignment follows the track; an operator assignment holds until changed and is written to the match (FR-030); the test measures SC-012 (correct at least 95 % of the time, wrong at most 1 %); depends on T044, T069, T070a, T070b
- [ ] T071 [US3] Avatar publishing in `live/enrol/publish.py` and the relay asset calls in `live/relay/server.py` (`PUT /api/matches/<id>/assets/<avatarId>/<file>`, `DELETE /api/avatars/<avatarId>`, `GET /assets/...` with a session token bound to the same match id) with tests in `tests/live/test_enrol_publish.py` and `tests/live/test_relay_assets.py`: avatars uploaded and the `avatars` message sent before kick-off, nothing but poses during the match (FR-029, SC-013), withdrawal removes the asset and broadcasts the updated `avatars` list so viewers release the loaded asset and fall back to the synthetic avatar; depends on T052, T068
- [ ] T072 [P] [US3] Viewer avatar loader in `web/app/lib/live/avatars.ts` with `web/app/lib/live/avatars.test.ts`: fetch assets with the session token in the background, synthetic figure until ready, swap without a visible jump on `identity` messages, flagged entities stay synthetic, never freeze the view while loading (FR-020, FR-035); depends on T059
- [ ] T072a [US3] Per-avatar atlas in `web/app/lib/scene/avatar-look.js` with its test: accept an avatar atlas (512 px up to 100 kB for level low, 1024 px up to 300 kB for standard) and a parameter file next to the template figure preset (graphify first; contracts/live-scene.md, data-model.md EnrolmentRecord.avatar); depends on T072
- [ ] T073 [US3] Enrolment page `web/app/pages/enrol.vue` with `web/app/components/live/Enrol*.vue` and texts `enrol.*` in `web/i18n/locales/de.json` and `en.json` (contracts/viewer.md): team and number, consent (who gave it, the operator confirms), front view, back view with the number visible, review and retake, list of records with avatar state and buttons accept, enrol again, withdraw; count of records without consent or accepted avatar; depends on T067, T068
- [ ] T074 [US3] Flags panel in `web/app/components/live/FlagList.vue` and the matching endpoint in `live/fusion/operator_api.py` with tests: entities with uncertain identity, candidates by score, assign or keep synthetic, correction applies at once and to the refined version (FR-030); depends on T048, T070
- [ ] T075 [P] [US3] Privacy guide in `docs/live-capture/privacy.md`: consent wording template (the operator confirms consent was given, guardian for minors; the wording names the processing by the external image-AI service that builds the avatars; enrol the day before the match if possible), what is stored where, retention 7 days and 24 hours, how to withdraw, password handling
- [ ] T076 [US3] Dry run: enrol a squad of 20, time each player (3 minutes or less, 45 minutes for the squad, SC-011), publish before kick-off, replay a match, withdraw one player, run retention on dated files; write results into `specs/024-live-4d-capture/checks.md`; the owner judges the avatars

**Checkpoint**: Live shows personal avatars with consent, synthetic ones otherwise, and deletes by the rules

---

## Phase 6: User Story 4 - Whole pitch with six units (Priority: P3)

**Goal**: Six units cover every pitch zone with at least two units, identities hold across zones, and the scene survives a lost unit
(spec story 4).

**Independent Test**: Quickstart.md Phase D on the pitch; simulated six-unit scenes in tests first.

- [ ] T077 [P] [US4] Coverage in `live/fusion/coverage.py` with tests in `tests/live/test_coverage.py`: pitch zones seen by fewer than two units from the calibrations, shown in the ready check and in `status.coverage` (the basic flag already comes from T057a; this task adds the six-unit layout view)
- [ ] T078 [US4] Six-unit handling in `live/fusion/association.py` and `live/fusion/pipeline.py` with tests in `tests/live/test_six_units.py` (simulated scenes): players crossing zones keep identity and avatar, no duplicates or jumps, a lost unit leaves the scene running; fusion compute stays within the 40 ms slot budget on the laptop; depends on T039, T045, T070
- [ ] T079 [US4] Coverage hint and lost-unit display in `web/app/components/live/StatusBar.vue` and `web/app/components/live/UnitList.vue` with tests; texts in the `live.*` and `operator.*` keys
- [ ] T080 [US4] Field test with six units (quickstart.md Phase D); record coverage, identity holds and the outage in `specs/024-live-4d-capture/checks.md`

---

## Phase 7: User Story 5 - Refined replay replaces the live model (Priority: P3)

**Goal**: After the match the full-quality recordings give the refined scene, attached to the same match on the same clock and
coordinates (spec story 5, FR-023, SC-010).

**Independent Test**: Quickstart.md Phase E.

- [ ] T081 [P] [US5] Consolidation in `live/fusion/consolidate.py` with tests in `tests/live/test_consolidate.py`: join segments by frame number into `tracks.bin` and pose chunks (`poses.chunkFrames` 1500), flags into `meta.live.flags`, `live.status` `ended`; the result passes the existing reader without change (feature 006 FR-008) (contracts/live-scene.md)
- [ ] T082 [US5] Spike: find what `tools/scene_context.py`, `tools/veo_scene.py` and the feature 007 and 008 stages need to take recordings of pinhole cameras with `live/calib` calibrations (the offline pipeline today assumes one panorama video of two stacked lens images and no second camera); write the findings, the gap list and an estimate into `specs/024-live-4d-capture/research.md` as R19 and tell the owner before T083 starts
- [ ] T083 [US5] Input adapter for the offline pipeline as scoped by T082, in the file named there, with tests in `tests/test_*.py` per the repository convention; depends on T082
- [ ] T084 [P] [US5] Difference report in `live/eval/difference.py` with tests in `tests/live/test_difference.py`: position and pose differences per scene between the live and the refined scene (FR-023)
- [ ] T085 [US5] Attach and switch in `web/app/lib/live/refined.ts` with `web/app/lib/live/refined.test.ts` and `web/app/pages/live.vue`: the match offers the refined version for the same moment, the live version stays available; depends on T081, T083
- [ ] T086 [US5] Validate quickstart.md Phase E on one live-captured match; compare live and offline positions against the accuracy target (spec story 5, scenario 3) and record the time from receiving the recordings to the attached version (one day or less, SC-010) in `specs/024-live-4d-capture/checks.md`

---

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T087 [P] Add a "Live capture" section to `README.md` and `web/README.md` (pages `/live`, `/operator`, `/enrol`, address parameters, the fragment password, commands of contracts/cli.md)
- [ ] T088 [P] Security pass over `live/` and the viewer: passwords never in logs, URLs or storage; the fragment removed from the address bar; keys only from the environment; relay limits and rate limits tested; `.env` stays git-ignored; write findings and fixes into `specs/024-live-4d-capture/checks.md`
- [ ] T088a [P] Provenance check: extend `tools/no_veo_check.py` and `tools/provenance.py` to cover `live/`, so that FR-025 is enforced by a test in `tests/live/test_no_third_party.py`
- [ ] T089 [P] Frame-time measurement of `/live` on the reference phone and on the laptop with `tools/viewer_shot.py --frame-time` (SC-015); record the numbers in `specs/024-live-4d-capture/checks.md`
- [ ] T090 Run `python -m unittest discover -s tests`, `nix develop --command pnpm -C web lint`, `typecheck` and `test` and fix what fails; open pull requests per group (US1: two, US2: four for unit, fusion, relay and viewer, US3: two), each well under about 1000 changed lines, with Conventional Commits and no agent references; rebase merge
- [ ] T091 Update `specs/024-live-4d-capture/spec.md` Status from Draft to the implemented state and re-run `/speckit-analyze` once all phases are merged

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (Phase 1)**: none.
- **Foundational (Phase 2)**: after Setup; blocks everything.
- **US1**: after Foundational. No other story needed. **Its report decides the board (T028), which US2 needs.**
- **US2**: after US1 is accepted by the owner (confirmed 2026-12-03: later phases start after Phase A's report is accepted).
- **US3**: after US2 (needs fusion, relay and viewer).
- **US4**: after US2; independent of US3 except T078 uses `identity.py` from T070, so do T070 first or stub it.
- **US5**: after US2; T082 can start as soon as US1's calibrations exist and should start early because it may change the scope.
- **Polish**: after the stories that are delivered.

### Within a story

- Tests before the code they test; modules before the commands and pages that use them.
- T020 (triangulation) is built in US1 and reused by T039 to T041.
- Tasks with a letter suffix (T036a, T046a, T053a, T054a, T057a, T065a, T067a, T070a, T070b, T072a, T088a) sit next to the task they extend
  and state their dependencies in their text; T067a comes before T067, T070a and T070b before T070.
- T010 (health) feeds T034 and T061; T008 (segment codec) feeds T046 and T054; T017 (calibration report) feeds T036 and T048.

### Parallel opportunities

- Foundational T004 to T010 are all `[P]`.
- US1: T011, T012, T014, T015, T016, T018, T019, T021, T023, T025 run in parallel; T013, T017, T020, T022, T024 follow.
- US2: unit side T029 to T031 and T034; fusion T037, T038, T041, T043; relay T050, T051, T053; viewer T054 to T058 run in parallel across the three groups.
- US3: T065, T066, T069, T072, T075 are `[P]`.

### Parallel example: User Story 2

```text
Group unit:   T029  T030  T031  T034        → T032 → T033 → T035
Group fusion: T036  T037  T038  T041  T043  → T039 → T040 → T042 → T044 → T045 → T046 → T047 → T048 → T049
Group relay:  T050  T051  T053              → T052
Group viewer: T054  T055  T056  T057  T058  → T059 → T060 (and T061 after T048)
Then:         T062 (needs T035, T049, T052)  →  T063  →  T064 (pilot)
```

---

## Implementation Strategy

### MVP first (User Story 1)

1. Setup and Foundational.
2. US1: record, calibrate, evaluate, decide the board (T028). The owner accepts the report.
3. Stop and judge: this alone gives synchronised full-quality recordings for the existing pipeline and the board decision.

### Incremental delivery

1. US2: live scene with synthetic avatars on two units. Judge after the pilot (T064).
2. US3: personal avatars with consent. Judge the avatars (T076).
3. US4: six units. US5: refined version, after the spike T082 has scoped the offline adapter.
4. One pull request per phase; each phase leaves `main` working.

### Risks to watch

- **Offline path for the new cameras (T082)**: the existing scene pipeline is built around one panorama video; taking recordings from
  several pinhole units may be a large step. Decide scope at T082 before promising SC-010.
- **Enrolment in 3 minutes (T076)**: the avatar chain from front and back photos is unproven at this speed.
- **Detection of the ball at distance (T031, T027)**: the evaluation may show that longer lenses are needed (a hardware change).
- **Laptop GPU load (T070a, T070b, T078)**: appearance vectors and number reading run on the laptop for the crops of every unit; measure
  them with two and with six units before the six-unit test.
- **Local radio capacity (T027)**: crops lift the traffic per unit to about 4 Mbit/s at most; the throughput across the pitch is measured
  at every unit position.
