// The blur of the bloom pass as it was in three.js 0.170.0. r187 changed it (the Gaussian's sigma is a third of the kernel size, with kernels twice as long,
// and the taps are paired), which spreads a different, wider glow around bright lines. The owner judged that against the 0.170 picture in feature 030 and
// kept the old one, so the pass gets the old blur materials. Code of the 0.170.0 `UnrealBloomPass.getSeperableBlurMaterial` (MIT, three.js authors).
import * as THREE from 'three'
import type { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'

/** Kernel sizes of the five mip levels in 0.170.0. */
export const LEGACY_KERNELS = [3, 5, 7, 9, 11] as const

/** Weights of one side of the blur, the first for the centre tap: a Gaussian of sigma = kernel size, cut off at the kernel size. */
export function legacyCoefficients(kernelRadius: number): number[] {
  return Array.from({ length: kernelRadius }, (_, i) => 0.39894 * Math.exp(-0.5 * i * i / (kernelRadius * kernelRadius)) / kernelRadius)
}

export function legacyBlurMaterial(kernelRadius: number): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    defines: { KERNEL_RADIUS: kernelRadius },
    uniforms: {
      colorTexture: { value: null },
      invSize: { value: new THREE.Vector2(0.5, 0.5) },
      direction: { value: new THREE.Vector2(0.5, 0.5) },
      gaussianCoefficients: { value: legacyCoefficients(kernelRadius) },
    },
    vertexShader: `varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
      }`,
    fragmentShader: `#include <common>
      varying vec2 vUv;
      uniform sampler2D colorTexture;
      uniform vec2 invSize;
      uniform vec2 direction;
      uniform float gaussianCoefficients[KERNEL_RADIUS];
      void main() {
        float weightSum = gaussianCoefficients[0];
        vec3 diffuseSum = texture2D( colorTexture, vUv ).rgb * weightSum;
        for ( int i = 1; i < KERNEL_RADIUS; i ++ ) {
          float x = float( i );
          float w = gaussianCoefficients[i];
          vec2 uvOffset = direction * invSize * x;
          vec3 sample1 = texture2D( colorTexture, vUv + uvOffset ).rgb;
          vec3 sample2 = texture2D( colorTexture, vUv - uvOffset ).rgb;
          diffuseSum += ( sample1 + sample2 ) * w;
          weightSum += 2.0 * w;
        }
        gl_FragColor = vec4( diffuseSum / weightSum, 1.0 );
      }`,
  })
}

/** Replaces the five blur materials of the pass (a public list) by the 0.170 ones, keeping each one's size uniform. Throws when a new three.js changed the list. */
export function useLegacyBloomBlur(pass: UnrealBloomPass): void {
  const materials = pass.separableBlurMaterials
  if (!Array.isArray(materials) || materials.length !== LEGACY_KERNELS.length) throw new Error('bloom: the blur materials of three.js changed')
  materials.forEach((old, i) => {
    const material = legacyBlurMaterial(LEGACY_KERNELS[i]!)
    material.uniforms.invSize!.value = (old.uniforms.invSize!.value as THREE.Vector2).clone()
    old.dispose()
    materials[i] = material
  })
}
