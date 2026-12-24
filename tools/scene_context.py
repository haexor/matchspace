"""Inputs and clock of a scene computation (tools/veo_scene.py), so the stages need not each carry ten single values."""
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402


@dataclass
class Run:
    """What each stage of the scene computation must know about the scene. tracks and align exist only with Veo (no_veo false)."""
    cam: dict
    no_veo: bool            # without Veo: own player tracking
    tracks: dict | None
    align: dict | None
    det: dict
    video: str
    det_path: str
    camera_path: str
    align_path: str
    start: float            # video second at which the scene begins
    squad: object           # allowed numbers per team (only without Veo) or None
    began: float

    @property
    def frames(self) -> list:
        return self.det["frames"]

    @property
    def fps(self) -> float:
        return self.det["fps"]

    @property
    def n(self) -> int:
        return len(self.det["frames"])

    @property
    def size(self) -> list:
        return self.cam["lensSize"]

    @property
    def length(self) -> float:
        return self.cam["pitch"]["length"]

    @property
    def width(self) -> float:
        return self.cam["pitch"]["width"]

    @property
    def cam_pos(self) -> list:
        return self.cam["position"]

    @property
    def lenses(self) -> tuple:
        """Lens names of one frame: left/right for the Veo panorama, the one view of a broadcast clip."""
        return frame_camera.lens_names(self.cam)

    def video_frame(self, fi) -> int:
        """Video frame of scene frame fi (detections may be sparser than the video)."""
        return int(self.frames[fi]["frame"])

    @property
    def video_frames(self) -> np.ndarray:
        """Video frame of every scene frame."""
        return np.array([fr["frame"] for fr in self.frames], int)

    def at(self, fi) -> dict:
        """The camera of scene frame fi (the same for every frame of a Veo scene)."""
        return frame_camera.at(self.cam, self.video_frame(fi))

    def clock(self, label: str) -> None:
        print(f"  [{time.time() - self.began:.0f} s] {label}", flush=True)


def load_run(veo_dir, camera_path, align_path, video, start, det_path, squad=None) -> Run:
    """Reads the camera, detections and (with Veo) the Veo tracks."""
    began = time.time()
    cam = veo_camera.load(camera_path)
    no_veo = align_path == "-"
    align = tracks = None
    if not no_veo:
        import veo_tracks   # Veo code is loaded only when a scene is computed with Veo (docs/adr/0001)
        align = json.loads(Path(align_path).read_text())
        tracks = veo_tracks.build_tracks(veo_tracks.load_export(veo_dir), align["H"])
    det = json.loads(Path(det_path).read_text())
    return Run(cam, no_veo, tracks, align, det, video, det_path, camera_path, align_path, float(start), squad, began)
