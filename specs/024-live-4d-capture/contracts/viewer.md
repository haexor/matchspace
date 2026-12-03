# Contract: Viewer, operator console and enrolment pages

All three are pages of the existing Nuxt app (`web/`). Texts come from `web/i18n/locales/{de,en}.json` under the keys `live.*`,
`operator.*` and `enrol.*` (German and English). Settings apply on selection with no save button; errors appear as toasts.

## `/live`

| Part | Rule |
|---|---|
| Address | `/live?match=<id>` plus the optional fragment `#pw=<password>`. Further parameters as on `/`: `mode`, `player`, `zoom`, `orbit`, `tilt`, `view`, `ui`, `labels`, and `quality=low\|standard\|high` |
| Password | read from the fragment, sent in the first socket message, then removed from the address bar; if absent or wrong the page shows a password field (FR-033); the page refuses an unencrypted connection except on localhost (FR-037) |
| States | `connecting`, `needPassword`, `denied` (with the wait time), `live`, `delayed` (no segment for 2 s), `reconnecting`, `ended`, `full` |
| Status bar | state, units contributing, a hint where coverage is below two units, a note where light is poor (FR-019) |
| Time | the page plays a fixed delay behind the newest segment (default 1 s) and interpolates between frames; the delay shrinks while the buffer is full and grows when it runs dry |
| Avatars | synthetic figure of the team kit until a personal avatar is loaded; identity changes swap the avatar without a visible jump; a flagged entity shows the synthetic avatar (FR-030) |
| Level of detail | the level follows the measured frame time: above 33 ms mean over 5 s it drops one level of avatar detail, below 20 ms for 30 s it may rise; the user can override with `quality` (FR-035, SC-015) |
| Viewpoints | free camera, follow player, follow ball, top view: the controls of `/` (FR-018) |
| Rewind | none in the first release (FR-036); after the match `ended` offers the timeline of feature 006 |
| Storage | nothing is kept in the browser except the chosen level |

Messages shown (keys): `live.state.*`, `live.coverage`, `live.lightPoor`, `live.password.*`, `live.error.*`.

## `/operator` (served by the fusion node on the local network)

Reachable only through the laptop's local address with a token printed when fusion starts. Sections:

1. **Units**: one row per unit with state and the Health record, coloured by the warning rules of data-model.md; a unit missing for
   10 s turns red (SC-008).
2. **Ready check**: per unit a snapshot with the pitch lines overlaid, the calibration report and a verdict; a button repeats it. The
   match cannot start live while a listed unit is `failed` unless the operator accepts it explicitly.
3. **Start and stop all units**; a button that writes a time mark to every unit (the flash test, R6).
4. **Flags**: entities with an uncertain identity; selecting one shows the candidates (enrolled players of the team by score) and a
   button to assign or to keep the synthetic avatar (FR-030).
5. **Share**: copy the link with its fragment password or show its QR code; rotate the password; end the match for replay; or end viewer
   access (FR-033, FR-034). The operator UI holds the current plaintext only in memory after match creation or password rotation; it is cleared
   on console reload or fusion restart. After either, Share requires a password rotation and uses the newly returned password. The relay never
   offers the old password again. Ending the match allows authenticated replay; ending viewer access blocks new sessions and closes current ones.
6. **Uplink**: mobile uplink rate, newest segment age on the relay, backlog to upload.

## `/enrol` (served by the fusion node, used on a tablet or the laptop)

Steps per player: choose team and shirt number; record consent (who gave it: player or guardian; the operator confirms it was given;
no signature image is stored); add the front image and the back image with the number visible (taken with the enrolment area's own cameras, uploaded or
imported from files; the match units are not used); review and retake; save. A list
shows each record with the avatar state and buttons: accept avatar, enrol again, withdraw consent (deletes within the rules of
data-model.md). A count of records without consent or without an accepted avatar is shown, because those players appear synthetic.

## Frame budget

Reference device: an average phone of the last four years. The page's measured frame time is written to `<html data-frame-ms>` as on the
existing pages so `tools/viewer_shot.py --frame-time` can measure it.
