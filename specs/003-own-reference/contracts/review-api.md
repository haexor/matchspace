# Contract: Interface of the Review Tool

Server `tools/review_server.py`, only at `127.0.0.1`. No login, because only the own computer has access. Paths other
than those named here return 404; paths outside the review page of the build and the given scene are not reachable.
The page is the `/review` route of the web app (feature 016); the server serves the built app, so it must be built first
with `nix develop --command pnpm -C web generate` (output: `web/.output/public`). The server prints
`http://127.0.0.1:PORT/review`.

| Method, path | Response |
|---|---|
| `GET /` | `302` to `/review` |
| `GET /review`, `GET /review/` | page `review/index.html` of the build; a query such as `?spot=3` opens that spot (1-based) |
| `GET /_nuxt/<name>` | script, style or font of the page; only names matching `[A-Za-z0-9._-]+` that exist as a file in the build's `_nuxt` folder, content type by suffix; any other name (`..`, subfolders) is 404 |
| `GET /video` | scene video, with `Range` (206 Partial Content), `Content-Type: video/mp4` |
| `GET /spots` | `{scene, fps, lensSize, spots: [Spot], answers: {spotId: Answer}, open: n}` |
| `POST /answer` | body `Answer` (see [../data-model.md](../data-model.md)); checks shape and contradictions, saves atomically; response `{ok, warnings: [..], open: n}` |

- **Contradictions** (FR-015) come back as `warnings`, the answer is saved anyway:
  - same person in two places at the same time;
  - same number for two persons of a team;
  - one person in two teams.
- **Saving**: The reference file is written to a temporary file next to it and renamed; a crash never leaves a
  half-written file.
- **Page**: loads no resources from outside (no CDN, no fonts), sets no cookies (the language is chosen by the browser
  setting, not stored). `/spots`, `/answer` and `/video` are root-absolute paths of this server, so the page works only
  behind it; under `nuxt dev` it shows an error toast instead.
- **Host and origin**: unchanged. Every request must address `127.0.0.1:PORT` or `localhost:PORT`; a `POST` with a foreign
  `Origin` is refused.
