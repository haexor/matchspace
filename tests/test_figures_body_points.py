import unittest
from types import SimpleNamespace

import torch

from tools.figures import body_points
from tools.figures.body_points import JOINTS, Body, matrices

PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19, 15, 15, 20, 24]      # the body, two joints in the face, two fingers


def made_up_model(points=40):
    """A body model with the parts of smplx that Body reads, filled with random numbers."""
    torch.manual_seed(3)
    return SimpleNamespace(
        parents=torch.tensor(PARENTS), v_template=torch.randn(points, 3), shapedirs=torch.randn(points, 3, 10) * 0.1, posedirs=torch.randn(9 * (len(PARENTS) - 1), 3 * points) * 0.01,
        J_regressor=torch.rand(len(PARENTS), points).softmax(1), lbs_weights=torch.randn(points, len(PARENTS)).mul(3).softmax(1))


def whole_surface(model, betas, root, body):
    """All joints and points of one pose, computed the plain way with every joint of the model."""
    shaped = model.v_template + model.shapedirs @ betas[0]
    rest = model.J_regressor @ shaped
    turns = torch.cat([root[None], matrices(body), torch.eye(3).expand(len(PARENTS) - JOINTS, 3, 3)])
    bent = shaped + ((turns[1:] - torch.eye(3)).reshape(-1) @ model.posedirs).view(-1, 3)
    turned, places = [root], [rest[0]]
    for joint, parent in list(enumerate(PARENTS))[1:]:
        turned.append(turned[parent] @ turns[joint])
        places.append(places[parent] + turned[parent] @ (rest[joint] - rest[parent]))
    skin = sum(model.lbs_weights[:, j, None] * ((bent - rest[j]) @ turned[j].T + places[j]) for j in range(len(PARENTS)))
    return torch.stack(places), skin


class BodyTest(unittest.TestCase):
    def test_the_points_lie_where_the_whole_model_has_them(self):
        model, betas, wanted = made_up_model(), torch.randn(1, 10), [31, 4, 17]
        root, body = matrices(torch.randn(5, 3)), torch.randn(5, JOINTS - 1, 3)
        joints, skin = Body(model, betas, wanted)(root, body)
        for n in range(5):
            all_joints, surface = whole_surface(model, betas, root[n], body[n])
            torch.testing.assert_close(joints[n], all_joints[:JOINTS], atol=1e-4, rtol=0)
            torch.testing.assert_close(skin[n], surface[wanted], atol=1e-4, rtol=0)

    def test_fingers_and_face_follow_the_joint_of_the_body_they_hang_on(self):
        self.assertEqual(body_points.body_parents(PARENTS), [*range(JOINTS), 15, 15, 20, 20])


class MatricesTest(unittest.TestCase):
    def test_quarter_turn_about_z(self):
        turn = matrices(torch.tensor([[0, 0, torch.pi / 2]]))[0]
        torch.testing.assert_close(turn, torch.tensor([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]]), atol=1e-6, rtol=0)

    def test_no_turn_still_has_a_gradient(self):
        vector = torch.zeros(1, 3, requires_grad=True)
        matrices(vector)[0, 1, 0].backward()
        self.assertTrue(torch.isfinite(vector.grad).all())
        self.assertGreater(vector.grad[0, 2], 0.5)


if __name__ == "__main__":
    unittest.main()
