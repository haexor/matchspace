// The viewer is taken by other applications as this folder alone (package.json), so nothing it reaches may lie outside of it.
import { existsSync, readFileSync, statSync } from 'node:fs'
import { dirname, join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

const root = dirname(fileURLToPath(import.meta.url))

function resolve(from: string, spec: string): string | null {
  const path = join(dirname(from), spec)
  return ['', '.ts', '.js'].map((ending) => path + ending).find((file) => existsSync(file) && statSync(file).isFile()) ?? null
}

describe('the viewer package', () => {
  it('reaches only its own folder and three', () => {
    const seen = new Set<string>()
    const outside: string[] = []
    const visit = (file: string) => {
      if (seen.has(file)) return
      seen.add(file)
      for (const [, spec] of readFileSync(file, 'utf8').matchAll(/(?:from\s+|import\(|new URL\()\s*'([^']+)'/g)) {
        if (spec === 'three' || spec!.startsWith('three/')) continue
        const found = spec!.startsWith('.') ? resolve(file, spec!) : null
        if (!found || relative(root, found).startsWith('..')) outside.push(`${relative(root, file)}: ${spec}`)
        else visit(found)
      }
    }
    visit(join(root, 'viewer.ts'))
    expect(outside).toEqual([])
    expect(seen.size).toBeGreaterThan(20)
  })
})
