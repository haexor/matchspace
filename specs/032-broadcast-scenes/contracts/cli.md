# Contract: command line (032)

New tools (`.venv/bin/python tools/…`):

| Command | Inputs | Output |
|---|---|---|
| `shot_list.py VIDEO OUT.json [--sheet DIR]` | a video | shot list (data-model), optional contact sheets per shot for checking |
| `broadcast_camera.py VIDEO SHOTS.json START END OUT.json [--init own\|pnlcalib] [--overlay CHECK.mp4]` | video, shot list, scene frame range | broadcast camera file; optional line-overlay video (FR-007) |
| `image_motion.py VIDEO START END OUT.npz` | video range | per frame pair homography, inlier count (used by broadcast_camera, also callable alone for checks) |
| `own_match.py MATCH.json CAMERA.json OUT_DIR` (existing) | local match description, broadcast camera file | base match folder for the scene build; the pitch keeps `assumed` |
| `closeups.py VIDEO SHOTS.json OUT.json [--det SCENE.det.json] [--every 5] [--shots 6,33]` | video, shot list, scene detections with colour clusters | close-up sightings, best face and back crops in `<OUT>-crops/` (local) |
| `closeup_link.py CLOSEUPS.json SCENE_DIR [--confirm PLAYER ...] [--set PLAYER=ITEM,ITEM ...]` | sightings, built scene | links written to closeups.json; proposed links listed for the owner; the owner confirms, or links by hand where the scene has no number |
| `camera_path.py CAMERA.json SCENE_DIR` | camera file, scene | `camera-path.bin` and `meta.cameraPath` |

Extended tools: every tool of the scene chain accepts a broadcast camera file where it accepts a Veo camera file today; their arguments do not change.
`veo_colors.py VIDEO DET.json --cluster` (team colours by clustering); `photo_ai.py` takes close-up crops as reference images; `face_atlas.py --source video` builds variant B.

Exit codes: 0 done; 1 input missing or invalid (message names the file); 2 a quality gate refused the result (message names the measure and its value).
