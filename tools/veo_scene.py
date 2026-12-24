#!/usr/bin/env python3
"""Turns a short Veo scene into positions and body poses for the viewer.

Procedure (detection from tools/veo_detect.py + veo_colors.py, keypoints from tools/veo_keypoints.py), one module per stage:
  1. Chain boxes over time into chains and assign them to the Veo tracks, i.e. assign
     shirt numbers. Comparison is done on the ground in metres (camera model from tools/veo_camera.py).
     Body height from the box height, remove outliers, smooth (tools/scene_boxes.py).
  2. Measure the position of each player ourselves: foot point of the box on the ground, smoothed. Veo only
     supplies the shirt number and fills gaps (tools/scene_positions.py).
  3. Collect the 2D keypoints of each player's boxes (ViTPose).
     Players on the ground (fouled, fallen) are recognised by the box: very low or wider than tall.
     The person detector often misses flat-lying players entirely. Therefore, where a
     player has no box but Veo carries his position on, keypoints are searched for in an enlarged
     crop anyway. The pose on the ground (falling, lying,
     sitting up, getting up) is read directly from the 2D keypoints as a side view
     (tools/scene_keypoints.py).
  4. Pose: for each player the motion is searched that lies on the keypoints in the camera image
     and, in everything the image leaves open (depth, occluded joints, gaps), follows a
     natural motion in step with the visible steps (tools/pose_fit.py).
  5. Limits of the body (tools/pose_limits.py), smoothing, ground: every figure has a complete,
     possible skeleton in every frame. Standing feet stay in place
     (tools/scene_poses.py). Writing the scene: tools/scene_output.py.

Limits: one viewing angle, players only about 55 pixels tall. What happens across the viewing direction
is measured; the depth of the pose is inferred. Feet are always on the
ground, jumps are lost.

Usage:
    .venv/bin/python tools/veo_scene.py VEO_DIR CAMERA.json VEO_ALIGN.json VIDEO START_S DETECTIONS.json BASE_MATCH OUTPUT_MATCH
Without Veo (own player tracking from tools/track_players.py, shirt numbers read from the video ourselves): VEO_DIR and
VEO_ALIGN.json as "-", optionally --squad SQUAD.json at the end (allowed numbers per team). Of BASE_MATCH only pitch, backdrop, teams and clock are then taken over.
The parts without Veo (tracks, ball) are in tools/own_scene.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jersey_identity  # noqa: E402
from scene_boxes import observe, smooth_boxes  # noqa: E402
import body_contact  # noqa: E402
import motion_raw  # noqa: E402
from scene_context import load_run  # noqa: E402
from scene_keypoints import fill_gaps, floor_poses, gather_joints  # noqa: E402
import frame_camera  # noqa: E402
import scene_fill  # noqa: E402
from scene_output import finish_scene, write_scene  # noqa: E402
from scene_poses import fit_poses  # noqa: E402
from scene_positions import load_game, measure_positions  # noqa: E402


def main(veo_dir, camera_path, align_path, video, start, det_path, base_dir, out_dir, squad=None):
    run = load_run(veo_dir, camera_path, align_path, video, start, det_path, squad)
    observed = observe(run)
    smooth, heights = smooth_boxes(run, observed)
    run.clock("Boxes assigned")
    joints = gather_joints(run, observed, smooth)
    fill_gaps(run, observed, smooth, heights, joints)
    floor = floor_poses(run, observed, smooth, heights, joints)
    game = load_game(run, observed, base_dir, out_dir)
    measure_positions(run, observed, joints, floor, game)
    result = fit_poses(run, observed, smooth, joints, floor, game)
    touched, biggest = body_contact.keep_apart(game.xy, game.slots)
    if touched:
        print(f"Minimum distance {body_contact.MIN_DISTANCE} m between players: pushed apart in {touched} frames (by at most {biggest:.2f} m)", flush=True)
    carried = write_scene(run, game, result)
    panning = frame_camera.is_broadcast(run.cam)
    closed = scene_fill.fill_scene(out_dir, backup=False, panning=panning, picture=scene_fill.empty_picture(run.cam, run.det) if panning else None)      # nothing may vanish and reappear (tools/scene_fill.py)
    motion_raw.merge(out_dir, closed["merged"])               # joined tracks keep the readings of both pieces
    print(f"Gaps closed (tools/scene_fill.py): {len(closed['merged'])} tracks joined, {len(closed['dropped'])} too short ones removed, {len(closed['filled'])} figures filled", flush=True)
    finish_scene(run, game, result, carried, closed["merged"])      # events, quality and the check cover the closed paths


if __name__ == "__main__":
    args = sys.argv[1:]
    squad = None
    if "--squad" in args:   # optional: numbers the teams wear (only without Veo)
        i = args.index("--squad")
        try:
            squad = jersey_identity.load_squad(args[i + 1])
        except (IndexError, jersey_identity.SquadError) as err:
            sys.exit(f"Squad: {err}")
        del args[i:i + 2]
    if len(args) != 8:
        sys.exit(__doc__)
    main(*args, squad=squad)
