"""A few points of the body model SMPL-X for many poses of one person, without computing the whole surface.

The full model moves 10475 points of the skin for every pose. The movement (solve_motion.py) needs the 22 joints of the body and a dozen points of the skin, for one body
shape, hands and face at rest. For these Body gives the same places as the full model. Tests: tests/test_figures_body_points.py.
"""
from collections.abc import Sequence

import torch

JOINTS = 22                     # root and body, without jaw, eyes and fingers


def body_parents(parents: Sequence[int]) -> list[int]:
    """Per joint of the full model the joint of the body it is fixed to while hands and face rest. A joint of the body is fixed to itself."""
    out = list(range(JOINTS))
    for joint in range(JOINTS, len(parents)):
        out.append(out[parents[joint]])
    return out


def matrices(vectors: torch.Tensor) -> torch.Tensor:
    """Rotation vectors (n, 3) -> matrices (n, 3, 3), as the full model turns them: with a gradient also where nothing is turned."""
    angle = (vectors + 1e-8).norm(dim=1, keepdim=True)
    x, y, z = (vectors / angle).unbind(1)
    zero = torch.zeros_like(x)
    cross = torch.stack([zero, -z, y, z, zero, -x, -y, x, zero], 1).view(-1, 3, 3)
    angle = angle[..., None]
    return torch.eye(3, device=vectors.device) + torch.sin(angle) * cross + (1 - torch.cos(angle)) * (cross @ cross)


class Body:
    """One person. `model` is the smplx model, `betas` (1, 10) the shape, `skin` the numbers of the wanted points of the skin."""

    def __init__(self, model, betas: torch.Tensor, skin: Sequence[int]) -> None:
        skin = list(skin)
        with torch.no_grad():
            shaped = model.v_template + torch.einsum("k,vck->vc", betas[0], model.shapedirs)
            self.joints, self.skin = (model.J_regressor @ shaped)[:JOINTS], shaped[skin]
            columns = torch.tensor([3 * point + axis for point in skin for axis in range(3)], device=shaped.device)
            self.bulge = model.posedirs[:9 * (JOINTS - 1)][:, columns]        # how bent joints shape the skin around them
            full = model.lbs_weights[skin]
            fixed_to = torch.tensor(body_parents(model.parents.tolist()), device=shaped.device)
            self.weights = torch.zeros(len(skin), JOINTS, device=shaped.device).index_add_(1, fixed_to, full)
        self.parents = model.parents.tolist()[:JOINTS]
        self.still = torch.eye(3, device=shaped.device)

    def __call__(self, root: torch.Tensor, body: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """Joints (n, 22, 3) and points of the skin (n, points, 3). root: matrices (n, 3, 3), body: rotation vectors (n, 21, 3)."""
        count = len(root)
        turns = matrices(body.reshape(-1, 3)).view(count, JOINTS - 1, 3, 3)
        turned, places = [root], [self.joints[0].expand(count, 3)]
        for joint in range(1, JOINTS):
            parent = self.parents[joint]
            turned.append(turned[parent] @ turns[:, joint - 1])
            places.append(places[parent] + turned[parent] @ (self.joints[joint] - self.joints[parent]))
        turned, places = torch.stack(turned, 1), torch.stack(places, 1)
        skin = self.skin + ((turns - self.still).view(count, -1) @ self.bulge).view(count, -1, 3)
        shift = places - (turned @ self.joints[..., None])[..., 0]
        turn = torch.einsum("pj,njab->npab", self.weights, turned)
        return places, (turn @ skin[..., None])[..., 0] + torch.einsum("pj,nja->npa", self.weights, shift)
