# Research: Live 4D Match Capture

Each entry: decision, rationale, alternatives. Numbers marked *(estimate)* are not measured; Phase A measures them.

## R1. Edge board (decided by the evaluation, not now)

- **Decision**: Fix no board. Phase A builds a benchmark harness that runs the same detector and pose model on recorded footage on every
  candidate and reports frames per second, power draw, temperature and accuracy. Candidates: NVIDIA Jetson Orin Nano Super (8 GB) and an
  RK3588-class board (Radxa Rock, Banana Pi). Decision rule (SC-006): at least 10 analysis frames/s for 90 minutes without throttling at
  the image size the evaluation shows to be needed; among boards that pass, the cheaper and lower-power one wins unless its model
  conversion is not maintainable.
- **Rationale**: Public figures disagree. The Jetson has about 30 to 35 dense INT8 TOPS (67 is a sparse figure) against 6 TOPS for the
  RK3588 NPU; the Jetson dev kit rose from 249 to 399 USD in July 2026; the RK3588 draws about 5 to 8 W against 15 to 25 W and has hardware
  video encoders; the RK3588 needs model conversion (RKNN) and some detector designs run badly on it. One academic benchmark even found
  the RK3588 faster on a small YOLO model. Only a measurement on this project's models and image size settles it.
- **Alternatives**: Raspberry Pi 5 with an accelerator hat (no hardware encoder, model format restrictions); an Intel mini PC (simple,
  but weak on neural inference); a Jetson Orin NX (more headroom, higher price). The Pi 5 stays a record-only option.
- **Sources**: [RK3588 vs Jetson Orin Nano](https://ieeker.com/rk3588-vs-jetson-orin-nano/),
  [Edge AI dev kit showdown 2026](https://qscompute.com/blog/edge-ai-dev-kit-hardware-showdown-2026),
  [Jetson price increase](https://www.cnx-software.com/2026/07/22/nvidia-increases-the-price-of-jetson-modules-and-devkits-by-up-to-101/).

## R2. Capture and recording on a unit

- **Decision**: Read the UVC camera as MJPEG 3840×2160 at 30 frames/s through V4L2. A recorder writes the MJPEG frames unchanged into a
  Matroska file (no re-encoding) and a separate frame-time index (frame number, capture time). The analyser reads the same frames through a
  frame-source interface and takes every frame it can keep up with. Exposure (about 1/500 s) and gain are fixed through UVC controls;
  white balance stays automatic because the camera offers no manual mode.
- **Rationale**: The camera cannot do 4K in an uncompressed format over USB 3 at 30 frames/s, so MJPEG is the only 4K mode. Copying the
  stream costs almost no CPU and keeps the full quality for the offline pipeline. Size per camera and match is about 150 to 250 GB
  *(estimate)*, so a 512 GB SSD per unit is enough for one match.
- **Alternatives**: Re-encode to H.265 on the unit (needs a hardware encoder, loses detail for textures); record at 1080p60 (loses the
  pixels this feature exists for).
- **Source**: the camera's missing manual white balance is confirmed in the
  [Arducam forum](https://forum.arducam.com/t/white-balance-control-missing-for-arducam-4k-hdr-hf-usb3-0-uvc-b0589/8859).

## R3. Detection and pose models, and their licences

- **Decision**: Start the evaluation with the models the repository already uses (YOLO11 family for persons, `yolo11x-pose` keypoints
  as in `tools/looks_from_photo.py`), exported to the board's runtime. Add two permissively licensed candidates to the same
  harness (an RT-DETR-class detector and an RTMPose-class pose model) and compare.
- **Rationale**: Keeps the live and offline chains comparable. The YOLO family is under AGPL-3.0 (to be checked against the exact release),
  which matters once the viewer and relay are embedded in a hosted product; a permissive model avoids that question.
- **Alternatives**: Train an own detector on football footage (later, only if the evaluation shows a gap).

## R4. Small objects at distance (ball, far players)

- **Decision**: Players: run the detector on the full frame scaled down plus a second pass on crops of the far half of the pitch (the
  crop is known from the calibration). Ball: detect only near the last fused ball position and along the predicted flight, in full-resolution
  crops, plus a full-frame pass at a lower rate to find it again. Tiling parameters are set by the evaluation.
- **Rationale**: At about 76 m, 4K gives about 37 to 53 px per metre *(estimate)*: a player is 65 to 95 px tall and the ball about 8 to 12 px.
  A full 4K pass at every frame would be too slow on an edge board.
- **Alternatives**: Lower analysis resolution with longer lenses (a hardware change, kept as the fallback).

## R5. Transport from unit to fusion

- **Decision**: One WebSocket per unit to the fusion node over the local router, MessagePack frames, a sequence number per message, an
  acknowledgement every second, and a disk-backed outbox on the unit (at least 5 minutes). After a break the unit resends from the last
  acknowledged number; late results are flagged `late`.
- **Rationale**: Results take about 0.2 to 0.3 Mbit/s per unit *(estimate: 15 persons × 15 frames/s × about 100 bytes)*. Person crops
  for the laptop add about 1.5 to 3 Mbit/s *(estimate: 15 tracks × one crop per 2 s × 15 to 40 kB)*, capped at 4 Mbit/s per unit in
  total (FR-005), about 24 Mbit/s for six units. A good router handles that, and a long radio link across the pitch is still not
  needed; the pilot measures the throughput at every unit position (tasks T027). WebSocket gives ordering, reconnects and one connection
  through typical firewalls.
- **Alternatives**: UDP (needs own loss handling), MQTT (a broker to run), gRPC (heavier on edge boards).

## R6. Time base

- **Decision**: The fusion laptop is the NTP server (chrony) for the local network; units set their clock from it before the match. Each
  result carries the unit's capture time. At the start and the end the operator shows a flash or a running clock to all units; the offset and
  drift per unit are measured from it. During the match fusion corrects residual offsets by minimising reprojection error between units on
  the ball and on well-seen players (spec FR-008).
- **Rationale**: Over a local network chrony reaches a few milliseconds; the cameras have no hardware sync, so the final correction must come
  from the data. The same hardware on every unit makes the fixed capture delay equal across units.
- **Alternatives**: GNSS time with a pulse per second on every unit (about 20 to 30 EUR each, exact, but another part and open sky needed);
  kept as an add-on if the data-based correction is not good enough.

## R7. Calibration

- **Decision**: Per camera, once: lens intrinsics from a checkerboard (stored with the unit). Per match: extrinsics from the pitch lines and
  goal posts by perspective-n-point, using the line detector of `tools/veo_camera.py` generalised from the panorama lens model to a pinhole
  with radial distortion. A check every 30 s compares the current line positions with the calibrated ones and flags drift (FR-010). A
  report before kick-off (FR-009) shows lines found, deviation in pixels and a verdict.
- **Rationale**: Graphify shows the line and camera code is tied to the two-lens panorama (`veo_camera.py`, `line_check.py`); the pitch-line
  idea carries over, the lens model does not. Masts at 5 m will sway, so drift detection is a requirement, not an extra.
- **Alternatives**: Hand-picked points per match (slow on the day); a marker cube on the pitch edge (the cube plan exists for colour, not
  geometry; a marker on the ground would break "nothing on the pitch").

## R8. Fusion

- **Decision**: In steps per time slot of 40 ms (25 Hz), after waiting at most 300 ms for the slowest unit:
  1. ground position of each person from the lowest keypoints through each unit's calibration (`tools/detection_ground.py` idea);
  2. association across units by assignment in the pitch plane (Hungarian), then across time by a motion model;
  3. 3D skeleton by robust triangulation of the 2D keypoints from at least two units; with one unit only, the pose is fitted to the
     ground position and the keypoints under the joint limits of `tools/pose_limits.py` (the 20-joint skeleton of feature 006);
  4. ball: ray intersection from two units; with one unit, the intersection with the flight physics of `tools/ball_physics.py`;
  5. gaps closed by the rules of `tools/scene_fill.py` and `tools/ball_gapfill.py`, always marked as inferred;
  6. persons not on the pitch are dropped (FR-015) by the pitch polygon plus a role cue from `tools/team_detect.py`.
- **Rationale**: Reuses the offline rules so live and refined scenes agree (FR-023, SC-010). All steps are pure functions and testable in
  replay mode.
- **Alternatives**: A learned multi-view tracker (no training data yet); deferring the pose to the offline pass (loses the live skeleton).
- **Note**: the 300 ms barrier is a budget item (R12): late results are used when they arrive and then correct the next slots.

## R9. Identification

- **Decision**: At enrolment the system computes per player an appearance description from the front and back views (a compact vector;
  the raw images are deleted by R14) and records team and shirt number. Live, each unit picks the best crop of each of its local tracks
  (large, sharp, a back view when the person faces away) and sends it to the laptop; the laptop computes the same appearance vector on its
  GPU and reads the shirt number with `tools/jersey_reader.py`, aggregated per track over time. Crops are processed and discarded. Each
  tracked person gets a score per enrolled player from the appearance distance, the team colour and, where readable, the number. Assignment is the best matching
  with a confidence; below a threshold the synthetic avatar is shown and the player is flagged (FR-030). Assignments are kept while the
  track continues, so a lost number does not drop an identity.
- **Rationale**: The number is unreadable at 76 m in most frames, but the appearance and the track carry the identity between readings.
- **Alternatives**: Operator assigns each player at kick-off (rejected in the clarification); face recognition (not needed, and no).

## R10. Live scene format

- **Decision**: See `contracts/live-scene.md`. A live match is `meta.json` (with a `live` block) plus numbered segments of 5 frames
  (0.2 s). Positions and poses use the int16 layouts of feature 006; each segment adds a flag plane (inferred, late) and the identity
  table of the slot-to-avatar assignment. After the match the segments are joined into `tracks.bin` and pose chunks, so a live match
  becomes an ordinary scene.
- **Rationale**: One viewer plays live and recorded matches (FR-016). Rate: 23 entities × 3 values plus 22 players × 20 joints × 3
  values as int16 is about 2.8 kB per frame, about 70 kB/s, about 0.56 Mbit/s before compression, under the 1.5 Mbit/s limit.
- **Alternatives**: JSON per frame (about 5 to 10 times larger); a new binary format (breaks the single viewer path).

## R11. Relay and access

- **Decision**: One asynchronous Python process. The fusion node publishes segments over an authenticated WebSocket; viewers subscribe over
  a WebSocket after sending the match password in the first message. The password is accepted only from the address *fragment*
  (`/live?match=ID#pw=SECRET`) or typed; the page reads the fragment, sends it in the message and removes it from the address bar. It is
  stored as a salted scrypt hash; failed attempts are slowed per address; rotating the password or ending access closes all sessions
  within 60 s (FR-034). Segments go to disk per match; a late joiner gets the current state and then the stream (FR-018); the stored
  segments serve the replay after the match (FR-036).
- **Rationale**: The owner asked for the password to travel in the link ("query parameter"). A fragment gives the same one-link handout
  (QR code) but is never sent to a server, so it cannot land in server logs, proxies or referrer headers, which FR-034 forbids for a query
  parameter. **This deviates in wording from the owner's request and is flagged for confirmation (open point 2).**
- **Alternatives**: Query parameter (stays in logs and history unless special care is taken everywhere); a short-lived token minted by the
  operator per viewer (more work on the day).
- **Transport security** (FR-037): The relay listens on a local port behind a TLS-terminating reverse proxy of the operator; only `https`
  and `wss` are public. The relay refuses connections whose forwarded protocol is not `https`, except on the loopback address; the viewer
  refuses `ws://` except on localhost. The fusion laptop publishes over `wss` with the operator key. Units talk to the laptop on the
  closed local router (encrypted by the router, with a pre-shared key per unit), never over the internet.

## R12. Latency budget (SC-003)

| Step | Budget *(estimate)* |
|---|---|
| capture to result on the unit | 100 ms |
| unit to fusion | 50 ms |
| fusion barrier and compute | 350 ms |
| uplink and relay | 250 ms |
| viewer jitter buffer | 500 to 1000 ms |
| render | 50 ms |
| **total** | **1.3 to 1.9 s** |

Typical 3 s and 95th percentile 5 s leave a margin of more than a second for mobile network jitter. The jitter buffer is the knob: smaller
for lower delay, larger for smoother motion.

## R13. Viewer and level of detail

- **Decision**: A new page `/live` and module `web/app/lib/live/`; it reuses the match scene, the avatar code and the quality levels
  (`quality.ts`). Personal avatars load in the background; until one is ready the synthetic avatar is drawn; a weak device gets the lower
  level automatically from the measured frame time. The viewer renders a fixed delay behind the newest segment and interpolates.
- **Rationale**: FR-018, FR-019, FR-035; the existing code already has levels and a frame meter. The page does not touch `index.vue`.

## R14. Enrolment, avatar build, retention

- **Decision**: The enrolment page (`/enrol`, served by the fusion node on the local network) guides one player at a time: team and number, consent,
  and front and back images with the number visible. The images come from the enrolment area's own cameras (not the match units), as
  uploads or file imports from any camera that meets the quality bar of the avatar build; they are stored in a working folder. The avatar is built by the existing
  chain (`tools/photo_ai.py`, `tools/looks_from_photo.py`, template build; features 011, 017, 019, 021) under the operator's review. When the
  operator accepts the avatar, the build driver computes the identification data, then deletes the raw images; a daily job deletes unaccepted raw images once they are 6 days old, so every image is removed before it reaches 7 days; withdrawing consent deletes avatar and identification data within 24 hours (SC-014).
- **Rationale**: Reuses a proven avatar path; the retention rule is enforced by code and covered by tests, not by habit.
- **Alternatives**: A separate scanning rig (heavy; the front and back views are enough for the existing pipeline).
- **Risk**: whether the avatar chain works from enrolment photos in 3 minutes per player is unproven; the first enrolment dry run
  (quickstart, Phase C) measures it.

## R15. Evaluation harness (Phase A)

- **Decision**: `live/eval/` takes the recordings of the pilot, the calibration and a reference file of known pitch coordinates
  (pitch markings, a person standing on marked positions during warm-up) and writes one report: detection rate per distance band, ball rate,
  keypoint rate, 3D error against the references, time offset between the cameras, and frames per second per candidate board.
- **Rationale**: Gives the go or no-go for SC-005 and SC-006 before six units are built.

## R16. Packaging and operation of units

- **Decision**: A unit runs a plain Python virtual environment and two system services (record, analyse) that start on boot and restart on
  failure; the image is built from a documented script. The repository's Nix shell is used on the laptop and for development, not on edge
  boards.
- **Rationale**: Edge boards ship their own vendor Linux and driver stack; Nix there would add risk for no gain.

## R17. Hardware reference (documented, not code)

- **Decision**: `docs/live-capture/hardware.md` records the reference build from the planning conversations: the UVC camera with an
  8 to 11 mm M12 lens, an edge board, an SSD, a battery sized for 2.5 hours at 15 to 20 W (74 to 99 Wh), a light 5 m mast with guy lines,
  a travel router and a mobile uplink router at the laptop. Prices and parts are *(estimates)* and are checked when buying.
  The enrolment area has its own equipment, separate from the match units: cameras of the owner's choice, a plain backdrop, diffuse light,
  a battery, and the laptop. Photo requirements: person at least 1080 px high, front and back, arms slightly away from the body (confirmed
  in tasks T068).
- **Rationale**: Keeps the practical knowledge with the project, outside the spec.

## R18. Privacy by design

- **Decision**: No raw video on the network during a match; the relay holds scene segments and avatar assets only; enrolment data lives on
  the operator's machine in a folder outside version control, on an encrypted disk; the relay is reachable only with the match password;
  logs never contain passwords.
- **Rationale**: Players are often minors and avatars show real faces (spec assumptions).

## Open points for the owner

1. **Phasing** (resolved 2026-12-03): The constitution requires later-phase features to wait until their prerequisites are in daily
   use. Phase A only needs the existing pipeline. The owner confirmed that Phase B and later may start once Phase A's report is
   accepted.
2. **Password in the address** (resolved 2026-12-03): The address fragment instead of the query parameter (R11) was confirmed by the
   owner as the better choice.
3. **Server hosting**: the relay needs a place on the operator's server and a port for mobile viewers. Deployment is the operator's
   task outside this repository; the plan does not pin a host.
