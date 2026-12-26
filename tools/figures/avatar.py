"""LHM++ as the figure pipeline uses it: the figure the network makes of two pictures, how it moves with SMPL-X, and how it is drawn. Used by fit_figure.py, in the
environment of LHM++ (docs/photoreal-models.md) and on a GPU.

A figure is a cloud of splats, small coloured ellipsoids. Its splats are a dict of tensors: offset (n, 3) from `query`, opacity (n, 1), rotation (n, 4) quaternion,
scale (n, 3) m, colour (n, 3) 0 to 1.
"""
import importlib.util
import os
import sys
import types
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")                                 # compiling takes minutes and brings nothing for a few players
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")      # the network just fits into 8 GB
import numpy as np  # noqa: E402
import torch  # noqa: E402

NAME = "LHMPP-700M-PixelShuffle"
WEIGHTS = Path("pretrained_models")
NEEDLESS = ("lib.pointops.functions", "diff_gaussian_rasterization", "simple_knn")      # compiled extensions that are imported but not used here
FIELDS = {"offset": "offset_xyz", "opacity": "opacity", "rotation": "rotation", "scale": "scaling", "colour": "shs"}
JOINTS = 55
DEVICE = "cuda"


@dataclass
class Network:
    """What the network makes of the two pictures."""

    splats: dict[str, torch.Tensor]
    query: torch.Tensor            # (n, 3) places on the body in its neutral pose
    regions: dict                  # of the points, for the skinning
    to_rest: torch.Tensor          # (1, 55, 4, 4) neutral pose -> pose with straight arms and legs
    betas: torch.Tensor            # (1, 10) body shape


def _code() -> types.ModuleType:
    """The module of LHM++ that builds the model. The working directory must be its src/."""
    sys.path.insert(0, ".")
    for name in NEEDLESS:
        module = types.ModuleType(name)
        module.pointops = module.GaussianRasterizationSettings = module.GaussianRasterizer = None
        sys.modules[name] = module
    os.environ.update(APP_ENABLED="1", APP_MODEL_NAME=NAME, APP_TYPE="infer.human_lrm_a4o")
    spec = importlib.util.spec_from_file_location("lhm_app", "scripts/inference/app_inference.py")
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    return app


class Lhm:
    def __init__(self) -> None:
        app = _code()
        import core.models.encoders.dinov2.hub.backbones as backbones
        from accelerate import Accelerator
        from core.utils.model_card import MODEL_CONFIG
        Accelerator()                  # the code logs through it
        config, _ = app.parse_app_configs({NAME: {"model_path": f"./{WEIGHTS}/Damo_XR_Lab/{NAME}", "model_config": MODEL_CONFIG[NAME]}})
        make = backbones._make_dinov2_model
        backbones._make_dinov2_model = lambda *args, **options: make(*args, **{**options, "pretrained": False})      # its weights are part of the checkpoint
        self.model = app.build_app_model(config)
        self.model.eval()              # returns nothing here
        self.renderer = self.model.renderer
        with np.load(WEIGHTS / "human_model_files/smplx/SMPLX_NEUTRAL.npz", allow_pickle=True) as body:
            self.hands = torch.tensor(np.stack([body["hands_meanl"], body["hands_meanr"]])).float().reshape(2, 15, 3).to(DEVICE)

    @property
    def skin(self):
        return self.renderer.smplx_model

    def network(self, front: np.ndarray, back: np.ndarray) -> Network:
        """The figure from the two pictures (840, 504, 3) 0 to 1 on white."""
        self.model.to(DEVICE)
        pictures = torch.from_numpy(np.stack([front, back])).permute(0, 3, 1, 2).float()[None].to(DEVICE)
        eye = torch.eye(4, device=DEVICE)[None, None]

        def zeros(*shape: int) -> torch.Tensor:
            return torch.zeros(1, 1, *shape, device=DEVICE)
        pose = {**{name: zeros(3) for name in ("root_pose", "jaw_pose", "leye_pose", "reye_pose", "trans")}, "body_pose": zeros(21, 3), "lhand_pose": zeros(15, 3),
                "rhand_pose": zeros(15, 3), "expr": zeros(100), "betas": torch.zeros(1, 10, device=DEVICE), "focal": zeros(2) + 1000, "princpt": zeros(2) + 256,
                "img_size_wh": zeros(2) + 512}
        with torch.no_grad():
            out = self.model.infer_single_view(pictures, None, None, render_c2ws=eye, render_intrs=eye, render_bg_colors=zeros(3), smplx_params=pose,
                                               ref_imgs_bool=torch.ones(1, 2, dtype=torch.bool, device=DEVICE), return_pred_shape=True)
        splats = {name: getattr(out[0][0], field).float() for name, field in FIELDS.items()}
        splats["colour"] = splats["colour"].reshape(len(splats["offset"]), -1)[:, :3]
        return Network(splats, out[1]["neutral_coords"][0].float(), out[1]["mesh_meta"], out[2].float(), out[-1].float()[:, :10])

    @contextmanager
    def split(self, parents: torch.Tensor, count: int) -> Iterator[None]:
        """While it lasts the skinning model holds one row per splat of `parents`, the splats (of `count`) they were split from."""
        kept = [(store, name, value) for store in (self.skin.__dict__, self.skin._buffers) for name, value in store.items()
                if torch.is_tensor(value) and count in value.shape]
        for store, name, value in kept:
            store[name] = value.index_select(list(value.shape).index(count), parents.to(value.device))
        try:
            yield
        finally:
            for store, name, value in kept:
                store[name] = value

    def pose(self, network: Network, root: torch.Tensor, body: torch.Tensor, place: torch.Tensor, hands: torch.Tensor) -> dict[str, torch.Tensor]:
        """Input of the skinning for one pose. root (3,), body (21, 3) rotation vectors, place (3,), hands (2, 15, 3)."""
        still = torch.zeros(1, 3, device=DEVICE)
        return {"root_pose": root[None], "body_pose": body[None], "jaw_pose": still, "leye_pose": still, "reye_pose": still, "lhand_pose": hands[:1], "rhand_pose": hands[1:],
                "expr": torch.zeros(1, 100, device=DEVICE), "trans": place[None], "betas": network.betas, "transform_mat_neutral_pose": network.to_rest[0]}

    def posed(self, splats: dict[str, torch.Tensor], query: torch.Tensor, regions: dict, pose: dict[str, torch.Tensor]) -> tuple[torch.Tensor, torch.Tensor]:
        """Places (n, 3) of the splats in this pose, and per splat the map (n, 3, 3) that moved it."""
        out = self.renderer._transform_points(self.renderer._prepare_smplx_data(pose), query, splats["offset"], torch.device(DEVICE), regions)
        return out["posed_coords"][0], out["transform_mat_posed"][0, :, :3, :3]

    def at_rest(self, splats: dict[str, torch.Tensor], query: torch.Tensor, network: Network) -> dict[str, torch.Tensor]:
        """What it takes to move the figure without this model: `points` (n, 3) and `covariance` (n, 3, 3) with straight arms and legs, `weights` (n, 55) of the bones,
        and `joints` (55, 3), `parents` (55,), `hands` (30, 3) of the skeleton."""
        from pytorch3d.transforms import quaternion_to_matrix
        from smplx.lbs import blend_shapes
        skin, standing = self.skin, query + splats["offset"]
        fixed = (skin.is_rhand + skin.is_lhand + skin.is_face) > 0
        weights = skin.query_voxel_skinning_weights(standing[None]).view(-1, JOINTS).clone()
        weights[fixed] = skin.skinning_weight[fixed]
        turn = torch.einsum("nj,jab->nab", weights, network.to_rest[0])
        points = torch.einsum("nab,nb->na", turn[:, :3, :3], standing) + turn[:, :3, 3] + blend_shapes(network.betas, skin.shape_dirs)[0]
        u, _, v = torch.linalg.svd(turn[:, :3, :3])
        axes = u @ v @ quaternion_to_matrix(splats["rotation"])
        joints = skin.get_zero_pose_human(shape_param=network.betas, device=DEVICE, face_offset=None, joint_offset=None)[0]
        return {"standing": standing, "points": points, "covariance": axes @ torch.diag_embed(splats["scale"] ** 2) @ axes.transpose(1, 2), "weights": weights,
                "joints": joints, "parents": skin.smplx_layer.parents, "hands": self.hands.reshape(30, 3)}


def draw(places: torch.Tensor, rotation: torch.Tensor, splats: dict[str, torch.Tensor], focal: float, size: tuple[int, int],
         ground: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Picture (h, w, 3) and coverage (h, w) from a camera in the origin that looks along +z, y down. size: (h, w), ground: colour behind the figure."""
    from gsplat.rendering import rasterization
    height, width = size
    lens = torch.tensor([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1]], device=DEVICE).float()
    picture, coverage, _ = rasterization(places, rotation, splats["scale"], splats["opacity"].squeeze(-1), splats["colour"], torch.eye(4, device=DEVICE)[None], lens[None],
                                         width, height, near_plane=0.1, far_plane=200, eps2d=0.3, backgrounds=ground[None])
    return picture[0], coverage[0, ..., 0]
