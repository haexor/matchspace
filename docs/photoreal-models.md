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
| [rembg](https://github.com/danielgatis/rembg) with [U-2-Net](https://github.com/xuebinqin/U-2-Net) | the player cut out of their pictures | rembg 2.0.63, weights `u2net_human_seg` | MIT and Apache 2.0 | allowed |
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

**LHM++** makes the figure from two pictures. rembg runs in the same environment. The code goes into `models/lhmpp/src/`, the environment into `models/lhmpp/venv/`:

```text
git clone https://github.com/aigc3d/LHM-plusplus models/lhmpp/src && git -C models/lhmpp/src checkout 906b5d9fb967ab42efb92f6fa55bf22cac86b653
cd models/lhmpp && uv venv --python 3.10 venv
P="uv pip install --python venv/bin/python"
$P torch==2.3.0 torchvision==0.18.0 xformers==0.0.26.post1 --index-url https://download.pytorch.org/whl/cu121 \
   --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match
$P setuptools==74.0.0 wheel numpy==1.23.0 einops roma accelerate smplx decord==0.6.0 diffusers==0.32.0 huggingface_hub==0.25.2 imageio==2.34.1 imageio-ffmpeg \
   jaxtyping==0.2.38 kiui==0.2.14 kornia==0.7.2 loguru==0.7.3 lpips==0.1.4 matplotlib==3.5.3 megfile==4.1.0.post2 omegaconf==2.3.0 \
   opencv-python-headless==4.9.0.80 Pillow==10.4.0 plyfile pygltflib==1.16.2 PyYAML==6.0.1 Requests==2.32.3 "scipy<1.13" "scikit-image<0.23" timm==1.0.15 \
   tqdm transformers==4.41.2 trimesh==4.4.9 typeguard==2.13.3 rembg==2.0.63 onnxruntime ninja
$P --find-links https://docs.gsplat.studio/whl/gsplat/ "gsplat==1.4.0+pt23cu121"
$P --find-links https://dl.fbaipublicfiles.com/pytorch3d/packaging/wheels/py310_cu121_pyt230/download.html --only-binary pytorch3d pytorch3d
$P --find-links https://data.pyg.org/whl/torch-2.3.0+cu121.html --no-build torch_scatter spconv-cu121
$P --no-build-isolation chumpy
```

Below `models/lhmpp/src/pretrained_models/` belong the weights `Damo_XR_Lab/LHMPP-700M-PixelShuffle` (ModelScope) and the files of `3DAIGC/LHMPP-Prior` (Hugging Face)
without `gagatracker`, `FLAME_texture` and `BiRefNet`. rembg fetches its weights itself when it runs for the first time.

On a card with 8 GB the attention of the point encoder needs too much memory. In `core/models/encoders/sonata/model.py`, class `SerializedAttention`, the branch without
flash attention has to compute `feat` with `torch.nn.functional.scaled_dot_product_attention(q, k, v, scale=self.scale)` instead of building the whole attention matrix.

`FIGURES_LHM_HOME` names another folder than `models/lhmpp`.
