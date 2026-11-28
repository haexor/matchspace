# Contract: Interface of the Review Tool

Server `tools/review_server.py`, only at `127.0.0.1`. No login, because only the own computer has access. Paths other
than those named here return 404; paths outside `web/review/` and the given scene are not reachable.

| Method, path | Response |
|---|---|
| `GET /` | page `web/review/index.html` |
| `GET /review.js`, `GET /review.css` | script and style of the page |
| `GET /video` | scene video, with `Range` (206 Partial Content), `Content-Type: video/mp4` |
| `GET /spots` | `{scene, fps, lensSize, spots: [Spot], answers: {spotId: Answer}, open: n}` |
| `POST /answer` | body `Answer` (see [../data-model.md](../data-model.md)); checks shape and contradictions, saves atomically; response `{ok, warnings: [..], open: n}` |

- **Contradictions** (FR-015) come back as `warnings`, the answer is saved anyway:
  - same person in two places at the same time;
  - same number for two persons of a team;
  - one person in two teams.
- **Saving**: The reference file is written to a temporary file next to it and renamed; a crash never leaves a
  half-written file.
- **Page**: loads no resources from outside (no CDN, no fonts), sets no cookies.
