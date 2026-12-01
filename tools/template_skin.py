"""Normal and roughness maps of the template skin (019 T057, 017 T020; run inside Blender by tools/template_blender.py).

The MakeHuman skins come as diffuse textures only. The normal map is made from the diffuse itself: the high-pass of its lightness (the
painted wrinkles, pores and folds of the texture) plus a fine tiled pore pattern, each limited (tanh) so the edges of the UV islands do
not turn into ridges. The roughness map is SKIN_ROUGHNESS with smoother lips (found by their redness in the diffuse) and a little of the
pore pattern. Both are wired into the material so the glTF exporter writes normalTexture and metallicRoughnessTexture; the viewer reads
them (fabric.ts skinMaterial). Pure numpy (Blender ships no scipy); bpy only inside the functions that need it, so the maps can
be tested outside Blender: tests/test_template_skin.py.
"""
import numpy as np

NORMAL_SIZE = 2048
ROUGHNESS_SIZE = 1024
HIGH_PASS = 6            # px (at NORMAL_SIZE): radius of the box blur whose difference is the painted detail
DETAIL = 2.5             # height of the painted detail (per unit lightness difference)
PORES = 0.35             # height of the pore pattern
PORE_TILE = 256          # px: the pattern repeats at this size
STRENGTH = 2.0           # slope scale of the normal map
SKIN_ROUGHNESS = 0.58
LIP_ROUGHNESS = 0.42
LIP_REDNESS = 0.12       # (R − G) / (R + G + B) above which a texel is lip


def _box(a, r):
    """Box blur of a 2D array with radius r (edges clamped), three passes ≈ a Gaussian."""
    for _ in range(3):
        for axis in (0, 1):
            pad = np.pad(a, [(r + 1, r) if k == axis else (0, 0) for k in (0, 1)], mode="edge")
            c = np.cumsum(pad, axis=axis)
            a = (np.take(c, range(2 * r + 1, c.shape[axis]), axis=axis) - np.take(c, range(0, c.shape[axis] - 2 * r - 1), axis=axis)) / (2 * r + 1)
    return a


def pores(size, tile=PORE_TILE, seed=7):
    """Tiled pore pattern in [-1, 1]: small soft dimples (blurred noise, wrapped so the tile repeats without a seam)."""
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((tile, tile))
    n = np.real(np.fft.ifft2(np.fft.fft2(n) * np.exp(-((np.fft.fftfreq(tile)[:, None] ** 2 + np.fft.fftfreq(tile)[None, :] ** 2) * (tile / 2.0) ** 2))))
    n = n / (np.abs(n).max() + 1e-9)
    reps = -(-size // tile)
    return np.tile(n, (reps, reps))[:size, :size]


def normal_from_height(h, strength=STRENGTH):
    """Tangent-space normal map (RGB 0..1, OpenGL: +Y up, rows bottom to top as Blender stores them) of a height field."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) / 2.0
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) / 2.0
    n = np.stack([-dx * strength, -dy * strength, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def maps(diffuse_rgb):
    """(normal RGB, roughness) of a diffuse texture (H, W, 3 in 0..1, same orientation as the result)."""
    size = diffuse_rgb.shape[0]
    light = diffuse_rgb @ np.array([0.2126, 0.7152, 0.0722])
    detail = np.tanh((light - _box(light, HIGH_PASS)) * 8.0) / 8.0
    pattern = pores(size)
    height = DETAIL * detail + PORES * 0.05 * pattern
    s = diffuse_rgb.sum(axis=-1) + 1e-6
    lips = _box(((diffuse_rgb[..., 0] - diffuse_rgb[..., 1]) / s > LIP_REDNESS).astype(float), 2)
    rough = SKIN_ROUGHNESS + (LIP_ROUGHNESS - SKIN_ROUGHNESS) * lips + 0.03 * pattern
    return normal_from_height(height), np.clip(rough, 0.0, 1.0)


def _image(name, rgb, size):
    import bpy
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,))], axis=-1).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def add_maps(material):
    """Adds the normal and roughness maps to a skin material whose base colour comes from an image texture."""
    import bpy
    tree = material.node_tree
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    base = bsdf.inputs["Base Color"].links[0].from_node
    image = base.image
    src = image.copy()
    src.scale(NORMAL_SIZE, NORMAL_SIZE)
    px = np.empty(NORMAL_SIZE * NORMAL_SIZE * 4, np.float32)
    src.pixels.foreach_get(px)
    bpy.data.images.remove(src)
    rgb = px.reshape(NORMAL_SIZE, NORMAL_SIZE, 4)[..., :3]
    normal, rough = maps(rgb)
    small = rough.reshape(ROUGHNESS_SIZE, NORMAL_SIZE // ROUGHNESS_SIZE, ROUGHNESS_SIZE, NORMAL_SIZE // ROUGHNESS_SIZE).mean(axis=(1, 3))
    normal_img = _image(f"{image.name}_normal", normal, NORMAL_SIZE)
    rough_img = _image(f"{image.name}_roughness", np.repeat(small[..., None], 3, axis=-1), ROUGHNESS_SIZE)
    nt = tree.nodes.new("ShaderNodeTexImage")
    nt.image = normal_img
    nm = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(nt.outputs["Color"], nm.inputs["Color"])
    tree.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    rt = tree.nodes.new("ShaderNodeTexImage")
    rt.image = rough_img
    sep = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(rt.outputs["Color"], sep.inputs["Color"])
    tree.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    return normal_img.name, rough_img.name
