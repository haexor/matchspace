# Contract: Cache of the Readings `{det}.numbers.npz`

Lies next to the detections under `data/work/` (not checked in). Contains no image data.

| Key | Shape | Meaning |
|-----------|------|-----------|
| `frame` | int32[R] | frame of the scene |
| `lens` | int8[R] | lens (0 left, 1 right) |
| `box` | int32[R] | number of the box in the lens (as in the detections) |
| `height` | float32[R] | shoulder to hip in pixels |
| `probs` | float16[R, 100] | index 0 = no number, n = number n |
| `stamp` | float64[4] | mtime of video, detections, model; format version |

If `stamp` is outdated, it is read again. Storage is per detection, not per track: The readings are assigned to
the tracks only when voting, via frame, lens and box; the weight follows from `height`.
