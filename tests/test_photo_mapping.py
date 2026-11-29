"""Mapping of the avatar onto the photos (tools/photo_mapping.py): eye and ear height as mapping levels, projection of body and arms, masks of person, grass and skin, back patch."""
import unittest
from unittest import mock

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import photo_mapping as pm


def keypoints(eye_l, eye_r, conf_l=0.9, conf_r=0.9):
    kp = np.zeros((17, 2))
    conf = np.zeros(17)
    kp[1], kp[2] = eye_l, eye_r
    conf[1], conf[2] = conf_l, conf_r
    return kp, conf


class EyeLineTest(unittest.TestCase):
    def test_mean_of_both_eyes(self):
        kp, conf = keypoints((100, 200), (140, 210))
        v, u = pm.eye_line(kp, conf, 0.5)
        self.assertAlmostEqual(v, 205.0)
        self.assertAlmostEqual(u, 120.0)

    def test_uncertain_eye_is_ignored(self):
        kp, conf = keypoints((100, 200), (140, 400), conf_r=0.1)
        v, u = pm.eye_line(kp, conf, 0.5)
        self.assertAlmostEqual(v, 200.0)
        self.assertAlmostEqual(u, 100.0)

    def test_no_certain_eye_gives_none(self):
        kp, conf = keypoints((100, 200), (140, 210), conf_l=0.1, conf_r=0.2)
        self.assertIsNone(pm.eye_line(kp, conf, 0.5))


class EarPointTest(unittest.TestCase):
    def test_uses_the_certain_ear_only(self):
        kp, conf = np.zeros((17, 2)), np.zeros(17)
        kp[3], kp[4] = (575, 164), (568, 149)
        conf[3], conf[4] = 0.98, 0.01
        self.assertEqual(pm.ear_point(kp, conf, 0.4), (164.0, 575.0))

    def test_no_certain_ear_gives_none(self):
        self.assertIsNone(pm.ear_point(np.zeros((17, 2)), np.zeros(17) + 0.1, 0.4))


class PhotoMappingTest(unittest.TestCase):
    def test_arm_is_rotated_from_t_pose_into_the_photo_arm(self):
        # left arm in the T: shoulder (0.2, 1.4), elbow (0.5, 1.4); in the photo (back view) it hangs: shoulder (400, 300), elbow (400, 600)
        joints = {"upperarm_l": np.array([0.2, 1.4, 0.0]), "lowerarm_l": np.array([0.5, 1.4, 0.0]), "hand_l": np.array([0.8, 1.4, 0.0])}
        kp = np.zeros((17, 2))
        kp[5], kp[7], kp[9] = (400, 300), (400, 600), (400, 900)
        fm = {"kp": kp, "conf": np.ones(17), "view": "back"}
        pts = np.array([[0.2, 1.4, 0.0], [0.5, 1.4, 0.0], [0.35, 1.45, 0.0]])        # shoulder, elbow, middle 5 cm above
        u, v = pm.project_arm(fm, "upperarm_l", pts, joints)
        self.assertAlmostEqual(u[0], 400, delta=1e-6)
        self.assertAlmostEqual(v[0], 300, delta=1e-6)
        self.assertAlmostEqual(u[1], 400, delta=1e-6)       # elbow in the photo
        self.assertAlmostEqual(v[1], 600, delta=1e-6)
        self.assertAlmostEqual(v[2], 450, delta=1e-6)       # half the distance
        self.assertAlmostEqual(u[2], 400, delta=1e-6)       # only the bone axis is mapped: the offset across the bone is dropped (no jagged edges at the arm)

    def test_unsure_keypoints_skip_the_arm(self):
        conf = np.ones(17)
        conf[7] = 0.2
        fm = {"kp": np.zeros((17, 2)), "conf": conf, "view": "front"}
        joints = {"upperarm_l": np.zeros(3), "lowerarm_l": np.array([0.3, 0, 0]), "hand_l": np.array([0.6, 0, 0])}
        self.assertIsNone(pm.project_arm(fm, "upperarm_l", np.zeros((1, 3)), joints))

    def test_side_view_maps_depth_to_the_image_width_in_the_facing_direction(self):
        # side view: figure looks towards the left of the image (dir −1), 100 px per metre; front (+z) lies left of the plane centre
        fm = {"side": True, "dir": -1.0, "scale": 100.0, "view": "left",
              "y": np.array([0.0, 1.0, 2.0]), "v": np.array([500.0, 300.0, 100.0]), "u": np.array([400.0, 400.0, 400.0]), "z": np.array([0.0, 0.0, 0.0])}
        pts = np.array([[0.0, 1.0, 0.0], [0.0, 1.0, 0.2], [0.0, 1.0, -0.1], [5.0, 1.0, 0.0]])
        u, v = pm.project(fm, pts)
        self.assertEqual(list(v), [300.0] * 4)
        self.assertAlmostEqual(u[0], 400.0)
        self.assertAlmostEqual(u[1], 380.0)         # 20 cm forward: 20 px to the left
        self.assertAlmostEqual(u[2], 410.0)         # 10 cm backward: 10 px to the right
        self.assertAlmostEqual(u[3], 400.0)         # width (x) plays no role in the side view

    def test_camera_directions_of_the_four_views(self):
        self.assertEqual(list(pm.FACE["left"]), [1.0, 0.0, 0.0])      # camera left of the player: avatar +x
        self.assertEqual(list(pm.FACE["back"]), [0.0, 0.0, -1.0])
        self.assertEqual(set(pm.FACE), {"back", "front", "left", "right"})

    def test_snap_inside_moves_gap_pixels_to_the_nearest_sleeve_pixel(self):
        inner = np.zeros((20, 20), bool)
        inner[:, :5] = True
        sy, sx, dist = pm.snap_inside(inner)
        self.assertEqual((sy[7, 12], sx[7, 12]), (7, 4))
        self.assertEqual(sx[3, 2], 2)
        self.assertGreater(dist[7, 12], 0)

    def test_grass_mask_ignores_the_person_and_catches_grass_in_a_gap(self):
        img = np.zeros((60, 60, 3), np.uint8)
        img[:] = (52, 125, 100)           # grass (BGR)
        img[:, 25:35] = (20, 20, 160)     # person (red)
        person = np.zeros((60, 60), bool)
        person[:, 20:40] = True           # mask larger than the person (fills the gap)
        grass = pm.grass_mask(img, person)
        self.assertTrue(grass[30, 22])    # grass inside the mask
        self.assertFalse(grass[30, 30])   # shirt

    def test_skin_like_keeps_skin_and_drops_jersey_and_grass(self):
        img = np.zeros((4, 4, 3), np.uint8)
        img[0, 0] = (110, 140, 200)            # skin (BGR)
        img[0, 1] = (30, 30, 200)              # red shirt
        img[0, 2] = (40, 140, 50)              # grass
        ref = pm.cv2.cvtColor(np.uint8([[[110, 140, 200]]]), pm.cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)
        like = pm.skin_like(img, np.ones((4, 4), bool), ref)
        self.assertTrue(like[0, 0])
        self.assertFalse(like[0, 1])
        self.assertFalse(like[0, 2])


class BackPatchTest(unittest.TestCase):
    def setUp(self):
        n = 400
        cols, rows = np.meshgrid(np.arange(n), np.arange(n))
        self.image = np.stack([cols, rows, np.zeros_like(cols)], axis=-1).astype(np.float32).clip(0, 255)
        # height 1.0 m is at the bottom (v 300), 2.0 m at the top (v 100); centre u = 200, 500 pixels per metre
        self.fm = {"y": np.array([1.0, 2.0]), "v": np.array([300.0, 100.0]), "u": np.array([200.0, 200.0]), "sx": np.array([500.0, 500.0]), "view": "back"}

    def test_patch_axes_match_the_viewer(self):
        patch = pm.back_patch(self.fm, self.image, 1.5, half=0.1, size=32)
        self.assertEqual(patch.shape, (32, 32, 3))
        # viewer: u grows against x; in the photo from behind player-left (x > 0) stands on the left in the image, so the image column grows with u: column (channel 0) rises to the right
        self.assertGreater(int(patch[16, -1, 0]), int(patch[16, 0, 0]))
        # top row = top = greater height = smaller v: row (channel 1) rises downwards
        self.assertGreater(int(patch[-1, 16, 1]), int(patch[0, 16, 1]))

    def test_patch_centre_is_the_requested_height(self):
        patch = pm.back_patch(self.fm, self.image, 1.5, half=0.1, size=32)
        self.assertAlmostEqual(float(patch[16, 16, 1]), 200.0, delta=6.0)      # height 1.5 m -> v 200


class ProjectionTest(unittest.TestCase):
    def fm(self, with_eyes):
        y = [1.45, 1.81]
        v = [300.0, 100.0]       # shoulder, crown of the mask (tip of the hair)
        if with_eyes:
            y = [1.45, 1.699, 1.81]
            v = [300.0, 180.0, 100.0]     # eyes in the photo higher up than on a straight connection
        return {"y": np.array(y), "v": np.array(v), "u": np.full(len(y), 128.0), "sx": np.full(len(y), 500.0), "view": "front"}

    def test_eye_level_pins_photo_eyes_to_avatar_eyes(self):
        _, v = pm.project(self.fm(True), np.array([[0.0, 1.699, 0.0]]))
        self.assertAlmostEqual(float(v[0]), 180.0)

    def test_without_eyes_the_row_is_interpolated(self):
        _, v = pm.project(self.fm(False), np.array([[0.0, 1.699, 0.0]]))
        self.assertNotAlmostEqual(float(v[0]), 180.0, places=0)


class InnerMaskTest(unittest.TestCase):
    def test_keeps_the_inside_of_the_person_and_drops_the_edge_and_the_grass_next_to_it(self):
        mask = np.zeros((20, 20), bool)
        mask[5:15, 5:15] = True
        grass = np.zeros((20, 20), bool)
        grass[:, 12] = True
        inner = pm.inner_mask({"mask": mask, "bg": grass}, None)       # the grass mask is cached: no image needed
        self.assertTrue(inner[10, 8])
        self.assertFalse(inner[10, 5])      # edge of the person (eroded)
        self.assertFalse(inner[10, 11])     # next to the grass (grass mask widened)


class ArmBandTest(unittest.TestCase):
    def points(self, elbow_conf):
        kp, conf = np.zeros((17, 2)), np.ones(17)
        kp[5], kp[7], kp[9] = (100, 100), (100, 300), (100, 500)
        conf[7] = elbow_conf
        return kp, conf

    def test_hanging_arm_is_a_band_along_the_bones(self):
        band = pm.arm_band(*self.points(0.9), 100.0, (600, 300))
        self.assertTrue(band[200, 100] and band[400, 100])
        self.assertFalse(band[200, 200])

    def test_uncertain_elbow_drops_both_bones_but_the_shoulder_joint_stays(self):
        band = pm.arm_band(*self.points(0.1), 100.0, (600, 300))
        self.assertFalse(band[400, 100])
        self.assertTrue(band[100, 100])

    def test_uncertain_shoulder_has_no_sleeve_joint(self):
        kp, conf = self.points(0.9)
        conf[5] = 0.1
        self.assertFalse(pm.arm_band(kp, conf, 100.0, (600, 300))[100, 100])


class SkinReferenceTest(unittest.TestCase):
    def fits(self, conf):
        kp = np.zeros((17, 2))
        kp[0], kp[1], kp[2] = (30, 30), (24, 24), (36, 24)
        return {"front": {"kp": kp, "conf": np.full(17, conf)}}

    def test_skin_colour_is_the_median_around_the_nose(self):
        image = np.zeros((60, 60, 3), np.float32)
        image[24:37, 24:37] = (90, 140, 200)      # skin around the nose (r = half the eye distance = 6 pixels), black elsewhere
        ref = pm.skin_reference(self.fits(0.9), {"front": image})
        want = cv2.cvtColor(np.uint8([[[90, 140, 200]]]), cv2.COLOR_BGR2LAB)[0, 0]
        self.assertTrue((np.abs(ref - want) <= 1).all())

    def test_uncertain_face_points_give_none(self):
        self.assertIsNone(pm.skin_reference(self.fits(0.2), {"front": np.zeros((60, 60, 3), np.float32)}))


class FakeMesh:
    """Rest-pose mesh with two head points and the joints that `fit` reads."""
    look = np.array([[0, 0, 0, 1], [0, 0, 0, 1]], float)
    rest = np.array([[0.0, 1.8, 0.0], [0.0, 1.6, 0.0]])
    bind = np.eye(4)

    def joints(self):
        return {"foot_l": np.array([0.1, 0.05, 0.0]), "calf_l": np.array([0.1, 0.5, 0.0]), "thigh_l": np.array([0.1, 0.9, 0.0]),
                "upperarm_l": np.array([0.2, 1.4, 0.0]), "Head": np.array([0.0, 1.6, 0.0])}


class FitTest(unittest.TestCase):
    def pose(self, conf):
        kp, confs = np.zeros((17, 2)), np.full(17, conf)
        for (l, r), v, half in (((5, 6), 300, 80), ((11, 12), 500, 40), ((13, 14), 700, 40), ((15, 16), 900, 40)):
            kp[l], kp[r] = (400 - half, v), (400 + half, v)
        confs[1:5] = 0.0        # no eyes, no ears
        return kp, confs

    def fit(self, conf=0.9):
        mask = np.zeros((1000, 800), bool)
        mask[100:950, 340:460] = True
        with mock.patch.object(pm, "keypoints", return_value=self.pose(conf)), mock.patch.object(pm, "person_mask", return_value=mask):
            return pm.fit(FakeMesh(), "front.png", "front")

    def test_front_photo_gives_one_level_per_joint_pair_and_the_crown(self):
        fm = self.fit()
        self.assertEqual(list(fm["y"]), [0.05, 0.5, 0.9, 1.4, 1.8])      # ankle, knee, hip, shoulder, top of the head
        self.assertEqual(list(fm["v"]), [900.0, 700.0, 500.0, 300.0, 100.0])
        self.assertAlmostEqual(float(fm["sx"][-1]), 400.0)      # pixels per metre vertically, from shoulder to hip
        self.assertEqual(fm["view"], "front")

    def test_a_joint_found_only_uncertainly_makes_the_photo_unusable(self):
        with self.assertRaises(pm.UnusablePhoto):
            self.fit(conf=0.4)


if __name__ == "__main__":
    unittest.main()
