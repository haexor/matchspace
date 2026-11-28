# Contract: Cache `{det}.appearance.npz`

It lives next to the detections under `data/work/` (not checked in). It contains no images, only feature
vectors and heights per detection (see [../data-model.md](../data-model.md)). It is not carried over
into viewer data and not passed on. The vectors describe clothing and build at about 55 pixels and serve
only for linking within a scene.

If `stamp` is outdated (video, detections, model or format), it is recomputed.
