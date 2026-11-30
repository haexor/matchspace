import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { frame } from './pose-driver';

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
