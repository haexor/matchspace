"""tools/veo_colors.py: the fixed hues of the home match and the clustering of professional kits (032 US2)."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import veo_colors  # noqa: E402

WHITE, RED, CYAN = (235, 235, 235), (40, 40, 200), (200, 190, 40)   # BGR


def clip(path, frames=6):
    """A broadcast-sized clip with four white, four red and one cyan figure standing on grass, and the matching detections."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (640, 360))
    boxes = []
    for i, colour in enumerate([WHITE] * 4 + [RED] * 4 + [CYAN]):
        x = 20 + i * 68
        boxes.append(([x, 100, x + 40, 200, 0.9], colour))
    for _ in range(frames):
        img = np.full((360, 640, 3), (40, 140, 40), np.uint8)
        for (x1, y1, x2, y2, _), colour in boxes:
            img[y1:y2, x1:x2] = colour
        writer.write(img)
    writer.release()
    return {"kind": "broadcast", "fps": 25.0, "lensSize": [640, 360],
            "frames": [{"frame": f, "t": f / 25, "main": [list(b) for b, _ in boxes]} for f in range(frames)]}


class Clustering(unittest.TestCase):
    def test_two_largest_clusters_are_the_teams(self):
        self.assertEqual(veo_colors.default_classes(np.array([5, 40, 30, 2])), {1: 0, 2: 1, 0: -1, 3: -1})

    def test_clusters_are_the_same_every_run(self):
        rng = np.random.default_rng(0)
        labs = np.concatenate([rng.normal(c, 2.0, (50, 3)) for c in ([240, 128, 128], [90, 180, 160], [200, 100, 110])])
        a, b = veo_colors.cluster(labs, 3), veo_colors.cluster(labs, 3)
        np.testing.assert_array_equal(a, b)
        found = sorted(tuple(np.round(c, -1)) for c in a)
        self.assertEqual(found, sorted([(240.0, 130.0, 130.0), (90.0, 180.0, 160.0), (200.0, 100.0, 110.0)]))

    def test_hex_of_a_lab_colour(self):
        white = cv2.cvtColor(np.uint8([[[255, 255, 255]]]), cv2.COLOR_BGR2LAB)[0, 0]
        self.assertEqual(veo_colors.lab_hex(white.astype(float)), "#ffffff")

    def test_clip_is_split_into_teams_and_named_classes(self):
        with tempfile.TemporaryDirectory() as tmp:
            video, det_path = Path(tmp) / "clip.mp4", Path(tmp) / "clip.det.json"
            det_path.write_text(json.dumps(clip(video)))
            veo_colors.main_cluster(video, det_path, 3)
            det = json.loads(det_path.read_text())
            classes = [b[5] for b in det["frames"][0]["main"]]
            self.assertEqual(len(set(classes[:4])), 1)
            self.assertEqual(len(set(classes[4:8])), 1)
            self.assertNotEqual(classes[0], classes[4])
            self.assertEqual(sorted({classes[0], classes[4]}), [0, 1])
            self.assertEqual(classes[8], -1)   # the one cyan figure is no team
            cyan = next(int(c) for c, n in enumerate(det["colourClusters"]["counts"]) if n == len(det["frames"]))
            veo_colors.main_cluster(video, det_path, 3, classes=f"{cyan}:2")
            det = json.loads(det_path.read_text())
            self.assertEqual([b[5] for b in det["frames"][0]["main"]], [-1] * 8 + [2])   # unnamed clusters are -1


if __name__ == "__main__":
    unittest.main()
