#!/usr/bin/env python3
"""Image of the viewer (web/) with WebGL, without a window: for checking scenes, textures and pose where no screen is available.

Starts a small web server for the built viewer (web/.output/public, from `pnpm -C web generate`) with web/data and web/models laid over it, opens the
viewer in a Chromium via Playwright, waits until the page reports its state (`<html data-viewer-state>` is no longer `loading`), and saves an image.
Build the viewer first: nix develop --command pnpm -C web generate

Browser and graphics:
  - In the Nix devShell (atom com.github.haexmas.atoms.nix-playwright) the shell sets PLAYWRIGHT_BROWSERS_PATH to the browsers of the pinned nixpkgs and
    PLAYWRIGHT_GL_* to Mesa (llvmpipe, software WebGL). The paths go only to the browser process, not to the shell.
  - Without these variables (without the devShell) Playwright uses its own browser and the machine's graphics.
  - The Playwright client must match the browsers: pip install playwright==<playwright-driver.version> (see the atom's README).

Usage:
    python tools/viewer_shot.py SCENE OUTPUT.png [--time 3.2] [--player own-6] [--mode follow|free|fp] [--zoom 0] [--no-ui]
                                [--width 1200] [--height 800] [--original] [--page squad] [--query "turn=0&side=back"]
                                [--web ../matchspace/web] [--scale 1] [--penetration RESULT.json [--step 5]]
SCENE is the folder under web/data/ (for example veo-scene-close-own). The original video under the scene stays off, except with --original.
--page opens another page of the viewer (player, squad, play) with match=SCENE; --query adds parameters as they are.
--web serves /data/ and /models/ from another web folder (a worktree has neither: point it at the main checkout's web/).
--clip (with --page compare): OUTPUT is an .mp4 under data/work/ (it shows minors): the page is stepped frame by frame through its range
(window.__compare) and the images are encoded with ffmpeg at 25 fps of playback time times the speed of --query (speed=0.25 default).
--penetration (match viewer): runs the garment penetration check of the template figure (window.__figureCheck with check=1, feature 017 SC-004)
on every --step-th frame, writes its result as JSON and prints one line per figure and the verdict against the target (fewer than 1 % of the
checked frames per figure with body more than 2 mm outside its garments); exit status 1 when a figure misses the target, 3 when the check
is incomplete (a pose chunk could not be loaded, or a figure has no checked frame): then the result says nothing about the target.
--cloth-report (match viewer): the cloth report of feature 025 (tools/viewer_cloth.py) with cloth off and on, plus the garment check at
--step; writes RESULT.json, prints both side by side, exit status 1 on a cloth or garment limit failure and 3 when either check is incomplete.
"""
import argparse
import http.server
import json
import math
import os
import threading
from pathlib import Path

import viewer_cloth

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
BUILD = WEB / ".output" / "public"
OVERLAY_PREFIXES = ("/data/", "/models/")      # served from WEB (git-ignored local data); everything else from BUILD
BUILD_HINT = "build the viewer first: nix develop --command pnpm -C web generate"
# Language-independent ready signal of the page: set, and not `loading` any more (`ready` or `error`).
READY = "(() => { const s = document.documentElement.dataset.viewerState; return Boolean(s) && s !== 'loading'; })()"
STATE = "document.documentElement.dataset.viewerState"
LOCALE = "de-DE"                                # screenshots stay German whatever the machine's locale is
GL_ARGS = ["--use-angle=gl", "--ignore-gpu-blocklist", "--disable-gpu-sandbox"]


def browser_options(environ):
    """(Launch arguments, environment) for the browser process. With PLAYWRIGHT_GL_* (Nix devShell) only this process gets Mesa's libraries and the
    software renderer; without them the environment stays unchanged and the machine provides the graphics."""
    env = dict(environ)
    if environ.get("PLAYWRIGHT_GL_LIBRARY_PATH"):
        env["LD_LIBRARY_PATH"] = environ["PLAYWRIGHT_GL_LIBRARY_PATH"]
        env["__EGL_VENDOR_LIBRARY_FILENAMES"] = environ.get("PLAYWRIGHT_GL_EGL_VENDOR", "")
        env["LIBGL_DRIVERS_PATH"] = environ.get("PLAYWRIGHT_GL_DRIVERS", "")
        env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    return list(GL_ARGS), env


def viewer_url(port, scene, time, player, mode, ui, original, page="", extra=""):
    """Address of a viewer page; `page` is the route without slash ('' = match viewer), `extra` further query parameters."""
    query = [f"match={scene}"]
    if time is not None:
        query.append(f"t={time}")
    if player:
        query.append(f"player={player}")
    if mode:
        query.append(f"mode={mode}")
    if not ui:
        query.append("ui=0")
    if not original:
        query.append("ref=0")
    if extra:
        query.append(extra.lstrip("&?"))
    return f"http://127.0.0.1:{port}/{page.strip('/')}?" + "&".join(query)


def state_problem(state):
    """Message for a page state that is not `ready` (None when it is)."""
    if state == "ready":
        return None
    return f"Viewer state: {state or 'not reported'}"


def require_build(build=None):
    """Exit with a clear message when the viewer has not been built (build/index.html missing)."""
    build = Path(BUILD if build is None else build)
    if not (build / "index.html").is_file():
        raise SystemExit(BUILD_HINT)
    return build


def serve(web=None, build=None):
    """Serve the built viewer: /data/ and /models/ from `web`, everything else from `build`."""
    web = str(WEB if web is None else web)
    build = str(require_build(build))

    class Overlay(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path):
            url_path = path.split("?", 1)[0].split("#", 1)[0]
            self.directory = web if url_path.startswith(OVERLAY_PREFIXES) else build
            return super().translate_path(path)

        def log_message(self, *args):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Overlay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


CLIP_FPS = 25
STEP_SETTLE = "new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))"


def clip_frames(first, last, speed, fps=CLIP_FPS, scene_fps=25):
    """Scene frames of a clip of the range first..last played at `speed` and recorded at `fps`."""
    step = scene_fps * speed / fps
    count = int(math.floor((last - first) / step)) + 1 if last >= first else 0
    return [first + i * step for i in range(count)]


def clip_speed(query):
    """speed of a /compare query string (0.25 when missing or not one of 0.25, 0.5, 1)."""
    for part in query.lstrip("?&").split("&"):
        key, _, value = part.partition("=")
        if key == "speed":
            try:
                speed = float(value)
            except ValueError:
                break
            return speed if speed in (0.25, 0.5, 1.0) else 0.25
    return 0.25


def clip_output(path):
    """The clip's path; SystemExit unless it is an .mp4 inside this checkout's data/work/ folder (footage of minors stays local)."""
    out = Path(path).resolve()
    if out.suffix != ".mp4":
        raise SystemExit("--clip writes an .mp4")
    try:
        out.relative_to((ROOT / "data" / "work").resolve())
    except ValueError:
        raise SystemExit("--clip writes only under data/work/ (the clip shows minors and stays local)") from None
    return out


POSE_READY = "window.__compare.poseReady({frame})"
CLIP_POSE_TIMEOUT = 10000   # ms: a pose chunk that never arrives ends the clip instead of exporting a stale image


def pose_ready(frame):
    """Page expression that is true once the current pose of exactly this frame has been sampled."""
    return POSE_READY.format(frame=frame)


def record_clip(page, output, speed, tmp):
    """Steps the compare page through its range and encodes the images with ffmpeg. Returns the number of frames."""
    import subprocess
    first, last = page.evaluate("window.__compare.frames")
    frames = clip_frames(first, last, speed)
    for i, f in enumerate(frames):
        page.evaluate(f"window.__compare.setFrame({f})")
        page.wait_for_function(pose_ready(f), timeout=CLIP_POSE_TIMEOUT)
        page.evaluate(STEP_SETTLE)
        page.wait_for_timeout(40)                          # the original video seeks to the frame
        page.screenshot(path=str(Path(tmp) / f"{i:05d}.png"))
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(CLIP_FPS), "-i", str(Path(tmp) / "%05d.png"),
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "20", str(output)], check=True)
    return len(frames)


FRAME_MS = "document.documentElement.dataset.frameMs"
GPU = "document.documentElement.dataset.gpu || 'unknown'"     # the GPU the page renders on (022 research R1)
PRIME = {"__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia", "__VK_LAYER_NV_optimus": "NVIDIA_only"}
PRIME_ARGS = ["--ozone-platform=x11"]          # PRIME offload reaches the browser through GLX (XWayland); on Wayland it stays on the iGPU
NO_VSYNC_ARGS = ["--disable-gpu-vsync", "--disable-frame-rate-limit"]   # the frame time without the display's 60 Hz cap
WARM_WINDOWS = 1                               # first windows hold loading and shader compilation (2026-12-02: 143 ms, then 16.7 ms)


def prime_env(env):
    """The browser environment with NVIDIA PRIME render offload: on a laptop with hybrid graphics the browser runs on the dedicated GPU."""
    return {**env, **PRIME}


def frame_median(windows, warm=WARM_WINDOWS):
    """Median of the frame-time windows after the first `warm` ones, or None when none is left."""
    kept = sorted(float(w) for w in windows[warm:] if w is not None and math.isfinite(float(w)) and float(w) > 0)
    if not kept:
        return None
    n = len(kept)
    return kept[n // 2] if n % 2 else (kept[n // 2 - 1] + kept[n // 2]) / 2


def read_gpu(page):
    """The GPU string the page reports (<html data-gpu>), or 'unknown'."""
    try:
        return str(page.evaluate(GPU)) or "unknown"
    except Exception:   # noqa: BLE001 - no name is a message, not an abort
        return "unknown"


def read_frame_time(page, timeout=20000, windows=1):
    """Frame time (ms) the page reports: with windows=1 its first full window; with more, the median of the windows after the warm-up
    (frame_median) as the page completes them one by one. None without a measurement."""
    try:
        seen = []
        for _ in range(windows):
            last = seen[-1] if seen else ""
            page.wait_for_function(f"Boolean({FRAME_MS}) && {FRAME_MS} !== {json.dumps(last)}", timeout=timeout)
            seen.append(page.evaluate(FRAME_MS))
        return float(seen[0]) if windows == 1 else frame_median(seen)
    except Exception:   # noqa: BLE001 - no measurement is a message, not an abort
        return None


def frame_line(ms, gpu=None):
    """Report line of a frame time measurement, with the GPU it was measured on when known."""
    on = f" on {gpu}" if gpu else ""
    if ms is None or not math.isfinite(ms) or ms <= 0:
        return f"frame time: not measured{on}"
    return f"frame time: {ms:.1f} ms ({1000 / ms:.0f} fps){on}"


PENETRATION_QUERY = "check=1&fx=0"     # fx only changes materials, not the geometry the check measures; fx=0 keeps the page's own rendering light
PENETRATION_RUN = "(step) => window.__figureCheck(step)"


def penetration_query(extra=""):
    """Query parameters of the match viewer for the penetration check, followed by those of --query."""
    extra = extra.lstrip("&?")
    return PENETRATION_QUERY + (f"&{extra}" if extra else "")


PENETRATION_EXIT = {"pass": 0, "fail": 1, "incomplete": 3}


def _incomplete(figure):
    """Why a figure was not fully checked (window.__figureCheck's `incomplete`), also for a figure without checked frames."""
    return figure.get("incomplete") or (None if figure["frames"] else "noFrames")


def penetration_verdict(result):
    """SC-004: 'pass' when every figure's share of violating frames is below the target (window.__figureCheck's `target`), 'fail' when one
    reaches it, 'incomplete' when there is no figure, a pose chunk could not be loaded or a figure was not fully checked."""
    figures = result["figures"]
    if not figures or result.get("failedChunks") or any(_incomplete(f) for f in figures):
        return "incomplete"
    return "pass" if all(f["share"] < result["target"] for f in figures) else "fail"


def penetration_exit(result):
    """Exit status for the body and shorts checks: 0 pass, 1 target missed, 3 incomplete."""
    verdicts = [penetration_verdict(result)]
    shorts_verdict = result.get("shortsVerdict")
    if shorts_verdict is not None:
        verdicts.append(shorts_verdict)
    if "incomplete" in verdicts:
        return PENETRATION_EXIT["incomplete"]
    if "fail" in verdicts:
        return PENETRATION_EXIT["fail"]
    return PENETRATION_EXIT["pass"]


def _short(name):
    return name.removeprefix("Garment_")


def _incomplete_note(figure, sampled):
    if _incomplete(figure) == "poseChunks":
        unloaded = figure.get("unloaded", 0)
        if unloaded:
            return f"  INCOMPLETE: pose chunks of {unloaded} of {sampled} frames not loaded"
        return "  INCOMPLETE: a pose chunk before the first posed frame not loaded (fit frame uncertain)"
    return f"  INCOMPLETE: no frame checked (no pose in the data in {figure.get('noPose', sampled)} of {sampled} frames)"


def penetration_lines(result):
    """Readable report of a window.__figureCheck result: one line per figure (incomplete ones first, then worst share first) and the verdict."""
    target, tolerance, sampled = result["target"], result["tolerance"], result["frames"]
    lines = [f"penetration check: {sampled} frames at a step of {result['step']}; a frame fails for a figure when body lies more than "
             f"{tolerance * 1000:g} mm outside its garments along the normal; target: below {target:.0%} of the figure's frames "
             f"({result['seconds']:.0f} s)"]
    figures = sorted(result["figures"], key=lambda f: (not _incomplete(f), -f["share"], -(f["worst"] or {}).get("depth", 0), f["id"]))
    width = max((len(f["id"]) for f in figures), default=0)
    for f in figures:
        mark = "INC " if _incomplete(f) else "FAIL" if f["share"] >= target else "ok  "
        line = f"  {mark} {f['id']:<{width}}  {f['preset'] or '?':<13} {f['violations']:>3}/{f['frames']:<3} frames {f['share']:6.1%}"
        if f.get("fitFrame") is not None:
            line += f"  fit at frame {f['fitFrame']}"
        worst = f["worst"]
        if worst:
            line += f"  deepest {worst['depth'] * 1000:.1f} mm at frame {worst['frame']} ({_short(worst['garment'])}, vertex {worst['vertex']}, {worst['bone']})"
        if f["byGarment"]:
            line += "  frames by garment: " + ", ".join(f"{_short(g)} {n}" for g, n in sorted(f["byGarment"].items(), key=lambda kv: -kv[1]))
        if _incomplete(f):
            line += _incomplete_note(f, sampled)
        lines.append(line)
    count = len(result["figures"])
    verdict = penetration_verdict(result)
    if verdict == "incomplete":
        missing = sum(bool(_incomplete(f)) for f in result["figures"])
        chunks = result.get("failedChunks") or []
        detail = f"{missing} of {count} figures not fully checked" if count else "no figure checked"
        if chunks:
            detail += f"; pose chunk{'s' if len(chunks) > 1 else ''} " + ", ".join(str(c) for c in chunks) + " not loaded"
        lines.append(f"verdict: INCOMPLETE ({detail}; says nothing about the target)")
    else:
        failed = sum(f["share"] >= target for f in result["figures"])
        lines.append(f"verdict: {verdict.upper()} ({failed} of {count} figures at or above {target:.0%})")
    lines += shorts_lines(result)
    lines += self_collision_lines(result)
    return lines


def self_collision_lines(result):
    """Body parts through each other (window.__figureCheck's `selfCollision` per figure, feature 026): one line per figure with frames over the
    touching tolerance, its pairs with the most frames first, and the total."""
    measured = [f for f in result["figures"] if f.get("selfCollision")]
    if not measured:
        return []
    tolerance = measured[0]["selfCollision"]["tolerance"]
    lines = [f"body parts in each other (pairs of parts that may not touch, more than {tolerance * 100:g} cm deep):"]
    width = max(len(f["id"]) for f in measured)
    for f in sorted(measured, key=lambda f: (-f["selfCollision"]["overlapping"], f["id"])):
        s = f["selfCollision"]
        if not s["overlapping"]:
            continue
        pairs = ", ".join(f"{p['pair']} {p['frames']} ({p['deepest'] * 100:.1f} cm)" for p in s["pairs"][:3])
        lines.append(f"  {f['id']:<{width}}  {s['overlapping']:>3}/{s['frames']:<3} frames  {pairs}")
    total, over = sum(f["selfCollision"]["frames"] for f in measured), sum(f["selfCollision"]["overlapping"] for f in measured)
    lines.append(f"body parts total: {over} of {total} figure frames ({over / max(total, 1):.1%}); "
                 f"{len(result['figures']) - len(measured)} figures without a body model")
    return lines


def shorts_lines(result):
    """The shorts under the shirt (window.__figureCheck's `shortsInShirt` per figure): one line per figure with violations, and the verdict."""
    layered = [f for f in result["figures"] if f.get("shortsInShirt")]
    if not layered:
        return []
    target = result["target"]
    lines = ["shorts in the shirt (shorts vertices the shirt covers at rest that come out of it when posed):"]
    width = max(len(f["id"]) for f in layered)
    for f in sorted(layered, key=lambda f: (-f["shortsInShirt"]["share"], f["id"])):
        s = f["shortsInShirt"]
        if not s["violations"]:
            continue
        mark = "FAIL" if s["share"] >= target else "ok  "
        line = f"  {mark} {f['id']:<{width}}  {s['violations']:>3}/{s['frames']:<3} frames {s['share']:6.1%}  covered {s['covered']}, through at rest {s.get('throughAtRest', '?')}"
        if s["worst"]:
            w = s["worst"]
            line += f"  deepest {w['depth'] * 1000:.1f} mm at frame {w['frame']} (vertex {w['vertex']}, {w['bone']})"
        lines.append(line)
    failed = sum(f["shortsInShirt"]["share"] >= target for f in layered)
    clean = sum(not f["shortsInShirt"]["violations"] for f in layered)
    lines.append(f"shorts verdict: {result.get('shortsVerdict', '?').upper()} ({failed} of {len(layered)} figures at or above {target:.0%}, "
                 f"{clean} without any)")
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("output")
    ap.add_argument("--time", type=float)
    ap.add_argument("--player")
    ap.add_argument("--mode", choices=["free", "follow", "fp"])
    ap.add_argument("--zoom", type=int, default=0, help="mouse wheel steps forward")
    ap.add_argument("--no-ui", action="store_true")
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--height", type=int, default=800)
    ap.add_argument("--wait", type=float, default=3.0, help="seconds after loading until the screenshot")
    ap.add_argument("--page", default="", help="route of the page (player, squad, play); default: the match viewer")
    ap.add_argument("--query", default="", help="further query parameters, for example \"turn=0&side=back\"")
    ap.add_argument("--web", help="web folder that serves /data/ and /models/ (default: web/ of this checkout)")
    ap.add_argument("--build", help="viewer build to serve (a copy of web/.output/public, e.g. for before/after shots); default this checkout's")
    ap.add_argument("--scale", type=float, default=1.0, help="device pixel ratio of the screenshot (3 for close-ups)")
    ap.add_argument("--frame-time", action="store_true", help="also print the mean frame time the page measures (<html data-frame-ms>, 5 s windows)")
    ap.add_argument("--headed", action="store_true", help="a visible browser window: the page runs on the GPU and compositor the owner's browser uses (frame times)")
    ap.add_argument("--prime", action="store_true", help="NVIDIA PRIME render offload for the browser (hybrid graphics laptops; through XWayland)")
    ap.add_argument("--no-vsync", action="store_true", help="--frame-time: measure without the display's refresh cap")
    ap.add_argument("--windows", type=int, default=1, help="--frame-time: 5 s windows to read; above 1 the first is dropped and the median kept")
    ap.add_argument("--clip", action="store_true", help="--page compare: write an .mp4 of the range under data/work/ instead of an image")
    ap.add_argument("--penetration", metavar="RESULT.json", help="match viewer: run the garment penetration check (SC-004) and write its result here")
    ap.add_argument("--step", type=int, default=5, help="garment check interval for --penetration or --cloth-report (default 5; cloth report samples every frame)")
    ap.add_argument("--cloth-report", metavar="RESULT.json", help="match viewer: the cloth report with cloth off and on (feature 025)")
    a = ap.parse_args()
    if (a.penetration or a.cloth_report) and a.page.strip("/"):
        raise SystemExit("--penetration and --cloth-report run on the match viewer (no --page)")
    clip = clip_output(a.output) if a.clip else None
    if clip is not None and a.page.strip("/") != "compare":
        raise SystemExit("--clip needs --page compare")
    from playwright.sync_api import sync_playwright
    server = serve(a.web, a.build)
    args, env = browser_options(os.environ)
    if a.prime:
        env, args = prime_env(env), args + PRIME_ARGS
    if a.no_vsync:
        args = args + NO_VSYNC_ARGS
    problems = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=args, env=env, headless=not a.headed)
        page = browser.new_page(viewport={"width": a.width, "height": a.height}, device_scale_factor=a.scale, locale=LOCALE)
        page.on("console", lambda m: problems.append(f"{m.type}: {m.text[:200]}") if m.type == "error" else None)
        page.on("pageerror", lambda e: problems.append(f"Page error: {str(e)[:300]}"))
        query = penetration_query(a.query) if a.penetration else viewer_cloth.cloth_query("off", a.query) if a.cloth_report else a.query
        url = lambda q: viewer_url(server.server_address[1], a.scene, a.time, a.player, a.mode, not a.no_ui, a.original, a.page, q)  # noqa: E731
        page.goto(url(query))
        try:
            page.wait_for_function(READY, timeout=120000)
            message = state_problem(page.evaluate(STATE))
            if message:
                problems.append(message)
        except Exception as err:   # noqa: BLE001 - a timeout is a message here, not an abort
            problems.append(f"Scene not loaded: {str(err)[:120]}")
        page.wait_for_timeout(int(a.wait * 1000))
        if a.zoom:
            page.mouse.move(a.width / 2, a.height / 2)
            for _ in range(a.zoom):
                page.mouse.wheel(0, -300)
                page.wait_for_timeout(120)
            page.wait_for_timeout(1500)
        if clip is not None:
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                count = record_clip(page, clip, clip_speed(a.query), tmp)
            print(f"clip: {count} frames")
        else:
            page.screenshot(path=a.output)
        if a.frame_time:
            frame_ms = read_frame_time(page, windows=a.windows)
            gpu = read_gpu(page)
        penetration = None
        if a.penetration and page.evaluate(STATE) == "ready":
            page.wait_for_function("typeof window.__figureCheck === 'function'", timeout=60000)
            penetration = page.evaluate(PENETRATION_RUN, a.step)
        cloth = None
        if a.cloth_report and page.evaluate(STATE) == "ready":
            def open_page(state):
                page.goto(url(viewer_cloth.cloth_query(state, a.query)))
                page.wait_for_function(READY, timeout=120000)
            cloth = viewer_cloth.run_report(page, open_page, a.step)
        browser.close()
    server.shutdown()
    print(f"-> {a.output}")
    if a.frame_time:
        print(frame_line(frame_ms, gpu))
    if a.penetration and penetration is None:
        problems.append("penetration check not run: the scene did not load")
    if penetration is not None:
        out = Path(a.penetration)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(penetration, indent=1) + "\n")
        print("\n".join(penetration_lines(penetration)))
        print(f"-> {out}")
    if cloth is not None:
        out = Path(a.cloth_report)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(cloth, indent=1) + "\n")
        print("\n".join(viewer_cloth.cloth_lines(cloth)))
        print(f"-> {out}")
    elif a.cloth_report:
        problems.append("cloth report not run: the scene did not load")
    for line in problems[:10]:
        print(line)
    code = combined_check_exit(penetration, cloth)
    if code or problems:
        raise SystemExit(code or 1)


def combined_check_exit(penetration, cloth):
    """Preserve a failure from either requested check; incomplete takes precedence over a limit failure."""
    codes = []
    if penetration is not None:
        codes.append(penetration_exit(penetration))
    if cloth is not None:
        codes.append(viewer_cloth.cloth_exit(cloth))
    return 3 if 3 in codes else 1 if 1 in codes else 0


if __name__ == "__main__":
    main()
