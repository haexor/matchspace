import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { PointTexture, WIDTH, boundGeometry, clothUniforms, clothVertexShader, withCloth } from './cloth-material'

// 025 T023: the cloth in the garment's vertex shader.
const source = THREE.ShaderLib.physical.vertexShader

describe('the cloth vertex shader', () => {
  it('adds the cloth\'s offset after the skinning of normal and position, and only when the level is above 0', () => {
    const text = clothVertexShader(source)
    const at = (s: string) => text.indexOf(s)
    expect(at('uniform float clothLevel')).toBeGreaterThan(at('#include <common>'))
    expect(at('objectNormal = normalize(objectNormal + clothLevel')).toBeGreaterThan(at('#include <skinnormal_vertex>'))
    expect(at('objectNormal = normalize(objectNormal + clothLevel')).toBeLessThan(at('#include <defaultnormal_vertex>'))
    expect(at('transformed += clothLevel')).toBeGreaterThan(at('#include <skinning_vertex>'))
    expect(at('transformed += clothLevel')).toBeLessThan(at('#include <project_vertex>'))
    expect(text).toContain('if (clothLevel > 0.0) transformed')
  })

  it('chains an earlier onBeforeCompile and keys the program', () => {
    const material = new THREE.MeshStandardMaterial()
    let earlier = false
    material.onBeforeCompile = () => { earlier = true }
    const uniforms = clothUniforms()
    withCloth(material, uniforms)
    const shader = { vertexShader: source, fragmentShader: '', uniforms: {} as Record<string, THREE.IUniform> }
    material.onBeforeCompile(shader as unknown as THREE.WebGLProgramParametersWithUniforms, {} as THREE.WebGLRenderer)
    expect(earlier).toBe(true)
    expect(shader.uniforms.clothLevel).toBe(uniforms.clothLevel)
    expect(shader.vertexShader).toContain('clothAt(0)')
    expect(material.customProgramCacheKey()).toMatch(/-cloth$/)
  })
})

describe('point texture and bound geometry', () => {
  it('keeps the offsets in the first rows and the normal changes in the next', () => {
    const t = new PointTexture(WIDTH + 3)
    expect(t.rows).toBe(2)
    const offsets = Float32Array.from({ length: 3 * (WIDTH + 3) }, (_, i) => i), normals = offsets.map((x) => -x)
    t.write(offsets, normals)
    const data = t.texture.image.data as unknown as Float32Array
    const v = WIDTH + 1                                            // second row, second texel
    expect(Array.from(data.subarray(4 * v, 4 * v + 3))).toEqual([3 * v, 3 * v + 1, 3 * v + 2])
    const n = WIDTH * t.rows * 4
    expect(Array.from(data.subarray(n + 4 * v, n + 4 * v + 3))).toEqual([-3 * v, -3 * v - 1, -3 * v - 2])
    expect(data.length).toBe(2 * n)
  })

  it('adds the binding to a copy and leaves the shared geometry alone', () => {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, 1, 0, 0], 3))
    const binding = { corners: Uint32Array.from([0, 1, 2, 3, 4, 5]), bary: Float32Array.from([0.2, 0.3, 0.5, 1, 0, 0]) }
    const bound = boundGeometry(g, binding)
    expect(bound).not.toBe(g)
    expect(g.getAttribute('clothA')).toBeUndefined()
    expect(bound.getAttribute('clothA').getY(1)).toBe(4)                    // second corner of vertex 1
    expect(bound.getAttribute('clothA').getW(0)).toBeCloseTo(0.2)          // first weight
    expect(bound.getAttribute('clothB').getX(0)).toBeCloseTo(0.3)          // second weight
  })
})
