"""Does a hit look like a ball? The match ball is white (with a pattern), the most common false hits are not: orange
markers, hands, boots, line pieces. What is measured is the share of bright, low-colour pixels around the hit."""
import cv2
import numpy as np

RADIUS = 6          # pixels: half the edge length of the checked crop
BRIGHT, GREY = 110, 80   # brightness at least, colour saturation at most
MIN_WHITE = 0.06    # below this it is not a ball (measured on balls from around 0.16 up, on false hits up to 0.03)


def white_share(image: np.ndarray, u: float, v: float, r: int = RADIUS) -> float:
    """Share of bright, low-colour pixels in the square around (u, v); image: BGR lens image or crop."""
    h, w = image.shape[:2]
    x0, x1, y0, y1 = max(0, int(u) - r), min(w, int(u) + r), max(0, int(v) - r), min(h, int(v) + r)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    hsv = cv2.cvtColor(np.ascontiguousarray(image[y0:y1, x0:x1]), cv2.COLOR_BGR2HSV)
    return float(((hsv[..., 2] > BRIGHT) & (hsv[..., 1] < GREY)).mean())
