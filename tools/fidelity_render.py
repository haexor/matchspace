#!/usr/bin/env python3
"""Render side of the fidelity report: the real viewer, headless, from the video lens (helper module).

Opens the match page with fidelity=1 in Chromium (Mesa llvmpipe in the devShell, tools/viewer_shot.py), sets the render camera of
tools/fidelity_camera.py and takes per moment the passes of contracts/viewer.md: `beauty` and `background` (canvas screenshots), `ids`
(flat id colours) and `solo` for players whose silhouette touches another one. Every picture is resampled into the region's lens geometry
(`remap_tables`; ids with nearest neighbour so that the codes stay exact).
"""
import base64
import os
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import fidelity_measure as fm  # noqa: E402
import viewer_shot as vs  # noqa: E402

READY_TIMEOUT = 120000   # ms
CAPTURE_TIMEOUT = 300000  # ms: a canvas capture waits for two stable frames; software rendering on a throttled CPU (battery) takes ~11 s each


def _png(data_url):
    return cv2.imdecode(np.frombuffer(base64.b64decode(data_url.split(",", 1)[1]), np.uint8), cv2.IMREAD_COLOR)


def touching(code, entities, pad=2):
    """Players whose silhouette box (padded) overlaps another drawn entity's box."""
    boxes = {}
    for name, m in fm.silhouettes(code, entities).items():
        v, u = np.nonzero(m)
        boxes[name] = (u.min() - pad, v.min() - pad, u.max() + pad, v.max() + pad)
    out = set()
    names = sorted(boxes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = boxes[a], boxes[b]
            if A[0] <= B[2] and B[0] <= A[2] and A[1] <= B[3] and B[1] <= A[3]:
                out.update(n for n in (a, b) if n != "ball")
    return sorted(out)


class RenderSession:
    """One browser page on the scene, set to the render view."""

    def __init__(self, scene, view, remap, quality="high", web=None, build=None):
        from playwright.sync_api import sync_playwright
        self.view, self.remap = view, remap
        self.server = vs.serve(web, build)
        self._p = sync_playwright().start()
        args, env = vs.browser_options(os.environ)
        self.browser = self._p.chromium.launch(args=args, env=env)
        self.page = self.browser.new_page(viewport={"width": view.width, "height": view.height}, device_scale_factor=1, locale=vs.LOCALE)
        fx = "fx=0" if quality == "low" else "fx=1"
        extra = f"labels=0&trail=0&fidelity=1&quality={quality}&{fx}"
        self.page.goto(vs.viewer_url(self.server.server_address[1], scene, None, None, None, False, False, "", extra))
        self.page.wait_for_function(vs.READY, timeout=READY_TIMEOUT)
        problem = vs.state_problem(self.page.evaluate(vs.STATE))
        if problem or not self.page.evaluate("Boolean(window.__fidelity)"):
            raise RuntimeError(problem or "the page has no fidelity hook (viewer build too old?)")
        self.page.evaluate("v => window.__fidelity.setView(v)", view.to_hook())
        self.legend = self.page.evaluate("() => window.__fidelity.legend()")
        self.renderer = self.page.evaluate("""() => { const c = document.createElement('canvas').getContext('webgl2');
            const i = c && c.getExtension('WEBGL_debug_renderer_info'); return i ? c.getParameter(i.UNMASKED_RENDERER_WEBGL) : 'unknown' }""")

    def _region(self, image, nearest=False):
        mx, my = self.remap
        return cv2.remap(image, mx, my, cv2.INTER_NEAREST if nearest else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    def _canvas(self):
        png = self.page.locator("canvas").first.screenshot(timeout=CAPTURE_TIMEOUT)
        return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)

    def shift(self, dx, dy):
        self.page.evaluate(f"window.__fidelity.shift({float(dx)}, {float(dy)})")

    def moment(self, frame):
        """{beauty, background, ids, solo: {player: ids image}} as region crops (BGR)."""
        self.page.evaluate(f"window.__fidelity.setFrame({int(frame)})")
        beauty = self._canvas()
        ids = _png(self.page.evaluate("() => window.__fidelity.capture('ids').png"))
        self.page.evaluate("window.__fidelity.setPass('background')")
        self.page.evaluate(vs.STEP_SETTLE)
        background = self._canvas()
        self.page.evaluate("window.__fidelity.setPass('beauty')")
        self.page.evaluate(vs.STEP_SETTLE)
        ids_region = self._region(ids, nearest=True)
        code, _ = fm.decode_ids(ids_region)
        solo = {}
        for pid in touching(code, self.legend["entities"]):
            data = self.page.evaluate(f"() => window.__fidelity.capture('solo', {pid!r}).png")
            solo[pid] = self._region(_png(data), nearest=True)
        return {"beauty": self._region(beauty), "background": self._region(background), "ids": ids_region, "solo": solo}

    def beauty_ids(self, frame):
        """{beauty, ids} as region crops (BGR): the two passes the colour calibration needs (tools/looks_calibrate.py)."""
        self.page.evaluate(f"window.__fidelity.setFrame({int(frame)})")
        beauty = self._canvas()
        ids = _png(self.page.evaluate("() => window.__fidelity.capture('ids').png"))
        return {"beauty": self._region(beauty), "ids": self._region(ids, nearest=True)}

    def close(self):
        self.browser.close()
        self._p.stop()
        self.server.shutdown()
