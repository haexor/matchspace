# Local replay validation

## Reproduce the play

Use the repository Python environment, the current static web build with local models and match data, the calibrated dual-lens recording, Blender 5.2.3 and FFmpeg with libx264 and drawtext. Run from the feature checkout. Set WEB to the web directory containing both `.output/public` and `data`, RECORDING to the second close scene and CAMERA to its calibration. Use the project's Nix shell for software WebGL where needed. Keep both checkouts in place if WEB points to a different worktree.

Use a separate output directory for each export. Keep the footage, local mesh cache, comparisons and reports private. The scripts do not install new assets into the viewer.

```sh
export OUT=data/work/replay-033
python -m unittest discover -s tests -t . -p 'test_replay*.py'
python tools/replay_export.py --web "$WEB" --scene veo-szene-nah2-ki --player opponent-66 \
  --video "$RECORDING" --camera "$CAMERA" --first 68 --count 125 --out "$OUT"
```

Check `source.mp4` and `clip.json` before rendering. The source clip rectifies the two lenses, choosing the one with more image margin for each ray. It uses the nearest video frame at each scene time. This can leave a small seam at the lens boundary. The ball track starts before the first pass candidate. The ending shows the ball moving away. The exact release time remains uncertain.

```sh
render_play() {
    blender -b --factory-startup --python-exit-code 1 --python tools/replay_render.py -- "$OUT" "$@"
}
render_play --view follow --pilot 68 84 108 168 192
render_play --view side --still 171
render_play --view follow --still 177
render_play --view side --motion corrected
render_play --view side --motion original
render_play --view follow
render_play --view recording
```

Pilot images remain in the corresponding movie directory. The same movie command resumes completed frames after an interruption. Only matching settings can reuse cached frames. The original side view links unchanged PNGs from the corrected movie and renders the frames where motion changed. Move aside a previous frame directory when changing the scene, renderer, resolution, sunlight, detail or sample count. Use `--sun`, `--no-detail`, `--width` and `--samples` for separate trials. The still defaults to 1920 × 1080 with 12 samples. Movies default to 1280 × 720 with two samples.

## Make the comparisons

Run this block in a separate shell with OUT set as above. The first pair is the complete motion comparison. The second slows two selections from the side views to one sixth speed. The overview keeps the synchronized source and all three rendered views visible together.

```sh
set -eu
cd "$OUT"
profile="font=Sans:fontsize=22:fontcolor=white:x=20:y=14"
encode_pair() {
    ffmpeg -loglevel error -xerror -y -i side-original.mp4 -i side-corrected.mp4 \
      -filter_complex "[0:v]$1,pad=iw:ih+48:0:48:color=0x17212b,drawtext=$profile:text='Original motion'[a];
                       [1:v]$1,pad=iw:ih+48:0:48:color=0x164941,drawtext=$profile:text='Corrected motion'[b];
                       [a][b]hstack" -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart "$2"
}
encode_pair 'scale=960:540' motion.mp4
encode_pair "select='between(n,24,37)+between(n,85,115)',setpts=N*6/(25*TB),fps=25,crop=640:352:320:344" feet-slow.mp4
ffmpeg -loglevel error -xerror -y -i source.mp4 -i recording-corrected.mp4 \
  -i side-corrected.mp4 -i follow-corrected.mp4 -filter_complex "
  [0:v]scale=960:540,pad=iw:ih+48:0:48:color=0x17212b,drawtext=$profile:text='Source footage'[a];
  [1:v]scale=960:540,pad=iw:ih+48:0:48:color=0x164941,drawtext=$profile:text='Recording position'[b];
  [2:v]scale=960:540,pad=iw:ih+48:0:48:color=0x164941,drawtext=$profile:text='Side view'[c];
  [3:v]scale=960:540,pad=iw:ih+48:0:48:color=0x164941,drawtext=$profile:text='Following camera'[d];
  [a][b][c][d]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0" \
  -c:v libx264 -crf 16 -pix_fmt yuv420p -movflags +faststart overview.mp4
```

## Acceptance checks

Check the start, frames 108, 168 and 188, and the final frame against the source. Verify the three corrected movies, the original side movie, the two full comparisons and the reference with the following command. Each should have 125 decoded frames, 25/1 fps and a duration of 5 seconds. The extra slow crop has a different duration.

```sh
for video in "$OUT"/{source,recording-corrected,side-corrected,side-original,follow-corrected,motion,overview}.mp4
do
    ffprobe -v error -count_frames -select_streams v:0 \
      -show_entries stream=width,height,r_frame_rate,nb_read_frames,duration "$video"
done
python -m unittest discover -s tests -t .
python -m compileall -q tools tests
```

## What the measurements mean

The local manifest records motion version, input hashes, camera, figures, event confidence and measurements in metres. The ball is an 11 cm radius sphere with approximate rolling rotation. The six figures include the subject and every posed player who came within seven metres of him during the clip. This fixed cast stays present across all 125 frames. More distant players are omitted. Garments follow the existing rig. Colour estimates come from the appearance atlas. Trim, lighting, surface detail, camera movement, boot accents and the rail are approximations. Faces use the common template. The far scenery uses flat images with limited parallax. The following view stretches the background vertically and the moving cameras omit the foreground rail.

For both motion variants the lowest visible boot vertex is aligned to the lowest heel or toe height, clamped at pitch level. The sole measurement follows the boot vertex nearest the original heel or toe joint at the start of each pair. The same vertex index is used for both frames of that pair in both variants. This approximates sliding. Rolling and uncertainty in the contact point contribute to the residual. The test does not measure stride likeness to an identified individual.

| Measure for the subject | Original | Corrected |
| --- | ---: | ---: |
| Sum of horizontal joint travel over 34 support pairs | 30.36 cm | 25.72 cm |
| Sum of horizontal boot vertex travel over those pairs | 46.00 cm | 42.43 cm |
| Lowest exported sole | 0 mm | 0 mm |
| Lowest joint | −2 mm | −2 mm |
| Frames outside joint limits | 6 | 6 |
| Peak boot vertex step across consecutive frames | 56.42 cm | 56.42 cm |

The six pre-existing range failures are at frames 110–112, 143, 165 and 170. The prototype preserves these poses. Five short lifts at frames 155–156, 164, 171–172, 177–178 and 192 raise the lower sole by up to 1.57 cm. The largest displacement of a boot vertex between variants is 3.36 cm. The result is a small support correction. Full-speed foot placement, head orientation and arm swing still need visual review.

The two attributed contact candidates are protected for three frames either side. At 108, the nearest boot vertex falls 10.7 cm inside the ball sphere. At 188, the candidate release has confidence 0.47 and the nearest boot vertex is still 39.0 cm away from the surface. The gap narrows to 12.2 cm at 190. These are existing discrepancies in the reconstruction. Both variants retain the same timing and tracks. Do not treat either boot distance as ground truth.

The camera projection check over all 125 frames leaves at least 86 pixels of clearance for the subject and 66 pixels for the ball across all three views at 720p. This checks the frame boundary only. Another player briefly overlaps the subject near frame 150 in the side view. Inspect the following camera at the same time.

## Run record

The source uses motion version `6301938`. All 24 files in a repeat export matched byte for byte with the same encoder thread count. FFmpeg auto-selects threads based on the cores available to it. When CPU affinity changed, the source video encode differed until it was repeated under the original conditions. The meshes, raw motion, indicators and textures already matched. The source video, calibration, scene metadata, tracks, poses and pitch and appearance textures retain their original SHA-256 fingerprints.

All 84 shared side frames were byte-identical before encoding. The 41 changed frames correspond to the correction mask. The subject meshes matched exactly in both seven-frame contact windows. The baseline uses the same retargeting and floor alignment as the corrected render. The comparison isolates motion changes from the different lighting and materials of the live viewer.

The complete test discovery run passed with one skip among 1,810 tests. The skipped gallery test also passed separately with the local scene directory available. All ten replay tests, compilation and the repository checks passed.

Times are wall-clock seconds on this workstation using CPU Cycles with concurrent work. They include setup and video encoding within each render invocation. Peak memory is the Blender process high-water mark. The following movie reused five pilot images, which took another 7.64 seconds including setup. The original side view reused 84 frames. These figures describe this run and are unsuitable for extrapolating real-time performance.

| Output | Seconds | Peak GiB |
| --- | ---: | ---: |
| Corrected side | 209.68 | 2.02 |
| Original side | 69.19 | 1.73 |
| Following camera | 233.62 | 2.02 |
| Side still at 171 | 28.64 | 2.48 |
| Following still at 177 | 42.06 | 2.46 |
| Recording position | 213.85 | 2.02 |

All four rendered camera sequences passed the 125-frame PNG check. The seven normal-speed MP4s each decoded to 125 frames at 25 fps (5.00 seconds). The additional foot crop decoded to 270 frames (10.80 seconds). Both stills are 1920 × 1080. All ten input fingerprints matched after rendering. Visual checks at the start, contacts and end show the action in frame. Relative to the source, the simulation is brighter and the grass more uniform. The rigid folds, repeated faces, smooth hands and distant scenery remain visible limitations. The motion comparison supports a modest reduction in sliding. It does not establish photorealism.
