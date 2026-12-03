# Setting up live capture on the day

For two people, two units and a laptop. The target is **30 minutes from arrival to a running recording** (SC-001). The times in the
table are planning figures; the pilot (task T027) replaces them with measured ones.

Everything below works today for **recording and offline evaluation** (Phase A). Steps marked *later* get a button in the operator
console in Phase B (`/operator`: ready check, flash mark, start and stop for all units).

## Before you leave

- Both batteries charged, spares packed (`hardware.md`).
- SSDs have at least 250 GB free (the unit warns under 10 GB).
- The lens intrinsics exist for each camera, made once per lens: `python -m live.calib intrinsics IMAGES... --out intrinsics-SERIAL.json`
  with at least 6 pictures of a checkerboard. Check the `rmsPixels` it prints; a high value means a new set of pictures.
- The laptop has this repository, the models and the calibration commands. The camera units have the `live` package from
  `live/pyproject.toml` with the `unit` extra.

## At the pitch

| Step | Who | Target |
|---|---|---|
| 1. Place the masts | both | 10 min |
| 2. Router and laptop, time service | one | 5 min, in parallel with 1 |
| 3. Power up units, check the picture | both | 5 min |
| 4. Calibrate each unit | one per unit | 5 min |
| 5. Flash test, start recording | both | 5 min |

### 1. Place the masts

- **Nothing stands on the pitch.** Masts go outside the touchlines (and goal lines for later layouts), up to 5 m beyond the lines, so
  that no mast, guy line, peg or cable crosses a line or the playing area (FR-002).
- Pilot layout: one unit behind each of the **two opposite touchlines**, near the halfway line, so that each unit sees the whole pitch
  and the near-side touchline is covered by the opposite unit. Raise the mast to 5 m, tighten the guy lines and aim the camera at the
  middle of the pitch. Wind sway ends in calibration drift, so a firm mast matters more than a perfect aim.
- Note for each unit which touchline it stands behind. The calibration needs it (step 4).

### 2. Router, laptop and time service

- Put the router and the laptop **outside the pitch**, within reach of the masts. Switch the router on and connect the laptop to it.
- Start the laptop as the time server for the local network. With `chrony`, put into `chrony.conf` (the address range is the router's):

  ```text
  local stratum 10
  allow 192.168.8.0/24
  ```

  and restart it. On each unit, set the laptop as the only time source (`server LAPTOP_IP iburst`, `makestep 1 3`) and let it settle.
  This set-up has not been run on real units yet; the pilot confirms it. The unit's recording index uses the unit clock, and the flash
  marks in step 5 measure the remaining offset, so a few milliseconds of NTP error are not the limit.

### 3. Power up and check the picture

- Connect each camera and power each unit. Look at one frame from each camera: pitch lines visible, no strong backlight into the lens,
  the whole length of the near touchline and the far one in view.
- Camera controls are set by the recorder (manual exposure, default 2 ms; raise it in the shade with `--exposure-ms`). White balance
  stays automatic because the camera has no manual mode.

### 4. Calibrate each unit

Make a short recording with the lines visible and stop it after a few seconds:

```text
python -m live.unit record --device /dev/video0 --out setup-U1 --unit-id U1
python -m live.calib extrinsics --video setup-U1/U1/rec-000000.mkv --intrinsics intrinsics-SERIAL.json \
    --out calibration-U1.json --unit-id U1 --match-id MATCH --side minus
```

`--side` is `minus` for a unit behind the touchline on the negative side of the pitch, `plus` for the opposite one. The pitch markings
look the same from both sides, so without it the result can be mirrored. The command prints the calibration report and exits with 3 when
the verdict is `failed`.

- `ok`: continue.
- `weak`: aim again or firm up the mast and repeat; use it only if there is no time left, and say so in the notes.
- `failed`: check `--side`, that the lines are in view and not hidden by shadows or boards, then repeat.

The drift check during the match arrives with Phase B (task T036); in Phase A, compare the first and last minute of the recording
afterwards.

### 5. Flash test and start the recording

1. Start the recording on every unit: `python -m live.unit record --device DEV --out rec-U1 --unit-id U1` (the same on the other unit).
2. **Flash:** hold a phone with a full-white screen at full brightness, or a torch, in front of the lens of each camera, one after the
   other, for about a second. If one flash cannot be seen by both cameras, show it to each and write down the clock time of each.
   The evaluation finds the flash in each recording and puts the units on one timeline.
3. Check one recording after a minute: the folder `rec-U1/U1/` holds `rec-000000.mkv` and `index.csv`, and the file grows.
4. *Later:* the ready check in the operator console shows battery, storage, temperature and calibration verdict of every unit in one view.
   For now, read them from the units.

## During the match

Do not touch the masts. If a unit stops, restart the same `record` command; the recorder continues the index and numbers the next file
(a crash costs at most the last 10 minutes' file tail, and the service file `live/unit/systemd/live-unit-record.service` restarts the
recording after a failure).

## Ending a recording

1. Show the **end flash** to every camera, as at the start.
2. Stop the recording with Ctrl+C (or `systemctl stop`) on every unit. Wait until the command has ended so that the last file is closed.
3. Check for missing time (SC-002 allows at most 1 second over 90 minutes):

   ```text
   python -c "from live.unit import recorder; r = recorder.read_index('rec-U1/U1/index.csv'); print(recorder.missing_seconds([t for _, t in r], 30))"
   ```

4. Copy the unit folders (`rec-U1/U1`, `rec-U2/U2`) off the SSDs; keep the calibration files with them.
5. Write down the pitch positions of the warm-up reference (a person on marked spots with the time) into the reference file, as
   described in `specs/024-live-4d-capture/quickstart.md`, Phase A step 6.

## Evaluating a recording

```text
python -m live.eval report --recordings rec-U1/U1 rec-U2/U2 --calibrations calibration-U1.json calibration-U2.json \
    --intrinsics intrinsics-SERIAL1.json intrinsics-SERIAL2.json --reference reference.json --board NAME --model models/yolo11x-pose.onnx \
    --out report-NAME.json
python -m live.eval compare report-*.json
```

Run it on every candidate board. The report states SC-005 (position accuracy) and SC-006 (analysis speed without throttling).
