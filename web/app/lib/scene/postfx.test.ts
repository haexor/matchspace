import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js'
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js'
import { DEFAULT_POSTFX, limitAoToSolids, occludes, passPlan, postfxOptions, untoned } from './postfx'

describe('postfxOptions', () => {
  it('is null for fx=0 (the renderer draws directly)', () => {
    expect(postfxOptions(false)).toBeNull()
  })

  it('takes the defaults for fx=1 and keeps overrides in range', () => {
    expect(postfxOptions(true)).toEqual(DEFAULT_POSTFX)
    const o = postfxOptions(true, { aoScale: 0.1, aoIntensity: 2, msaa: 3.6 })!
    expect([o.aoScale, o.aoIntensity, o.msaa]).toEqual([0.25, 1, 4])
  })
})

describe('passPlan', () => {
  it('renders, shades, maps tones and smooths edges in this order', () => {
    expect(passPlan(DEFAULT_POSTFX)).toEqual(['render', 'ao', 'output', 'grade', 'smaa'])
  })

  it('leaves out what is switched off', () => {
    expect(passPlan({ ...DEFAULT_POSTFX, ao: false, smaa: false })).toEqual(['render', 'output', 'grade'])
  })
})

describe('occludes', () => {
  it('counts solid meshes only', () => {
    expect(occludes({ isMesh: true, material: { transparent: false, alphaTest: 0 } })).toBe(true)
    expect(occludes({ isMesh: true, material: { alphaTest: 0.5 } })).toBe(false)          // hair cards
    expect(occludes({ isMesh: true, material: { transparent: true } })).toBe(false)
    expect(occludes({ isMesh: true, isSprite: true, material: {} })).toBe(false)          // number labels
    expect(occludes({ isMesh: true, material: [{}, { alphaTest: 0.3 }] })).toBe(false)
    expect(occludes({ material: {} })).toBe(false)                                           // groups
  })
})

describe('untoned', () => {
  /** The low part of three's neutral tone mapping (NeutralToneMapping in tonemapping_pars_fragment): offset from the smallest channel. */
  const neutral = (rgb: number[]) => {
    const x = Math.min(...rgb)
    const offset = x < 0.08 ? x - 6.25 * x * x : 0.04
    return rgb.map((c) => c - offset)
  }

  it('gives back the background colour after the tone mapping', () => {
    for (const rgb of [[0, 0, 0], [0.01, 0.013, 0.02], [0.03, 0.05, 0.2], [0.1, 0.2, 0.3], [0.5, 0.5, 0.5]] as Array<[number, number, number]>) {
      neutral(untoned(rgb)).forEach((c, i) => expect(c).toBeCloseTo(rgb[i]!, 6))
    }
  })

  it('divides by the exposure', () => {
    expect(untoned([0.1, 0.1, 0.1], 2)[0]).toBeCloseTo(0.07)
  })
})

describe('limitAoToSolids', () => {
  function sceneWith() {
    const scene = new THREE.Scene()
    const group = new THREE.Group()
    const solid = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial())
    const hair = new THREE.Mesh(new THREE.PlaneGeometry(), new THREE.MeshStandardMaterial({ alphaTest: 0.5 }))
    const label = new THREE.Sprite(new THREE.SpriteMaterial())
    const line = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial())
    const hidden = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial({ transparent: true }))
    hidden.visible = false
    group.add(solid, hair, label, line, hidden)
    scene.add(group)
    return { scene, group, solid, hair, label, line, hidden }
  }
  const pass = (scene: THREE.Scene) => new GTAOPass(scene, new THREE.PerspectiveCamera(), 64, 64)

  it('hides what does not occlude while the pass draws its normals, and shows it again afterwards', () => {
    const { scene, group, solid, hair, label, line, hidden } = sceneWith()
    const ao = pass(scene)
    limitAoToSolids(ao, scene)
    const internals = ao as unknown as { _overrideVisibility: () => void, _restoreVisibility: () => void }
    internals._overrideVisibility()
    expect([group.visible, solid.visible, hair.visible, label.visible, line.visible]).toEqual([true, true, false, false, false])
    internals._restoreVisibility()
    expect([group.visible, solid.visible, hair.visible, label.visible, line.visible, hidden.visible]).toEqual([true, true, true, true, true, false])
  })

  it('refuses a pass without the members it hooks into (a three.js update must be looked at)', () => {
    const scene = new THREE.Scene()
    expect(() => limitAoToSolids({} as GTAOPass, scene)).toThrow(/changed/)
  })
})

describe('SMAAPass', () => {
  it('is built without arguments (it sizes itself in setSize)', () => {
    expect(SMAAPass.length).toBe(0)
  })
})
