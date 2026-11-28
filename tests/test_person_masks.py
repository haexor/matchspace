import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import person_masks as pm


class Wrap:
    """Stand-in for a torch tensor: .cpu().numpy(), len()."""
    def __init__(self, array):
        self.array = array

    def __len__(self):
        return len(self.array)

    def cpu(self):
        return self

    def numpy(self):
        return self.array


class FakeModel:
    """Segmentation model that returns the same masks (M, h, w, scaled to the input) for every input; `None` = no person found."""
    def __init__(self, masks):
        self.masks, self.seen = masks, []

    def predict(self, images, **kwargs):
        self.seen.append((len(images), kwargs))
        out = []
        for image in images:
            h, w = image.shape[:2]
            masks = None if self.masks is None else np.stack([np.kron(m, np.ones((h // len(m), w // len(m[0])))) for m in self.masks])
            out.append(type("Result", (), {"masks": None if masks is None else type("Masks", (), {"data": Wrap(masks)})()})())
        return out


class InMaskTest(unittest.TestCase):
    def test_without_an_entry_every_pixel_counts(self):
        self.assertEqual(pm.in_mask(None, np.zeros((3, 2))).tolist(), [True, True, True])

    def test_pixel_centres_look_up_the_mask_with_the_crop_offset(self):
        mask = np.zeros((4, 6), bool)
        mask[1, 2] = True
        uv = np.array([[10 + 2.5, 20 + 1.5], [10 + 3.5, 20 + 1.5], [10 + 2.5, 20 + 2.5]])
        self.assertEqual(pm.in_mask((10, 20, mask), uv).tolist(), [True, False, False])

    def test_outside_the_crop_takes_the_nearest_edge_pixel(self):
        mask = np.zeros((4, 6), bool)
        mask[0, 0] = mask[3, 5] = True
        self.assertEqual(pm.in_mask((0, 0, mask), np.array([[-50.0, -50.0], [99.0, 99.0], [99.0, -50.0]])).tolist(), [True, True, False])


class PersonMasksTest(unittest.TestCase):
    CROP = np.zeros((20, 30, 3), np.uint8)
    LEFT = np.array([[1, 1, 0, 0, 0, 0]], float)      # one row of six blocks (each 15 pixels wide at scale 3): left half
    RIGHT = np.array([[0, 0, 0, 1, 1, 1]], float)

    def test_picks_the_person_that_contains_the_spots(self):
        model = FakeModel([self.LEFT, self.RIGHT])
        spots = np.array([[3.0, 5.0], [6.0, 8.0], [9.0, 12.0]])
        out = pm.person_masks(model, [self.CROP], [spots])[0]
        self.assertEqual(out.shape, (20, 30))
        self.assertTrue(out[:, :9].all())
        self.assertFalse(out[:, 12:].any())
        self.assertEqual(model.seen[0][0], 1)
        self.assertEqual(model.seen[0][1]["classes"], [0])

    def test_none_if_fewer_than_thirty_percent_of_the_spots_hit_a_person(self):
        spots = np.array([[3.0, 5.0], [25.0, 5.0], [26.0, 5.0], [27.0, 5.0]])    # only 1 of 4 lies on the left person
        self.assertIsNone(pm.person_masks(FakeModel([self.LEFT]), [self.CROP], [spots])[0])

    def test_none_if_the_model_finds_nobody(self):
        self.assertEqual(pm.person_masks(FakeModel(None), [self.CROP], [np.array([[3.0, 5.0]])]), [None])

    def test_no_crops_no_model_call(self):
        model = FakeModel([self.LEFT])
        self.assertEqual(pm.person_masks(model, [], []), [])
        self.assertEqual(model.seen, [])


class FrameMasksTest(unittest.TestCase):
    def test_returns_the_crop_origin_with_the_mask(self):
        image = np.zeros((200, 300, 3), np.uint8)
        uv = np.array([[50.0, 60.0], [70.0, 100.0]])
        model = FakeModel([np.ones((1, 1))])
        (x0, y0, mask), = pm.frame_masks(model, [{"uv": uv, "image": image}])
        self.assertEqual((x0, y0), (50 - pm.MASK_PAD, 60 - pm.MASK_PAD))
        self.assertEqual(mask.shape, (100 + pm.MASK_PAD + 1 - y0, 70 + pm.MASK_PAD + 1 - x0))
        self.assertTrue(mask.all())

    def test_player_without_a_mask_gives_none(self):
        image = np.zeros((200, 300, 3), np.uint8)
        self.assertEqual(pm.frame_masks(FakeModel(None), [{"uv": np.array([[50.0, 60.0]]), "image": image}]), [None])


if __name__ == "__main__":
    unittest.main()
