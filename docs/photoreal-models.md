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

The setup of GVHMR and LHM++ follows with the steps that use them.
