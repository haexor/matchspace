# Quickstart: validating Live 4D Match Capture

Each scenario proves one phase end to end. Commands are those of `contracts/cli.md`; data layouts are in `data-model.md` and the
contracts. Numbers in brackets are the success criteria of the spec. Run the Python tests with `python -m unittest discover -s tests/live`
and the viewer tests with `nix develop --command pnpm -C web test`.

## Phase A: record and evaluate (story 1)

**Prerequisites**: two units with camera, board, SSD and battery; a laptop; a router; a home match or a training session in daylight.

1. Per camera: `python -m live.calib intrinsics IMAGES... --out intrinsics-U1.json` (once per lens).
2. At the pitch, set up the two units outside the touchlines on masts and start the time service (chrony). Before the match, make a short
   setup recording from each camera with the pitch lines visible using `python -m live.unit record --device DEV --out setup-U1 --unit-id U1` (and U2), then stop it. The recorder writes `setup-U1/U1/rec-000000.mkv` and `index.csv`.
3. Run `python -m live.calib extrinsics --video setup-U1/U1/rec-000000.mkv --intrinsics intrinsics-U1.json --out cal-U1.json --unit-id U1 --side minus` (and U2 with
   `--side plus`); every report must show verdict `ok` before the match recording begins.
4. Record the match with `python -m live.unit record --device DEV --out rec-U1 --unit-id U1` on each unit. Show a flash (a white phone screen or a torch)
   to both cameras at the start and at the end; the evaluation finds it in the recordings. `docs/live-capture/README.md` has the whole set-up.
5. After the match, compare the first and the last minute of each recording against the calibration. The command `python -m live.calib check --calibration cal-U1.json --video rec-U1/U1/rec-000000.mkv`
   arrives with the drift check (task T036); weak or failed sections are then excluded from live positions until recalibrated.
6. Put a person on marked positions during warm-up and write their pitch coordinates into a reference file.
7. `python -m live.eval report --recordings rec-U1/U1 rec-U2/U2 --calibrations cal-U1.json cal-U2.json --intrinsics intrinsics-U1.json intrinsics-U2.json --reference ref.json --board NAME --model MODEL.onnx --out report-NAME.json`
   on each candidate board, then `python -m live.eval compare report-*.json`.

**Expected**: each recording covers the whole match with at most 1 s missing in total (SC-002); the time offset between the units is
known to better than one frame; the report shows detection rates by distance, 3D error against the references and frames per second;
at least one board meets SC-006 and the report states whether SC-005 is within reach. Setting up two units took 30 minutes or less
(SC-001).

## Phase B: live scene from two units (story 2)

**Prerequisites**: Phase A accepted; the relay running (loopback for a first test); the viewer built.

1. Without hardware, start the relay: `python -m live.relay serve --port 8780 --data data/work/relay-data`. Create a match with
   `curl -X POST http://127.0.0.1:8780/api/matches -H "Authorization: Bearer $LIVE_OPERATOR_KEY" -H "Content-Type: application/json" -d '{"title":"replay test"}'`; retain the returned `matchId` and `password`.
2. Start fusion using that `matchId`: `python -m live.fusion run --match MATCH_ID --units U1,U2 --relay ws://127.0.0.1:8780 --unit-port 8781`, then run
   `python -m live.unit replay rec-U1/video.mkv --unit-id U1 --fusion ws://127.0.0.1:8781` and
   `python -m live.unit replay rec-U2/video.mkv --unit-id U2 --fusion ws://127.0.0.1:8781`.
3. Open `/live?match=MATCH_ID` in a browser and enter the returned password; open it again with `#pw=PASSWORD` and check that the
   password leaves the address bar.
4. Keep a unit running and recording while disconnecting its link to fusion for four minutes, then restore the link. Separately stop the
   uplink for four minutes and restore it.
5. At the pitch: repeat with real units for 90 minutes, a clock visible on a screen in view of a camera and a viewer on a phone.

**Expected**: the scene plays within 5 s of opening (FR-018) and stays within 3 s of reality, 5 s at the 95th percentile (SC-003); the
unit outage loses nothing in its recording and the scene catches up within 60 s after the link returns (SC-007); the uplink averages at
most 1.5 Mbit/s (SC-004); at least 90% of players in the area seen by two units are present for at least 90% of the time, with median
ground-position error at most 0.5 m and 90th-percentile error at most 1.0 m against the reference (SC-005); the status bar shows the outage and the
recovery; the operator console shows the lost unit within 10 s (SC-008); on an average phone the viewer holds 30 frames/s (SC-015).
A wrong password is refused and repeated wrong passwords are slowed down; rotating the password closes the open session within 60 s.

## Phase C: enrolment and personal avatars (story 3)

**Prerequisites**: Phase B accepted; a squad that agreed to be enrolled.

1. `python -m live.enrol serve --match test`, open `/enrol` on a tablet, enrol each player (consent, front, back, number); time each one.
2. `python -m live.enrol build --record ID` and review; `python -m live.enrol accept --record ID`.
3. Publish before kick-off, run a live match (or replay) and watch the scene.
4. `python -m live.enrol withdraw --record ID` for one player; `python -m live.enrol retention` after seven days in a test folder with
   dated files.

**Expected**: each player takes 3 minutes or less and a squad of 20 takes 45 minutes or less (SC-011); at kick-off every accepted avatar
is on the relay and nothing but poses travels during the match (SC-013); enrolled players with consent show the right avatar at least
95 % of the time and a wrong personal avatar at most 1 % (SC-012); a player without a record, without consent or with a flagged identity
appears as a complete synthetic body; after the withdrawal the player is synthetic in the next match and no avatar or identification file
remains within 24 hours; no raw image is older than seven days (SC-014).

## Phase D: six units (story 4)

Set up all six; the ready check shows every pitch zone covered by at least two units; a player crossing zones keeps the same avatar;
switch one unit off and see the coverage hint appear while the scene continues.

## Phase E: refined replay (story 5)

`python -m live.fusion consolidate --match ID --data DIR --out SCENE_DIR`; run feature 008's pipeline on the recordings; attach the result
as the refined version; open the match and switch between live and refined at the same moment. **Expected**: both share clock and
coordinates; the difference report lists position and pose differences per scene; the whole step takes one day or less (SC-010).
