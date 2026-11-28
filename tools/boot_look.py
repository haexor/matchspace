"""Clean foot tiles: boot colour from the video, without grass and sock (helper module for tools/jersey_decal.py).

The boot is only a few pixels in size in the video. The foot tile of a video texture (tools/veo_looks.py) is therefore a mosaic of boot, sock and
grass, and the boot blurs into the ground. Here the boot's colour is determined (the most frequent colour among all texels that are neither grass nor
sock colour) and the tile is repainted in that colour; light and dark (light, lacing, seam) are kept from the video, smoothed.
If no boot can be made out (too few texels), the tile stays as it is.
"""
import cv2
import numpy as np

GRASS_HUE = (30, 95)        # OpenCV hue 0..180
GRASS_SAT = 45              # saturation 0..255 from which green counts as grass
SOCK_DIST = 45.0            # distance to the sock colour (BGR) below which a texel is sock
MIN_BOOT = 24               # a 16 × 16 tile needs at least this many boot texels
SHADE = (0.6, 1.35)         # limits of the light/dark that is taken over (factor on the boot colour)


def boot_colour(tile, sock):
    """Boot colour (BGR) and number of boot texels in a foot tile (h, w, 3); sock: colour of the sock (BGR). (None, 0) if none can be made out."""
    px = tile.reshape(-1, 3).astype(np.float32)
    hsv = cv2.cvtColor(tile.astype(np.uint8), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    grass = (hsv[:, 0] >= GRASS_HUE[0]) & (hsv[:, 0] <= GRASS_HUE[1]) & (hsv[:, 1] >= GRASS_SAT)
    is_sock = np.linalg.norm(px - np.asarray(sock, np.float32), axis=1) < SOCK_DIST
    rest = px[~grass & ~is_sock]
    if len(rest) < MIN_BOOT:
        return None, int(len(rest))
    k = 2 if len(rest) >= 2 * MIN_BOOT else 1
    _, labels, centres = cv2.kmeans(rest, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.5), 3, cv2.KMEANS_PP_CENTERS)
    main = int(np.bincount(labels.ravel(), minlength=k).argmax())
    return centres[main], int(len(rest))


def shared_colour(tile_l, tile_r, sock):
    """Shared boot colour of both feet (both boots of a player are the same, and one is often easier to see in the video): the more distinct colour, i.e. the
    one with the larger colour distance between the channels; with equal distance the one with more boot texels. None if no boot can be made out on either foot."""
    (cl, nl), (cr, nr) = boot_colour(tile_l, sock), boot_colour(tile_r, sock)
    if cl is None or cr is None:
        return cl if cr is None else cr
    chroma = lambda c: float(c.max() - c.min())  # noqa: E731
    if abs(chroma(cl) - chroma(cr)) < 10:
        return cl if nl >= nr else cr
    return cl if chroma(cl) > chroma(cr) else cr


def clean_foot(tile, sock, colour=None):
    """Repainted foot tile (same shape) or the same tile if no boot could be made out. colour: boot colour (BGR); otherwise taken from the tile."""
    if colour is None:
        colour, _ = boot_colour(tile, sock)
    if colour is None:
        return tile
    lum = tile.astype(np.float32) @ np.array([0.114, 0.587, 0.299], np.float32)
    shade = cv2.GaussianBlur(lum, (0, 0), 1.0) / max(float(colour @ np.array([0.114, 0.587, 0.299], np.float32)), 1.0)
    shade = np.clip(shade, *SHADE)
    return np.clip(colour[None, None, :] * shade[..., None], 0, 255).astype(np.uint8)
