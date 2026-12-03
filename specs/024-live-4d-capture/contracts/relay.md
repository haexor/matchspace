# Contract: Relay (version 1)

One process. Configuration comes from environment variables (never from files in git): `LIVE_OPERATOR_KEY` (publisher key),
`LIVE_RELAY_DATA` (data folder), `LIVE_RELAY_PORT`, `LIVE_MAX_VIEWERS` (default 500). `.env.example` lists the names without values.

## Operator API (header `Authorization: Bearer <operator key>`)

| Call | Body | Result |
|---|---|---|
| `POST /api/matches` | `{ "title": "…" }` | `{ "matchId": "…", "password": "…" }`; the password is generated and shown once |
| `POST /api/matches/<id>/password` | `{}` or `{ "password": "…" }` | rotates; closes all viewer sessions within 60 s |
| `POST /api/matches/<id>/end` | `{}` | ends access for new viewers and marks the match `ended`; stored segments stay |
| `DELETE /api/avatars/<avatarId>` | | removes an avatar asset (consent withdrawn); viewers fall back to the synthetic avatar |
| `PUT /api/matches/<id>/assets/<avatarId>/<file>` | binary | uploads an avatar asset before kick-off |

## Publisher socket

`WS /ws/publish/<id>` with the operator key. Binary frames are segments, text frames are control messages
(contracts/live-scene.md). The relay writes each segment to disk before it forwards it. A second publisher for the same match replaces
the first; the relay keeps the highest segment index and asks the new publisher to resume from there.

## Viewer socket

`WS /ws/view/<id>`:

1. The client sends within 5 s `{ "t": "auth", "pw": "…" }`. Nothing else is accepted first.
2. Success: `{ "t": "ok", "token": "<session token>", "state": "live" | "ended" }`, then `meta`, the current `avatars` and `identity`
   state, and the newest segments, then the live stream (FR-018: current state within 5 s of joining). The token is random, kept in
   memory, valid until the password is rotated or access ends.
3. Failure: `{ "t": "denied", "retryAfterS": n }` and close code 4401. Wrong passwords from one address are slowed down: 1 s doubling
   to 5 min; the counter resets after a success (FR-034).
4. After the match (`state` `ended`) the client may send `{ "t": "seek", "frame": n }`; the relay replays stored segments from there at the
   requested rate. During a live match `seek` answers `{ "t": "denied", "reason": "live" }` in the first release (FR-036).

The password is sent only in the first socket message, never in an address, a header or a log line. The relay never logs message bodies.

## Assets

`GET /assets/<id>/<avatarId>/<file>` with header `Authorization: Bearer <session token>`. Without a valid token: 401. Files are served with
`Cache-Control: private, max-age=3600`.

## Transport security (FR-037)

The relay listens on a local port behind a TLS-terminating reverse proxy of the operator; only `https` and `wss` are public. It refuses
every publisher and viewer connection whose forwarded protocol is not `https`, except on the loopback address (development). The fusion
laptop publishes over `wss`. Passwords, the operator key and session tokens never travel over an unencrypted connection. Deployment
notes are in `docs/live-capture/relay-deployment.md`.

## Limits and errors

- Segment message at most 1 MB; control message at most 16 kB; viewers over the cap get `{ "t": "denied", "reason": "full" }`.
- A viewer that cannot keep up (send queue over 2 s) is closed with code 4429 and reconnects with the newest state.
- Health: `GET /healthz` returns `ok` with the number of viewers and the newest segment age; no match data.

## Retention

Segments stay until the operator deletes the match. Avatar assets are deleted on `DELETE` and when a match is deleted. Passwords are kept
only as scrypt hashes.
