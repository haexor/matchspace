import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

type Tree = { [key: string]: string | Tree }

const load = (file: string): Tree => JSON.parse(readFileSync(new URL(file, import.meta.url), 'utf8'))

function flatten(tree: Tree, prefix = ''): Record<string, string> {
  return Object.entries(tree).reduce<Record<string, string>>((flat, [key, value]) => (
    typeof value === 'string' ? { ...flat, [prefix + key]: value } : { ...flat, ...flatten(value, `${prefix}${key}.`) }
  ), {})
}

const de = flatten(load('./de.json'))
const en = flatten(load('./en.json'))
const placeholders = (message: string) => [...message.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()

function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const path = join(dir, e.name)
    if (e.isDirectory()) return sources(path)
    return /\.(vue|ts)$/.test(e.name) && !/\.test\.ts$/.test(e.name) ? [path] : []
  })
}

describe('message catalogue', () => {
  it('has the same keys in German and English', () => {
    expect(Object.keys(en).sort()).toEqual(Object.keys(de).sort())
  })

  it('has the same placeholders in both languages', () => {
    const differing = Object.keys(de).filter((key) => JSON.stringify(placeholders(de[key])) !== JSON.stringify(placeholders(en[key])))
    expect(differing).toEqual([])
  })

  it('has no empty message and no markup (formatted texts use <i18n-t> slots)', () => {
    for (const messages of [de, en]) {
      expect(Object.entries(messages).filter(([, text]) => text.trim() === '' || /<[a-z]/i.test(text))).toEqual([])
    }
  })

  it('has a message for every scene error code and loader warning', () => {
    const keys = [
      ...['notFound', 'truncated', 'tooFar', 'ballJumps'].map((code) => `scene.error.${code}`),
      ...['modelMissing', 'looksMissing', 'kitMissing', 'backPatchMissing', 'poseChunk'].map((code) => `scene.warning.${code}`),
    ]
    expect(keys.filter((key) => !(key in de))).toEqual([])
  })

  it('has every key the app code names literally in t(), te() or keypath', () => {
    const app = new URL('../../app', import.meta.url).pathname
    const used = sources(app).flatMap((file) => [...readFileSync(file, 'utf8').matchAll(/\b(?:t|te|keypath=)\(?\s*['"]([A-Za-z][\w.-]*\.[\w.-]+)['"]/g)].map((m) => m[1]))
    expect(used.filter((key) => !(key in de))).toEqual([])
  })
})
