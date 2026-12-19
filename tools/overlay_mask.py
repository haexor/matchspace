"""Graphics on a broadcast picture (score bug, broadcaster logo): pixels that keep their colour while the camera moves and that are not
pitch grass (feature 032). The mask is used to leave these pixels out of the pitch lines and the detections.
"""
import cv2
import numpy as np

import pitch_lines

STILL = 6.0           # grey levels: a pixel whose standard deviation over the shot stays below this does not move with the picture
GROW = 4              # pixels added around every graphics region


def overlay_mask(frames):
    """Graphics mask (bool, height × width) from frames sampled over one shot (BGR images of equal size; at least 5)."""
    if len(frames) < 5:
        raise ValueError("at least 5 frames are needed to tell graphics from the moving picture")
    grey = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames])
    still = grey.std(axis=0) < STILL
    grass_share = np.mean([pitch_lines.grass(f) for f in frames], axis=0)
    mask = still & (grass_share < 0.5)
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.dilate(mask, np.ones((2 * GROW + 1, 2 * GROW + 1), np.uint8)).astype(bool)
