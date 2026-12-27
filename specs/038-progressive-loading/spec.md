# Feature Specification: Load photorealistic scenes while playing

**Feature Branch**: `038-progressive-loading` | **Created**: 2026-12-27 | **Status**: Accepted

**Input**: With a server that answers range requests, the browser must not load a whole recording of a scene before it plays; data is streamed. First stage of
Matchspace as a module in vereinsfunk (its spec 007).

## User story: watch a scene soon after opening it (P1)

A viewer opens a scene over an ordinary connection. The players appear coarse after a few seconds, the scene plays, and the
figures become sharp while it runs.

1. **Given** a scene, **when** it is opened, **then** it is ready as soon as every figure has a coarse level and the first
   seconds of its movement are there.
2. **Given** a figure drawn large, **when** its finer level is not there yet, **then** the finest level present is drawn and the
   finer one is fetched. No figure disappears.
3. **Given** playback reaches movement that is not there yet, **then** time waits and continues when it arrives.

## Requirements

- **FR-001**: The files of a scene MUST stay as `tools/figures/` writes them; parts are fetched with HTTP range requests.
- **FR-002**: A server that answers a range request with the whole file MUST still work, without fetching the file again per part. Such a file is then kept in memory whole.
- **FR-003**: Memory and transfer for movement MUST NOT grow with the length of the recording beyond a bounded window, provided the server answers range requests (see FR-002 for one that does not).
- **FR-004**: A detail level MUST only be fetched when a figure is wanted that large.

## Success criteria

- **SC-001**: Before the first picture at most 45 MB of the 310 MB of a current scene are transferred.
- **SC-002**: Once everything is loaded, a picture of a moment is the same as before this change.
