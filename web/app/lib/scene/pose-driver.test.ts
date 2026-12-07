import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { clavicleLift, frame, straightElbow } from './pose-driver';

const X = new THREE.Vector3(1, 0, 0);

describe('frame', () => {
  it('keeps the shoulder line exact when told to keep left: a dropped shoulder tilts the chest', () => {
    const line = new THREE.Vector3(Math.cos(0.2), Math.sin(0.2), 0);       // left shoulder 11° up
    const q = frame(line, new THREE.Vector3(0, 1, 0), 'left', new THREE.Quaternion());
    const left = X.clone().applyQuaternion(q);
    expect(left.angleTo(line)).toBeLessThan(1e-6);
  });

  it('keeps the trunk axis exact when told to keep up: the shoulder tilt is lost', () => {
    const line = new THREE.Vector3(Math.cos(0.2), Math.sin(0.2), 0);
    const q = frame(line, new THREE.Vector3(0, 1, 0), 'up', new THREE.Quaternion());
    expect(X.clone().applyQuaternion(q).y).toBeCloseTo(0, 6);
  });
});

describe('clavicleLift', () => {
  const neck = new THREE.Vector3(0, 1.5, 0), up = new THREE.Vector3(0, 1, 0);
  const at = (deg: number) => neck.clone().add(new THREE.Vector3(Math.cos(deg * Math.PI / 180), -Math.sin(deg * Math.PI / 180), 0).multiplyScalar(0.2));

  it('is zero for the rest droop of 18°', () => {
    expect(clavicleLift(neck, at(18), up)).toBeCloseTo(0, 6);
  });

  it('raises the shoulder for a shrug and lowers it for a drop', () => {
    expect(clavicleLift(neck, at(5), up)).toBeCloseTo(13 * Math.PI / 180, 6);
    expect(clavicleLift(neck, at(25), up)).toBeCloseTo(-7 * Math.PI / 180, 6);
  });

  it('stays within the human range', () => {
    expect(clavicleLift(neck, at(-40), up)).toBeCloseTo(25 * Math.PI / 180, 6);
    expect(clavicleLift(neck, at(60), up)).toBeCloseTo(-12 * Math.PI / 180, 6);
  });
});

describe('straightElbow', () => {
  const up = new THREE.Vector3(0, -1, 0), none = new THREE.Quaternion();   // upper arm hanging, its front the model's forward (z)

  it('keeps a forward bend', () => {
    const fore = new THREE.Vector3(0, -1, 1).normalize();
    straightElbow(none, up, fore);
    expect(fore.z).toBeCloseTo(Math.SQRT1_2, 6);
  });

  it('straightens a bend behind the upper arm and keeps the sideways part', () => {
    const fore = new THREE.Vector3(0.1, -1, -0.3).normalize();
    straightElbow(none, up, fore);
    expect(fore.z).toBeCloseTo(0, 6);
    expect(fore.x).toBeGreaterThan(0.09);
    expect(fore.length()).toBeCloseTo(1, 6);
  });
});
