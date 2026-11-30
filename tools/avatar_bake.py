#!/usr/bin/env python3
"""Reads the real body mesh of the figures out of the viewer: the mesh in the rest pose (once) and, per frame, the bone matrices of each figure.

Why: so far tools/veo_looks.py has laid the video frames onto a simplified body (elliptic cylinders) and the viewer shows the texture on a
different one (the avatar mesh). Every deviation between the two bodies distorts the print. With the bone matrices from the viewer, tools/avatar_mesh.py
computes the mesh in every frame exactly as the viewer draws it, and veo_looks.py takes the colours from this surface.

Usage:
    .venv/bin/python tools/avatar_bake.py SCENE OUTPUT.pkl [--from 0] [--to N]
SCENE is the folder under web/data/ (for example veo-scene-close-own).
"""
import argparse
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import viewer_shot  # noqa: E402

STATIC = """() => {
  const { avatars } = window.__bake;
  const [first] = [...avatars.values()];
  let body = null;
  first.root.traverse((o) => { if (o.isSkinnedMesh && !o.name.startsWith('Hair_') && !o.name.startsWith('Kit_') && !o.name.startsWith('Eyebrows') && !o.name.startsWith('Eyes') && o.geometry.attributes.position.count > 4000) body = o; });
  const g = body.geometry, a = g.attributes;
  return { position: Array.from(a.position.array), normal: Array.from(a.normal.array), skinIndex: Array.from(a.skinIndex.array), skinWeight: Array.from(a.skinWeight.array),
           look: Array.from(a.look.array), wear: a.wear ? Array.from(a.wear.array) : null, index: Array.from(g.index.array), bones: body.skeleton.bones.map((b) => b.name),
           boneInverses: body.skeleton.boneInverses.flatMap((m) => Array.from(m.elements)), bind: Array.from(body.bindMatrix.elements) };
}"""

FRAME = """async (f) => {
  const { avatars, ENTITIES, setTime } = window.__bake;
  setTime(f);
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const out = {};
  for (const [i, av] of avatars) {
    if (!av.root.visible) continue;
    let body = null;
    av.root.traverse((o) => { if (o.isSkinnedMesh && !o.name.startsWith('Hair_') && !o.name.startsWith('Kit_') && !o.name.startsWith('Eyebrows') && !o.name.startsWith('Eyes') && o.geometry.attributes.position.count > 4000) body = o; });
    av.root.updateMatrixWorld(true);
    body.skeleton.update();
    out[ENTITIES[i].id] = { mw: Array.from(body.matrixWorld.elements), bind: Array.from(body.bindMatrix.elements), bindInv: Array.from(body.bindMatrixInverse.elements),
                            bones: Array.from(body.skeleton.boneMatrices) };
  }
  return out;
}"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("output")
    ap.add_argument("--from", type=int, default=0, dest="start")
    ap.add_argument("--to", type=int, default=None, dest="end")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    server = viewer_shot.serve()
    args, env = viewer_shot.browser_options(os.environ)
    began = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=args, env=env)
        page = browser.new_page(viewport={"width": 640, "height": 400}, locale=viewer_shot.LOCALE)
        page.on("pageerror", lambda e: print("Page error:", str(e)[:200]))
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/?match={a.scene}&ui=0&ref=0&bake=1&figure=legacy&fx=0&mode=free&t={a.start / 25}")
        page.wait_for_function(viewer_shot.READY, timeout=120000)
        message = viewer_shot.state_problem(page.evaluate(viewer_shot.STATE))
        if message:
            raise SystemExit(message)
        page.wait_for_function("window.__bake && window.__bake.avatars.size > 0", timeout=120000)
        page.wait_for_timeout(2000)
        static = page.evaluate(STATIC)
        total = page.evaluate("window.__bake.frames")
        last = total - 1 if a.end is None else a.end
        frames = {}
        for f in range(a.start, last + 1):
            frames[f] = page.evaluate(FRAME, f)
            if f % 50 == 0:
                print(f"  Frame {f}: {len(frames[f])} figures [{time.time() - began:.0f} s]", flush=True)
        browser.close()
    server.shutdown()
    atomic_write.atomic_write(a.output, lambda out: pickle.dump(
        {"static": {k: np.array(v) if k != "bones" else v for k, v in static.items()},
         "frames": {f: {k: {m: np.array(x, np.float64) for m, x in d.items()} for k, d in fr.items()} for f, fr in frames.items()}},
        out, protocol=4))
    print(f"-> {a.output} ({len(frames)} frames), {time.time() - began:.0f} s")


if __name__ == "__main__":
    main()
