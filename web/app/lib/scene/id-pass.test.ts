import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { applyIds, decode, flatMaterial, idColour, legend, regionOf } from './id-pass'

describe('regionOf', () => {
  it('names the body regions of the template and the previous figure', () => {
    expect(regionOf('Body')).toBe('skin')
    expect(regionOf('Hair_short')).toBe('hair')
    expect(regionOf('Eyebrows')).toBe('hair')
    expect(regionOf('Garment_shirt')).toBe('shirt')
    expect(regionOf('Garment_shirtLong')).toBe('shirt')
    expect(regionOf('Garment_shorts')).toBe('shorts')
    expect(regionOf('Garment_socks')).toBe('socks')
    expect(regionOf('Garment_boots')).toBe('boots')
    expect(regionOf('Kit_shirt')).toBe('shirt')
    expect(regionOf('Eyes')).toBe('other')
    expect(regionOf('Teeth')).toBe('other')
  })
})

describe('id colours and legend', () => {
  it('encodes entity index + 1 and the region code, the ball as 255', () => {
    expect(idColour(0, 'skin')).toEqual([1, 1, 0])
    expect(idColour(19, 'boots')).toEqual([20, 6, 0])
    expect(idColour('ball', 'other')).toEqual([255, 0, 0])
    expect(() => idColour(254, 'skin')).toThrow(RangeError)
  })

  it('decodes back through the legend', () => {
    const l = legend(['own-6', 'opponent-15'])
    expect(decode(idColour(1, 'shirt'), l)).toEqual({ entity: 'opponent-15', region: 'shirt' })
    expect(decode(idColour('ball', 'other'), l)).toEqual({ entity: 'ball', region: 'other' })
    expect(decode([0, 0, 0], l)).toBeNull()
    expect(decode([9, 1, 0], l)).toBeNull()
  })
})

describe('flatMaterial', () => {
  it('keeps the source patch and alpha test, replaces only the colour output', () => {
    const source = new THREE.MeshStandardMaterial({ alphaTest: 0.85, transparent: true })
    source.onBeforeCompile = (shader) => { shader.fragmentShader = shader.fragmentShader.replace('void main() {', 'void main() {\n\tif (cover) discard;') }
    const flat = flatMaterial(source, [3, 4, 0])
    const shader = { uniforms: {} as Record<string, THREE.IUniform>, vertexShader: '', fragmentShader: 'uniform float x;\nvoid main() {\n\tgl_FragColor = vec4(1.0);\n}\n' }
    flat.onBeforeCompile(shader as unknown as THREE.WebGLProgramParametersWithUniforms, {} as THREE.WebGLRenderer)
    expect(shader.fragmentShader).toContain('if (cover) discard;')
    expect(shader.fragmentShader.trimEnd().endsWith('gl_FragColor = vec4( idColour, 1.0 );\n}')).toBe(true)
    expect((shader.uniforms.idColour!.value as THREE.Vector3).toArray()).toEqual([3 / 255, 4 / 255, 0])
    expect(flat.alphaTest).toBe(0.85)
    expect(flat.transparent).toBe(false)
    expect(flat.blending).toBe(THREE.NoBlending)
    expect(flat.customProgramCacheKey()).not.toBe(source.customProgramCacheKey())
    expect(flat.customProgramCacheKey()).toContain(source.customProgramCacheKey())
  })
})

describe('applyIds', () => {
  function figure(name: string, transparent = false) {
    const root = new THREE.Group()
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial({ transparent }))
    mesh.name = name
    root.add(mesh)
    return { root, mesh }
  }

  it('draws only the figures in flat colours, hides the rest and blended meshes, and restores everything', () => {
    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0.5, 0.6, 0.7)
    scene.fog = new THREE.Fog(0xffffff, 1, 2)
    const a = figure('Garment_shirt')
    const edge = figure('Hair_short', true)
    a.root.add(edge.mesh)
    const pitch = new THREE.Mesh(new THREE.PlaneGeometry(), new THREE.MeshBasicMaterial())
    scene.add(a.root, pitch)
    const original = a.mesh.material
    const restore = applyIds(scene, [{ entity: 2, root: a.root }])
    expect(pitch.visible).toBe(false)
    expect(edge.mesh.visible).toBe(false)
    expect(a.mesh.material).not.toBe(original)
    expect((scene.background as THREE.Color).getHex()).toBe(0)
    expect(scene.fog).toBeNull()
    restore()
    expect(pitch.visible).toBe(true)
    expect(edge.mesh.visible).toBe(true)
    expect(a.mesh.material).toBe(original)
    expect(scene.fog).not.toBeNull()
    expect((scene.background as THREE.Color).r).toBeCloseTo(0.5)
  })
})
