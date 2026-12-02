import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { withSkinLight } from './skin-light'

// 022 US2: the skin light comes on top of the face (image-AI face recoloured to the measured skin, PR #51); it must not replace it.
function compile(material: THREE.Material) {
  const shader = {
    uniforms: {},
    vertexShader: '#include <common>\nvoid main() {\n#include <begin_vertex>\n}',
    fragmentShader: '#include <common>\n#include <lights_physical_pars_fragment>\nvoid main() {\n#include <map_fragment>\n}',
  } as unknown as THREE.WebGLProgramParametersWithUniforms
  material.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
  return shader
}

describe('withSkinLight', () => {
  it('keeps an earlier face extension and adds its own after it', () => {
    const material = new THREE.MeshPhysicalMaterial()
    material.onBeforeCompile = (shader) => {
      shader.uniforms.faceOn = { value: 1 }
      shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', '#include <map_fragment>\nfaceSkinShift(x);')
    }
    material.customProgramCacheKey = () => 'matchspace-template-face'
    withSkinLight(material)
    const shader = compile(material)
    expect(shader.uniforms.faceOn).toBeDefined()
    expect(shader.fragmentShader).toContain('faceSkinShift(x);')
    expect(shader.fragmentShader).toContain('skinWrap')
    expect(shader.vertexShader).toContain('vSkinThickness = skinThickness;')
    expect(material.customProgramCacheKey()).toBe('matchspace-template-face+skin-light')
  })

  it('works on a skin without a face', () => {
    const material = new THREE.MeshPhysicalMaterial()
    withSkinLight(material)
    expect(compile(material).fragmentShader).toContain('skinBack')
  })
})
