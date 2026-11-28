# Implementation Plan: One Identity per Player across the Whole Scene

**Branch**: `002-spieler-identitaet` | **Date**: 2026-11-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-player-identity/spec.md`

## Summary

Today a real player breaks up into about 2.2 identities, and 5.7–6.5 % of player time belongs to the
wrong person. The main cause is identity switches in a scrum, not gaps ([research.md](research.md)
R0).

The plan:
1. **Split**: detect identity switches at contact points and split the tracks there (evidence: motion,
   number, appearance from the same second).
2. **Link**: link all pieces cautiously, mainly by running path and shirt number.
3. **Numbers per player**: vote over the readings of all pieces.

At about 55 pixels of player height, appearance is only a weak feature (AUC 0.6–0.7, R1). It therefore
only helps decide and never decides alone. A ratio test leaves unclear cases separate.

## Technical Context

**Language/Version**: Python 3.12 (`.venv`); viewer unchanged

**Primary Dependencies**:
- existing: NumPy, SciPy, OpenCV, Torch (CUDA), Transformers;
- the only new item is the DINOv2-small model (Apache-2.0, local under `models/hf`, not checked in), no
  new library.

**Storage**: cache `{det}.appearance.npz` per detection under `data/work/`; output as before
(`web/data/…`)

**Testing**: `unittest`, `tests/test_identity_link.py`, `tests/test_appearance.py`; end to end per
[quickstart.md](quickstart.md)

**Target Platform**: Linux with an NVIDIA GPU; slower without a GPU

**Project Type**: command-line tools (`tools/`)

**Performance Goals**: features per scene about 30 s (measured: about 4200 crops); splitting and linking
under 5 s; in total well under 5 minutes extra (SC-005)

**Constraints**:
- no images sent out, no new image data in the viewer;
- Veo only in `jersey_eval.py`;
- better apart than swapped (SC-002 before SC-001).

**Scale/Scope**: two reference scenes, each with about 40 tracks, about 7 switches and 5–8 gaps

Open points (NEEDS CLARIFICATION): none. Whether appearance carries in the case of switches is decided
by a fixed measurement checkpoint at the start of the implementation (R3).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against `.spaex/constitution.md`.

| Rule (modality) | Status | Evidence |
|---|---|---|
| Worktree on topic branch (MUST) | ✅ | `../matchspace.worktrees/002-spieler-identitaet`, branch `002-spieler-identitaet` on `001-rueckennummern` |
| Conventional Commits, no self-reference (MUST) | ✅ | as in 001 |
| Tests in their own files (MUST) | ✅ | `tests/test_identity_link.py`, `tests/test_appearance.py`, extension of `tests/test_jersey_eval.py` |
| Files over 500 lines (MUST) | ✅ | new modules each < 400 lines; `veo_scene.py` is not touched; splitting the legacy files remains a follow-up feature (see 001) |
| Refactoring separate from behaviour (SHOULD) | ✅ | `own_scene.with_numbers` is extended in small steps, per-player voting as a commit of its own |
| ADR (MUST) | ✅ planned | `docs/adr/0002-identity-without-third-party-data.md`: image features from a general model, only local and per scene; path and number before appearance |
| No absolute paths, no secrets (MUST NOT) | ✅ | model folder via `HF_HOME` relative to the repo |
| PR to main (MUST) | ⚠️ open | no remote; branch builds on 001 |
| Phase discipline (MUST) | ✅ | builds on 001, which runs for both scenes |
| graphify-first (MUST) | ✅ with a note | graph snapshot exists but was built before 001; query plus manual check, see below |
| Ponytail: no new dependency (guideline) | ✅ | Transformers already installed; only model weights |
| Privacy (project requirement) | ✅ | feature vectors only under `data/work/`, not in the viewer, not passed on; no faces, no names |

**Candidates checked** (graphify plus code by hand):

| Candidate | Decision |
|---|---|
| `track_players.stitch` | links pieces during tracking by colour and reachability, without caution and without numbers; stays, `identity_link` works afterwards on the finished tracks |
| `jersey_identity.merge_by_number`, `_join_fragments`, `assign` | are reused; voting will run per player instead of per track (extension of `vote` calls, no copy) |
| `jersey_reader.read_scene`, `crops_at`, `readings_for_tracks` | pattern for the per-detection cache; `appearance.py` follows it and uses the image access in the same way |
| `track_players.track_hues`, `veo_keypoints.torso_colour` | colour means; too weak according to the measurement (R1), not extended |
| `own_scene.drop_same_place` | stays for duplicate tracks of the same person |

**Result**: Gate passed.

## Project Structure

### Documentation (this feature)

```text
specs/002-player-identity/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/            # cli, eval-report, appearance-cache
├── checklists/requirements.md
└── tasks.md              # /speckit-tasks
```

### Source Code (repository root)

```text
tools/
├── appearance.py        # NEW: image features (DINOv2-small) and height per detection, cache
├── identity_link.py     # NEW: contacts, switch check, splitting, linking with ratio test; CLI for checking
├── own_scene.py         # CHANGE: flow split → link → numbers per player
├── jersey_identity.py   # CHANGE (small): voting over several pieces of a player
└── jersey_eval.py       # CHANGE: wrongTimeShare, switches

tests/
├── test_identity_link.py
├── test_appearance.py
└── test_jersey_eval.py  # extended

docs/adr/0002-identity-without-third-party-data.md
README.md
```

**Structure Decision**: The flat structure under `tools/` stays. Video access (`appearance.py`) is
separate from pure logic (`identity_link.py`), integration in `own_scene.py`.

## Flow

```text
own_identities (tracks) ─▶ appearance.read_scene ({det}.appearance.npz) + jersey_reader.read_scene ({det}.numbers.npz)
   ─▶ identity_link.contacts ─▶ switch check (motion, number, appearance) ─▶ split
   ─▶ identity_link.link (path, number, appearance, height; prohibitions; ratio test) ─▶ players from pieces
   ─▶ jersey_identity.vote per player ─▶ assign ─▶ merge_by_number ─▶ veo_scene (unchanged)
jersey_eval (separate): identities, wrong time, switches, numbers
```

## Implementation order (for /speckit-tasks)

1. `feat(numbers):` extend the measurement report with `wrongTimeShare` and `switches`. Then measure the
   state before the feature.
2. `feat(identity):` `appearance.py` with cache and tests.
3. **Measurement checkpoint R3**: switch check at the known switches and contacts. Criterion: at least 5
   of 7 detected, at most 1 false split per scene. Then decide: appearance in the switch check yes or no.
4. `feat(identity):` `identity_link.py` (splitting, linking) with tests; integration in `own_scene`;
   numbers per player.
5. Tune weights and thresholds on scene 705 and check on 722; viewer spot checks (SC-004).
6. `docs:` ADR 0002, README, results.

## Complexity Tracking

| Deviation | Why necessary | Simpler alternative rejected because |
|---|---|---|
| New model (DINOv2-small, about 90 MB of weights) | Colour means do not separate teammates (AUC about 0.5); general image features are somewhat better (0.6–0.7) and presumably much better for frames from the same second | Path and number only: switches without number evidence would remain undetected. Whether the model stays is decided by the checkpoint in step 3; if it is not enough, it is removed again. |
| PR to main not yet possible | no remote | as in 001 |
