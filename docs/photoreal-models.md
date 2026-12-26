# Models of the photoreal figures

`tools/figures/` (feature 034) uses models of other projects. Their code and weights are not part of this repository. Each runs in an environment of its own, and the
steps exchange files, so one model can be replaced without touching the others.

> [!IMPORTANT]
> Two of the models, and the body model both need, allow only non-commercial use. Before MatchSpace is offered to paying clubs with photoreal figures, a licence has to be
> obtained for each of them or it has to be replaced.

| Model | Used for | Version | Licence | Commercial use |
|---|---|---|---|---|
| [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) | body readings in the players' views and in the pictures | weights `facebook/sam-3d-body-dinov3` | SAM License | allowed within the terms of the licence |
| [GVHMR](https://github.com/zju3dv/GVHMR) | learned human movement for what one camera cannot see | commit `ee960bb6e2ea2d381aa97f08e9b71ef320b624b1` | own licence, non-commercial | **needs a licence** |
| [LHM++](https://github.com/aigc3d/LHM-plusplus) | a figure from two pictures | commit `906b5d9fb967ab42efb92f6fa55bf22cac86b653` | code Apache 2.0, parts under the NVIDIA Source Code License for EG3D, weights CC BY-NC 4.0 | **needs a licence** |
| [SMPL-X](https://smpl-x.is.tue.mpg.de) | body model behind GVHMR and LHM++ | 1.1, neutral | own licence, non-commercial | **needs a licence** |

This table is a summary for planning and no legal advice. The licence texts of the projects apply.

## Setup

**SAM 3D Body** is already used by `tools/veo_body.py`. Install it as its own README says into `models/sam-3d-body/` and unlock the weights at Hugging Face. The pipeline looks for its Python at
`models/sam-3d-body/.venv-sam/bin/python`. `FIGURES_SAM_PYTHON` names another place.

**GVHMR** gives the learned movement. The movement solver runs in the same environment. Put the code into `models/gvhmr/src/` and the environment into `models/gvhmr/venv/`:

```text
git clone https://github.com/zju3dv/GVHMR models/gvhmr/src && git -C models/gvhmr/src checkout ee960bb6e2ea2d381aa97f08e9b71ef320b624b1
cd models/gvhmr && uv venv --python 3.10 venv
P="uv pip install --python venv/bin/python"
$P torch==2.3.0 torchvision==0.18.0 --index-url https://download.pytorch.org/whl/cu121
$P numpy==1.23.5 timm==0.9.12 lightning==2.3.0 hydra-core==1.3 hydra-zen hydra_colorlog rich einops opencv-python scikit-image termcolor \
   imageio==2.34.1 av==13.0.0 joblib trimesh smplx==0.1.28 scipy tqdm matplotlib ffmpeg-python tensorboardX wis3d==1.0.1 ultralytics==8.2.42 setuptools wheel
$P https://dl.fbaipublicfiles.com/pytorch3d/packaging/wheels/py310_cu121_pyt230/pytorch3d-0.7.6-cp310-cp310-linux_x86_64.whl
```

Then place these weights below `models/gvhmr/src/inputs/checkpoints/` as `docs/INSTALL.md` of GVHMR describes: `gvhmr/gvhmr_siga24_release.ckpt`,
`hmr2/epoch=10-step=25000.ckpt` and `body_models/smplx/SMPLX_NEUTRAL.npz` (after signing up at the SMPL-X site). The other weights named there are not used.
`FIGURES_GVHMR_HOME` names another folder than `models/gvhmr`.

The setup of LHM++ follows with the step that uses it.
