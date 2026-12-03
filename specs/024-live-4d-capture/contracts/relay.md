# Contract: Relay (version 1)

One process. Configuration comes from environment variables (never from files in git): `LIVE_OPERATOR_KEY` (publisher key),
`LIVE_RELAY_DATA` (data folder), `LIVE_RELAY_PORT`, `LIVE_MAX_VIEWERS` (default 500). `.env.example` lists the names without values.

## Operator API (header `Authorization: Bearer <operator key>`)

| Call | Body | Result |
|---|---|---|
| `POST /api/matches` | `{ "title": "…" }` | `{ "matchId": "…", "password": "…" }`; the password is generated and shown once |
| `POST /api/matches/<id>/password` | `{}` or `{ "password": "…" }` | rotates and returns `{ "password": "…" }` (generated when the body is `{}`); closes all viewer sessions within 60 s; stores only the new salted hash |
| `POST /api/matches/<id>/end` | `{}` | ends the live match, refuses new live publishers, sends the `end` control message to connected viewers and closes current live sessions within 60 s; marks status `ended`; authenticated viewers can reconnect for stored replay |
| `POST /api/matches/<id>/access/end` | `{}` | ends viewer access: refuses new viewer sessions and closes existing sessions within 60 s; sets `accessEndedAt`; stored segments remain until match deletion |
| `DELETE /api/matches/<id>` | | operator only; allowed only after status is `ended`; deletes that match's stored segments and match-scoped avatar assets |
| `DELETE /api/avatars/<avatarId>` | | removes the avatar asset for every match (consent withdrawn) and broadcasts the updated `avatars` list; connected viewers release the loaded asset and fall back to the synthetic avatar |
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
   memory, valid until the password is rotated or access ends; ending the live match closes current live sessions, but permits re-authentication for replay until access is explicitly ended.
3. Failure: `{ "t": "denied", "retryAfterS": n }` and close code 4401. Wrong passwords from one address are slowed down: 1 s doubling
   to 5 min; the counter resets after a success (FR-034).
4. After the match (`state` `ended`) the client may send `{ "t": "seek", "frame": n }`; the relay replays stored segments from there at the
   requested rate. During a live match `seek` answers `{ "t": "denied", "reason": "live" }` in the first release (FR-036).

The password is sent only in the first socket message, never in an address, a header or a log line. The relay never logs message bodies.

## Assets

`GET /assets/<matchId>/<avatarId>/<file>` with header `Authorization: Bearer <session token>`. The token must be valid and bound to the same `matchId` in the path; missing, invalid, or differently bound tokens receive 401. Files are served with
`Cache-Control: no-store`; viewers clear any in-memory copy when an `avatars` update removes the asset.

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

Segments stay until the operator deletes the ended match. Match deletion also removes that match's avatar assets; consent withdrawal removes all copies of the avatar and notifies connected viewers. Passwords are kept only as scrypt hashes; the plaintext is returned only by match creation and password rotation.
