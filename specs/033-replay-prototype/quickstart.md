# Planned validation

Use the repository Python environment, the current static web build with local models and match data, the calibrated dual-lens recording, Blender and FFmpeg. Run from the feature checkout with WEB and RECORDING set to the local web directory and source clip, CAMERA to its calibration.

```sh
python -m unittest discover -s tests -p 'test_replay*.py'
python tools/replay_export.py --web "$WEB" --scene veo-szene-nah2-ki --player opponent-66 \
  --video "$RECORDING" --camera "$CAMERA" --first 68 --count 125 --out data/work/replay-033
blender -b --factory-startup --python-exit-code 1 --python tools/replay_render.py -- \
  data/work/replay-033 --view side --motion corrected --still 168
```

Check the pilot image, contact drift, limits and clearance first. Render recording, side and follow with corrected motion and side with original motion. Check frames 68, 108, 168, 188 and 192 against the recording. Verify 125 frames at 25 fps with ffprobe and compare input fingerprints before and after. Keep all media local.
