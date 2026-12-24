# Contract: Commands per role

All are Python modules run from the repository root of a checkout or from the unit's installed copy. Options in brackets are optional.
Secrets come from the environment (names in `.env.example`), never from arguments or files in git. Exit code 0 on success, 2 on bad
arguments, 3 when a required check fails (for example a failed calibration), 1 otherwise. Messages go to standard error, results to
standard output.

## Unit (`live/unit`)

```text
python -m live.unit record --device DEV --out DIR --unit-id ID [--fps 30]
python -m live.unit run    --device DEV --out DIR --unit-id ID --fusion URL [--config FILE]
python -m live.unit replay VIDEO --unit-id ID --fusion URL [--speed 1.0]
```

`record` writes the Matroska file and the frame-time index only (Phase A). `run` records and analyses and talks to fusion. `replay`
feeds a recorded video through the same analysis as a camera would, so fusion, relay and viewer can be tested without hardware.

## Calibration (`live/calib`)

```text
python -m live.calib intrinsics IMAGES... --out FILE [--board 9x6 --square-mm 25 --camera-serial SN]
python -m live.calib extrinsics --video FILE --intrinsics FILE --out FILE [--pitch LENGTHxWIDTH] [--side minus|plus] [--along METRES] [--unit-id ID] [--match-id ID]
python -m live.calib check --calibration FILE --video FILE
```

`extrinsics` prints the calibration report (data-model.md) and exits 3 when the verdict is `failed`. `--side` names the touchline the camera stands behind
(`minus`: y negative): the pitch markings look the same from both touchlines, so without it the result may be the mirrored position. `--video` may also be a still image.

## Fusion (`live/fusion`)

```text
python -m live.fusion run --match ID --units U1,U2 --relay URL [--unit-port N] [--local-only] [--data DIR]
python -m live.fusion consolidate --match ID --data DIR --out SCENE_DIR
```

`run` starts the unit server (default port 8781, configurable with `--unit-port`), the time service check, the operator console and the uplink; `--local-only` skips the relay.
`consolidate` joins the segments of a match into a scene folder (contracts/live-scene.md).

## Relay (`live/relay`)

```text
python -m live.relay serve [--port N] [--data DIR]
python -m live.relay hash-password           # prints a scrypt hash for a password read from the terminal
```

## Enrolment (`live/enrol`)

```text
python -m live.enrol serve --match ID [--data DIR]
python -m live.enrol import --record ID --front FILE --back FILE   # images from any camera of the enrolment area
python -m live.enrol build --record ID           # builds the avatar from the record's images
python -m live.enrol accept --record ID          # stores the avatar and identification data, deletes the raw images
python -m live.enrol withdraw --record ID        # deletes avatar and identification data, notifies the relay
python -m live.enrol retention [--dry-run]       # deletes unaccepted raw images once they are 6 days old; run at least daily
```

## Evaluation (`live/eval`)

```text
python -m live.eval report --recordings DIR_A DIR_B --calibrations A.json B.json --intrinsics LENS_A.json LENS_B.json \
    --reference FILE --board NAME --model POSE.onnx [--ball-model DETECT.onnx] [--backend onnx] [--input-size 1280] \
    [--bench-seconds 5400] [--stride 1] --out REPORT.json
python -m live.eval compare REPORT_1.json REPORT_2.json ...
```

`--recordings` are unit folders as `live.unit record` writes them (`rec-NNNNNN.mkv` and `index.csv` with `frame,time_ns,file`; `file` is the NNNNNN of the frame's file); the flash marks in them put the
units on one timeline. `report` runs the detector and pose model of the named board on the frames around the reference points, benchmarks
the same model for `--bench-seconds` (the pilot uses 90 minutes), writes the EvaluationReport and exits 3 when SC-005 or SC-006 is missed
(2 for arguments that do not fit together, 1 for unreadable input or an unavailable backend). `compare` prints one line per board.
