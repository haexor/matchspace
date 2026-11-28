// Original video below the scene (optional): runs in time with the scene, so that one can compare frame by frame.
// Only if meta.reference is set (tools/scene_reference.py). The video stays local next to the scene data.

const $ = (id) => document.getElementById(id);
const DRIFT_S = 0.12;     // how far the video may drift from the scene before it is re-synced
const SHARE = 0.4;        // share of the window height for the original

export function createReference(meta, base, query) {
  const ref = meta.reference;
  const box = $('ref');
  const video = $('refVideo');
  if (!ref || query.get('ref') === '0') return { height: () => 0, sync() {}, available: false, resized() {} };

  let on = true;
  video.src = base + ref.file;
  video.muted = true;
  video.playsInline = true;
  video.preload = 'auto';
  document.body.classList.add('split');
  box.hidden = false;

  const toggle = $('refToggle');
  toggle.hidden = false;
  toggle.addEventListener('click', () => {
    on = !on;
    box.hidden = !on;
    document.body.classList.toggle('split', on);
    toggle.setAttribute('aria-pressed', String(on));
    window.dispatchEvent(new Event('resize'));
  });

  return {
    available: true,
    /** Height of the area that the original takes from the top of the window (without the bar at the bottom). */
    height: () => (on ? Math.round(innerHeight * SHARE) : 0),
    resized() { box.style.height = `${this.height()}px`; },
    /** Bring the video to scene frame `frame`; `playing`/`speed` as in the scene. */
    sync(frame, playing, speed) {
      if (!on) return;
      const want = Math.max(0, frame - ref.startFrame) / ref.fps;
      if (playing) {
        if (video.playbackRate !== speed) video.playbackRate = Math.min(16, Math.max(0.0625, speed));
        if (video.paused) video.play().catch(() => {});
        if (Math.abs(video.currentTime - want) > DRIFT_S) video.currentTime = want;
      } else {
        if (!video.paused) video.pause();
        if (Math.abs(video.currentTime - want) > 0.5 / ref.fps) video.currentTime = want;
      }
    },
  };
}
