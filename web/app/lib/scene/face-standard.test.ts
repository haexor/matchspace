import { describe, expect, it } from 'vitest'
import { setStandardFace } from './face'
import { createLooks } from './looks'

// 019 T062/T064: standard faces (morph targets of the template body) and the face layer.
describe('setStandardFace', () => {
  it('sets the named face to full weight and the other faces to zero, other morphs untouched', () => {
    const mesh = { morphTargetDictionary: { face_oval: 0, face_round: 1, breath: 2 }, morphTargetInfluences: [1, 0.5, 0.3] }
    expect(setStandardFace(mesh, 'round')).toBe(true)
    expect(mesh.morphTargetInfluences).toEqual([0, 1, 0.3])
  })

  it('leaves a figure without standard faces alone', () => {
    expect(setStandardFace({}, 'oval')).toBe(false)
    expect(setStandardFace({ morphTargetDictionary: { face_oval: 0 }, morphTargetInfluences: [0] }, 'long')).toBe(false)
  })
})

function looksWith(faceStandard: Record<string, unknown>, face: 'ai' | 'video') {
  const meta = { teams: {}, looks: { face: { 'own-6': { file: 'faces/own-6.png', rect: [0, 0, 1, 1] } }, faceStandard } }
  return createLooks(meta, '/data/x/', () => {}, { face })
}

describe('standardFaceOf', () => {
  const own6 = { id: 'own-6', kind: 'player', team: 'own' }
  it('shows the standard face where the video holds too little, the image-AI face otherwise', () => {
    expect(looksWith({ 'own-6': { face: 'oval', use: true } }, 'ai').standardFaceOf(own6)).toBe('oval')
    expect(looksWith({ 'own-6': { face: 'oval', use: false } }, 'ai').standardFaceOf(own6)).toBeNull()
  })

  it('face=video shows every standard face', () => {
    expect(looksWith({ 'own-6': { face: 'square', use: false } }, 'video').standardFaceOf(own6)).toBe('square')
    expect(looksWith({}, 'video').standardFaceOf(own6)).toBeNull()       // not chosen yet: the template face
  })
})
