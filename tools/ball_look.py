"""Does a hit look like a ball? The match ball is white (with a pattern), the most common false hits are not: orange
markers, hands, boots, line pieces. What is measured is the share of bright, low-colour pixels around the hit.
Some broadcast matches use a yellow ball (032): there the clip itself tells which colour its ball has (ball_colour)."""
import cv2
import numpy as np

RADIUS = 6          # pixels: half the edge length of the checked crop
BRIGHT, GREY = 110, 80   # brightness at least, colour saturation at most
MIN_WHITE = 0.06    # below this it is not a ball (measured on balls from around 0.16 up, on false hits up to 0.03)

YELLOW_HUE = (27, 42)   # OpenCV hue of a yellow-green ball (measured 34-37)
YELLOW_SAT, YELLOW_BRIGHT = 90, 200   # the ball is far brighter than the grass, whose hue is close
SURE = 0.3              # detector confidence from which a hit has a say in the ball colour


def _crop_hsv(image, u, v, r):
    """HSV pixels of the square around (u, v), None outside the image."""
    h, w = image.shape[:2]
    x0, x1, y0, y1 = max(0, int(u) - r), min(w, int(u) + r), max(0, int(v) - r), min(h, int(v) + r)
    if x1 <= x0 or y1 <= y0:
        return None
    return cv2.cvtColor(np.ascontiguousarray(image[y0:y1, x0:x1]), cv2.COLOR_BGR2HSV)


def white_share(image: np.ndarray, u: float, v: float, r: int = RADIUS) -> float:
    """Share of bright, low-colour pixels in the square around (u, v); image: BGR lens image or crop."""
    hsv = _crop_hsv(image, u, v, r)
    return 0.0 if hsv is None else float(((hsv[..., 2] > BRIGHT) & (hsv[..., 1] < GREY)).mean())


def yellow_share(image: np.ndarray, u: float, v: float, r: int = RADIUS) -> float:
    """Share of bright yellow-green pixels in the square around (u, v); image: BGR lens image or crop."""
    hsv = _crop_hsv(image, u, v, r)
    if hsv is None:
        return 0.0
    hue = (hsv[..., 0] >= YELLOW_HUE[0]) & (hsv[..., 0] <= YELLOW_HUE[1])
    return float((hue & (hsv[..., 1] >= YELLOW_SAT) & (hsv[..., 2] > YELLOW_BRIGHT)).mean())


SHARES = {"white": white_share, "yellow": yellow_share}


def ball_colour(cands) -> str:
    """Colour of the match ball of a clip, from candidates [lens, u, v, confidence, white share, yellow share]:
    the colour for which the sure hits collect more confidence. Without sure hits: white."""
    sure = [c for cs in cands for c in cs if c[3] >= SURE]
    white, yellow = (sum(c[3] for c in sure if c[i] >= MIN_WHITE) for i in (4, 5))
    return "yellow" if yellow > white else "white"
