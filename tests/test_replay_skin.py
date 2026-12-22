import unittest

import numpy as np

from tests import helpers  # noqa: F401
from avatar_mesh import skin_surface


class SurfaceTest(unittest.TestCase):
    def test_blended_vertex_and_direction_with_translated_bind(self):
        identity = np.eye(4)
        bind = identity.copy()
        bind[0, 3] = 2
        world = identity.copy()
        world[1, 3] = 3
        rotate = identity.copy()
        rotate[:2, :2] = [[0, -1], [1, 0]]
        frame = dict(mw=world.T, bind=bind.T, bindInv=np.linalg.inv(bind).T,
                     bones=np.concatenate([identity.T.ravel(), rotate.T.ravel()]))
        points, normals = skin_surface(np.array([[0, 0, 0]]), np.array([[1., 0, 0]]),
                                       np.array([[0, 1, 0, 0]]), np.array([[.5, .5, 0, 0]]),
                                       frame, np.eye(3))
        np.testing.assert_allclose(points, [[-1, 4, 0]])
        np.testing.assert_allclose(normals, [[2**-.5, 2**-.5, 0]])

    def test_existing_avatar_ignores_padding_after_last_bone(self):
        from avatar_mesh import AvatarMesh
        avatar = object.__new__(AvatarMesh)
        avatar.nbones = 1
        avatar.rest = np.array([[.5, 0., 0.]])
        avatar.rest_n = np.array([[1., 0., 0.]])
        avatar.to_world = np.eye(3)
        avatar.skin_i = np.zeros((1, 4), dtype=int)
        avatar.skin_w = np.array([[1., 0., 0., 0.]])
        avatar.frames = {3: {"a": dict(mw=np.eye(4), bind=np.eye(4), bindInv=np.eye(4),
                                        bones=np.append(np.eye(4).ravel(), 0.))}}
        self.assertIsNone(avatar.posed(4, "a"))
        points, normals = avatar.posed(3, "a")
        np.testing.assert_array_equal(points, avatar.rest)
        np.testing.assert_array_equal(normals, avatar.rest_n)
