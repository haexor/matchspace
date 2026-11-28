// Semi-transparent trail behind the ball: the viewer sees where the ball came from and where it is going, even with high balls.
// No state of its own: the trail is read per frame from the match data of the last seconds, so after jumping in time it is correct at once.
// In the air (height above the ground) yellow and stronger, on the ground white and paler; where the ball was unknown (hidden), it breaks off.
import * as THREE from 'three';

const SECONDS = 1.6;      // the trail reaches back this far
const SEGMENTS = 56;      // sample points of the trail
const WIDTH_HEAD = 0.07;  // m width at the ball (narrow: otherwise the band looks like a piece of cloth from up close)
const WIDTH_TAIL = 0.02;  // m width at the end
const RAMP = 4;           // sample points away from the ball over which the trail fades in (no blob at the ball)
const SPEED_MIN = 1.5, SPEED_FULL = 4;   // m/s: below SPEED_MIN there is no trail (ball in the hand, ball at rest), from SPEED_FULL full strength
const ALPHA_AIR = 0.62, ALPHA_GROUND = 0.34;
const AIR = new THREE.Color('#ffe600'), GROUND = new THREE.Color('#ffffff');
const LIFT = 0.11;        // centre of the ball above the ground

export function createBallTrail({ scene, sample, ballIndex, fps, enabled = true }) {
  if (!enabled || ballIndex < 0) return { update() {} };
  const verts = (SEGMENTS + 1) * 2;
  const position = new THREE.BufferAttribute(new Float32Array(verts * 3), 3);
  const color = new THREE.BufferAttribute(new Float32Array(verts * 4), 4);
  const index = [];
  for (let i = 0; i < SEGMENTS; i++) {
    const a = i * 2;
    index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', position);
  geometry.setAttribute('color', color);
  geometry.setIndex(index);
  const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({
    vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
  }));
  mesh.frustumCulled = false;
  mesh.renderOrder = 5;
  mesh.visible = false;
  scene.add(mesh);

  const pts = Array.from({ length: SEGMENTS + 1 }, () => new THREE.Vector3());
  const known = new Array(SEGMENTS + 1).fill(false);
  const dir = new THREE.Vector3(), view = new THREE.Vector3(), side = new THREE.Vector3(), c = new THREE.Color();
  const span = SECONDS * fps;   // Frames

  /** t: time in frames, camera: for orienting the band towards the viewer. */
  function update(t, camera) {
    if (!sample(ballIndex, t, pts[0])) { mesh.visible = false; return; }
    let run = true;      // known continuously from the ball on: at the first gap the trail breaks off
    known[0] = true;
    for (let i = 1; i <= SEGMENTS; i++) {
      const at = t - (i / SEGMENTS) * span;
      run = run && at >= 0 && sample(ballIndex, at, pts[i]);
      known[i] = run;
      if (!run) pts[i].copy(pts[i - 1]);
    }
    for (const p of pts) p.y += LIFT;
    let any = false;
    for (let i = 0; i <= SEGMENTS; i++) {
      const next = Math.min(SEGMENTS, i + 1), prev = Math.max(0, i - 1);
      let fade = known[i] ? 1 - i / SEGMENTS : 0;
      fade = Math.pow(fade, 1.25) * Math.min(1, i / RAMP);
      dir.subVectors(pts[prev], pts[next]);
      const speed = dir.length() / (((next - prev) * span) / SEGMENTS / fps);   // m/s an dieser Stelle
      const k = Math.min(1, Math.max(0, (speed - SPEED_MIN) / (SPEED_FULL - SPEED_MIN)));
      fade *= k * k * (3 - 2 * k);
      if (dir.lengthSq() < 1e-8) dir.set(1, 0, 0);
      view.subVectors(camera.position, pts[i]);
      side.crossVectors(dir, view).normalize().multiplyScalar((WIDTH_HEAD + (WIDTH_TAIL - WIDTH_HEAD) * (i / SEGMENTS)) / 2);
      const air = Math.min(1, Math.max(0, (pts[i].y - LIFT) / 0.8));
      c.copy(GROUND).lerp(AIR, air);
      const alpha = fade * (ALPHA_GROUND + (ALPHA_AIR - ALPHA_GROUND) * air);
      for (const [k, sign] of [[0, 1], [1, -1]]) {
        const v = i * 2 + k;
        position.setXYZ(v, pts[i].x + sign * side.x, pts[i].y + sign * side.y, pts[i].z + sign * side.z);
        color.setXYZW(v, c.r, c.g, c.b, alpha);
      }
      any ||= fade > 0;
    }
    position.needsUpdate = true;
    color.needsUpdate = true;
    mesh.visible = any;
  }
  return { update };
}
