# Contract: files stored with the scene

Everything here is under `web/data/<scene>/` (git-ignored; minors). JSON is UTF-8, English keys and values, numbers rounded to 4
decimals, written atomically (`tools/atomic_write.py`).

## `fidelity/inputs.json`

```json
{ "version": 1, "camera": "data/work/veo-2026-11-01/camera.json", "video": "data/raw/veo/2026-11-01/scenes/nah_1466.mp4",
  "detections": "data/work/veo-2026-11-01/nah/nah.det.json" }
```

## `fidelity/moments.json`

```json
{ "version": 1, "frames": [12, 38, 62, 88, 112, 138, 162, 188, 212, 238], "note": "evenly spread" }
```

## `fidelity/report.json` (also `baseline.json`, `history/<stamp>.json`, `trial/report.json`)

```json
{
  "version": 1,
  "scene": "veo-szene-nah-ki",
  "inputs": { "scene": "<sha256 of meta.json, tracks.bin, poses/>", "camera": "<sha256>", "video": "<sha256 of size and first/last MiB>",
              "detections": "<sha256>", "segmenter": "<sha256 of models/yolo11x-seg.pt>", "viewer": "<sha256 of the build's index.html>",
              "code": "<git commit>" },
  "settings": { "moments": [12, 38], "every": null, "smoothSigmaPx": 1.0, "renderScale": 1.25, "quality": "standard", "shift": null,
                "regions": [{ "lens": "left", "box": [x0, y0, w, h] }, { "lens": "right", "box": [x0, y0, w, h] }] },
  "cameraCheck": { "lineMedianPx": 0.6 },
  "noiseFloor": { "positionM": 0.08, "iou": 0.86, "deltaE": { "shirt": 2.1, "shorts": 2.4, "socks": 3.0, "skin": 2.6, "hair": 3.1 },
                  "ballM": 0.05, "pitchDeltaE": 0.9 },
  "tolerances": { "item": { "positionM": 0.15 }, "mean": { "positionM": 0.03 } },
  "summary": {
    "positionM": { "mean": 0.31, "median": 0.27, "n": 142 },
    "acrossM": { "mean": 0.12 }, "alongM": { "mean": 0.27 },
    "iou": { "mean": 0.58, "median": 0.6, "n": 142 },
    "deltaE": { "shirt": { "mean": 9.4, "n": 140 }, "shorts": {}, "socks": {}, "skin": {}, "hair": {}, "all": { "mean": 10.2 } },
    "ballM": { "mean": 0.21, "n": 9 },
    "pitch": { "deltaE": 3.2, "contrastRatio": 0.9, "stripeCorrelation": 0.7 },
    "shadows": { "azimuthDeg": 40.0, "lengthRatio": 1.6 },
    "score": 41.0,
    "counts": { "measured": 142, "notMeasurable": 38, "uncertain": 0, "numberUnread": 99 },
    "origins": { "measured": 0.41, "image-ai": 0.38, "default": 0.21 }
  },
  "moments": [
    { "frame": 12, "videoFrame": 14, "twinFrame": 15, "time": 0.48, "region": "crops/0012/region.jpg",
      "regions": ["crops/0012/region.jpg", "crops/0012/region-right.jpg"],
      "players": [
        { "id": "own-6", "status": "measured", "reason": null, "uncertain": false, "numberUnread": false,
          "positionM": 0.22, "acrossM": 0.05, "alongM": -0.21, "centroidPx": [1.2, -0.8], "iou": 0.64,
          "deltaE": { "shirt": 8.1, "shorts": 6.0, "socks": null, "skin": 11.2, "hair": 5.5 }, "crop": "crops/0012/own-6.png" },
        { "id": "opponent-15", "status": "notMeasurable", "reason": "occluded" }
      ],
      "ball": { "status": "measured", "errorPx": 2.1, "errorM": 0.18 },
      "pitch": { "deltaE": 3.0, "contrastRatio": 0.92, "stripeCorrelation": 0.71 },
      "shadows": null }
  ],
  "notMeasurable": [ { "frame": 12, "id": "opponent-15", "reason": "occluded" } ],
  "comparison": { "against": "previous", "file": "history/2026-12-02T10-14-03.json",
                  "change": { "positionM": 0.0, "iou": 0.0, "deltaE.all": 0.0, "ballM": 0.0, "score": 0.0 },
                  "worse": [], "largestDrop": null },
  "run": { "started": "2026-12-02T10:20:11Z", "seconds": 214, "renderer": "llvmpipe (LLVM …)" }
}
```

- Values above are illustrative; the shape is the contract. `comparison` is absent on the first run; `largestDrop` is
  `{ frame, id, measure, change }` or `null`.
- `crops/<frame>/<id>.png`: one strip per measured player: video crop, render crop, difference (ΔE00 heat map, render outline cyan,
  video mask outline magenta), each scaled to 160 px height. `crops/<frame>/region.jpg`: video region and beauty render side by side; `region-<lens>.jpg` the same for the region of the second
lens (every lens that shows the scene has a region; the first is the lens with most of the scene).

## `fidelity/video.npz`

Cache of the video side (`video.npz` for the first region, `video-<lens>.npz` for another): `fingerprint` (string), per moment and twin the region crop's masks (packed bits), assignments, base points,
region pixel colours and pitch statistics. Rebuilt when the fingerprint differs; never read by the viewer.

## `meta.json` additions

- `light` (data-model "Light estimate"), `looks.origin`, `looks.faceVideo`, `looks.kit.teams.<team>.number`, `entities[].build.girth*`,
  `entities[].figure`. Existing fields keep their shape; readers ignore unknown fields (`parseMeta` passes through what it does not type).
