# Implementation Plan: Live 4D Match Capture

**Branch**: `024-live-4d-capture` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/024-live-4d-capture/spec.md` (clarified 2026-12-03)

## Summary

Small battery-powered camera units stand outside the pitch, analyse their own picture, and send compact results, and over the local network cut-out images of persons, to a laptop.
The laptop fuses them into one 3D scene (players, skeletons, ball) and sends that scene, not video, over the mobile network to a relay
on the server. The browser plays it live, from any viewpoint, with personal avatars where they exist and synthetic ones elsewhere.
The units record full-quality video at the same time for the existing offline reconstruction, which later replaces the live model.

```text
 unit (x2 .. x6)                    fusion laptop (venue)                       server               viewers
 ┌──────────────────┐   results    ┌────────────────────────────┐  live      ┌──────────┐  live   ┌──────────┐
 │ camera → record  │ ───────────► │ time master · calibration   │  segments │  relay   │ ──────► │ browser  │
 │ analyse (2D)     │  local WLAN  │ association · triangulation │ ────────► │ password │ socket  │ /live    │
 │ outbox (5 min)   │ ◄─────────── │ constraints · identity      │  mobile   │ storage  │         └──────────┘
 └──────────────────┘  time, ctl   │ operator console (/operator)│  uplink   └──────────┘
        │ full-quality video      └────────────────────────────┘
        ▼ (stays at the venue; processed offline later, feature 008)
```

Delivery follows the spec's stories, each with its own gate:

| Phase | Story | What is built | Gate |
|---|---|---|---|
| A | 1 (P1) | frame source and recorder, time base, camera calibration, evaluation harness, replay mode | evaluation report per candidate board (SC-009) |
| B | 2 (P2) | unit analysis, unit-to-fusion protocol, fusion, live scene format, relay, viewer `/live`, operator console, synthetic avatars | two-unit live pilot over 90 minutes (SC-003 to SC-008) |
| C | 3 (P2) | enrolment page, consent store, avatar build driver, identification, avatar publishing, retention | squad enrolled, personal avatars live (SC-011 to SC-014) |
| D | 4 (P3) | six-unit layout, coverage and failure display | whole-pitch live match |
| E | 5 (P3) | refined scene attach, difference report | one match live and refined |

The owner judges each phase before the next starts. Phase A needs no live path and no new viewer code; it runs on recorded footage.

Pull requests stay well under about 1000 changed lines: Phase A in two (unit and calibration; evaluation and documents), Phase B in four
(unit, fusion, relay, viewer), Phase C in two (enrolment and identification; viewer pages), later phases one each.

## Technical Context

- **Language/Version**:
  - units, fusion, enrolment, relay, evaluation: Python 3.12 (same version as `.venv`);
  - viewer and operator console: TypeScript (Nuxt 4, Vue 3, three.js as in the repo), no new frontend framework.
- **Primary Dependencies** (all new ones are small and declared per role as extras in `live/pyproject.toml`):
  - unit: OpenCV (headless), NumPy, MessagePack, a WebSocket client, an inference runtime that depends on the board (ONNX Runtime baseline;
    TensorRT or RKNN only if the evaluation shows they are needed);
  - fusion: NumPy, SciPy (assignment), OpenCV (PnP, triangulation), MessagePack, a WebSocket server and client, chrony (system package),
    the appearance and number-reading models on the laptop GPU; heavy computation runs in a worker process, never on the socket event loop;
  - relay: an asynchronous WebSocket server library, a password hash (scrypt from the standard library);
  - reused from this repo (fusion and evaluation only, never on units): `tools/pose_limits.py`, `tools/scene_fill.py`,
    `tools/ball_physics.py`, `tools/ball_gapfill.py`, `tools/detection_ground.py`, `tools/team_detect.py`, `tools/jersey_reader.py`,
    `tools/atomic_write.py`; viewer: `web/app/lib/scene/track.ts`, `match-skeleton.ts`, `quality.ts`.
- **Storage**:
  - unit: local recording (MJPEG in Matroska) plus a frame-time index, and an outbox of unsent results, on an SSD;
  - fusion: the complete live scene as files per match (`live/` segments), later consolidated to `matchspace-track`;
  - relay: segments on disk per match, password hash, no database;
  - enrolment: avatars and identification data under `data/work/enrol/` on the operator's machine, git-ignored; raw images deleted by the
    retention rule (FR-028).
- **Testing**:
  - Python: `unittest` in `tests/live/` (the repo has no pytest in `.venv`), one test file per module;
  - viewer: Vitest, `*.test.ts` next to the module;
  - integration: replay mode (units fed from recorded files) and a loopback relay; latency measured with an on-screen clock.
- **Target Platform**:
  - unit: Linux on an ARM or x86 edge board, USB 3 camera, battery power. Board open (spec FR-007), decided by Phase A;
  - fusion: the operator's Linux laptop (Intel UHD 770 plus RTX A2000 8 GB), battery for the match;
  - relay: Linux container on the operator's server;
  - viewer: current browsers; reference device an average phone of the last four years (SC-015).
- **Project Type**: Several deployables in one repository (edge unit, fusion node, relay, enrolment) plus the existing web app and tools.
- **Performance Goals**: unit analysis at least 10 frames/s (target 25); event to screen 3 s typical and 5 s at the 95th percentile;
  venue to server at most 1.5 Mbit/s on average; each unit to the laptop at most 4 Mbit/s on average (results at most 1);
  viewer 30 frames/s on the reference phone.
- **Constraints**:
  - nothing on the pitch; no mains, no cables (spec FR-001, FR-002);
  - raw video and enrolment images never leave the venue during a live match (FR-024);
  - information only from the units' own video and the operator's own enrolment, no third-party data (FR-025);
  - minors: enrolment data under the operator's control, consent, retention (FR-028);
  - files at most 500 lines, tests in separate files, one reason to change per file;
  - one camera angle is not tuned to the limit; more units solve what one cannot.
- **Scale/Scope**: 2 units in the pilot, 6 in the target layout; about 25 persons per frame; one match at a time; tens to a few hundred
  viewers per match.

## Constitution Check

*Gate before Phase 0, re-checked after Phase 1.* The Spec Kit file `.specify/memory/constitution.md` is still the empty template; the
operative constitution is `.spaex/constitution.md` plus the project rules the owner gave.

| Principle (spaex constitution, project rules) | Status |
|---|---|
| Work in a dedicated worktree on a topic branch; PR to main; no squash merge | ✅ worktree `024-live-4d-capture`; one PR per phase, rebase merge |
| Conventional Commits; no agent references in commits or files | ✅ |
| Files at most 500 lines, one reason to change per file | ✅ modules per concern (Project Structure); the viewer's `index.vue` is not touched |
| Tests in separate files from production code | ✅ `tests/live/test_*.py` and `*.test.ts` of their own |
| Review size: about 1000 changed lines is a strong prompt to split | ✅ a phase is several pull requests (Delivery) |
| Python: no CPU-heavy work on the event loop; `pyproject.toml` for distributable code | ✅ fusion computes in a worker process; `live/pyproject.toml` with extras per role |
| Connections that leave the venue are encrypted | ✅ FR-037, contracts/relay.md |
| Graphify before naming new functions, modules, tools | ✅ done for fusion and calibration at planning (R8, R7); repeated per task before each new module |
| Lint, typecheck, unit tests pass before handoff | ✅ gate per phase (`unittest`, Vitest, `tsc --noEmit`, lint) |
| UI: settings apply on selection, errors as toasts, texts via i18n (de/en) | ✅ operator console and viewer status (contracts/viewer.md) |
| Code, file names, switches, data values in English | ✅ |
| No local absolute paths, no secrets in commits | ✅ repo-relative paths; passwords and keys only in the operator's environment; `.env` is git-ignored |
| Information only from the video; no third-party data | ✅ units' own video; enrolment is the operator's own capture (spec assumption) |
| Minors: footage and crops local; consent; retention | ✅ FR-024, FR-028, SC-014; enrolment data git-ignored |
| Real textures from images, no bought models | ✅ avatars from enrolment images through the existing avatar pipeline |
| Phasing discipline | ✅ the spec is ahead of its prerequisites. Phase A needs only the existing pipeline; the owner confirmed on 2026-12-03 that Phase B and later may start once Phase A's report is accepted (research.md, open point 1) |
| Cross-repo references pin a revision | ✅ no other repository is referenced; the later embedding in the club-platform app is not part of this plan |

Re-check after Phase 1: the design adds one top-level directory (`live/`, see Complexity Tracking) and a set of new packages per role, but
no change to the match data format of feature 006 beyond additive fields. All gates pass; the phasing point was confirmed by the owner.

## Project Structure

### Documentation (this feature)

```text
specs/024-live-4d-capture/
├── spec.md
├── plan.md              # this file
├── research.md          # R1–R18 and open points
├── data-model.md        # unit, calibration, results, live scene, enrolment, consent, access
├── quickstart.md        # validation per phase
├── contracts/
│   ├── unit-protocol.md # unit ⇄ fusion messages, outbox, time
│   ├── live-scene.md    # segments on the wire and on disk, relation to matchspace-track
│   ├── relay.md         # server API: publish, subscribe, access, retention
│   ├── viewer.md        # /live, /operator, /enrol: address, states, switches, texts
│   └── cli.md           # commands per role
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
live/
├── common/         # message types, time base, frame-source interface (camera or file), ids, versioned schemas
├── unit/           # capture, recorder, frame-time index, analyser, person crops, outbox, health, service entry point
├── calib/          # intrinsics, pitch-line extrinsics, drift check (graphify: generalise the line code of tools/veo_camera.py)
├── fusion/         # receiver, time server and offsets, association, triangulation, constraints, gap rules, appearance and number reading on crops, identity, quality flags, restart state, scene writer, uplink, operator API
├── enrol/          # enrolment session, image intake from any camera, consent store, avatar build driver, identification data, retention job
├── relay/          # server: access, fan-out, segment storage, rotation of the password
├── eval/           # evaluation harness for recorded two-camera footage (Phase A)
└── pyproject.toml  # one package with extras per role: unit, fusion, relay, enrol, eval, and one per board

web/app/
├── pages/live.vue, operator.vue, enrol.vue
├── components/live/        # status bar, unit health list, flag list, QR share, enrolment steps
└── lib/live/               # socket client, jitter buffer, live-scene reader, avatar loader with fallback, level of detail, status model

tests/live/                 # one test file per module of live/
docs/live-capture/          # README (set-up on the day), hardware.md (reference build, masts, power), privacy.md (consent, retention)
```

**Structure Decision**: The edge, fusion, relay and enrolment programs run on different machines and need their own small requirement
sets, so they live in a new top-level `live/` with one package per role. The viewer and the operator console stay in the existing Nuxt app
so the stack, i18n and quality levels are shared. `tools/` stays the home of the offline pipeline; `live/` reuses its pure functions
only on the fusion laptop and the development machine, never on a unit.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| New top-level `live/` with seven packages | Four programs run on three kinds of machine and must be installed separately (a unit must not need the whole repository) | Putting them in `tools/` (flat scripts, one shared import path) would drag the whole offline toolbox onto every edge board and mix deployables |
| A relay service of our own | Passwords, segment storage and fan-out must work before the club-platform integration exists | Waiting for the platform integration would block the pilot; the relay is small (one process, files on disk) and its contract is written so the platform can host it later |
