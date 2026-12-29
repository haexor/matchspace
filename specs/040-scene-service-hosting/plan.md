# Implementation Plan

`Dockerfile` and `.github/workflows/image.yml` for FR-001, `tools/scene_upload.py` (standard library and `rsync`) for FR-002 to
FR-004. Where the service runs is the business of the operator's deployment, not of this repository.

## Constitution Check

No new dependency, no footage and no address of a server in the repository.

## Reuse

- Reused: `NAME` and `games_of` of `tools/scene_service.py` (names, format of a game).
- New: `tools/scene_upload.py`; nothing sends files anywhere so far.

## UI Building Blocks

None.
