import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitest/config'

const app = fileURLToPath(new URL('./app', import.meta.url))

export default defineConfig({
  // the tests import like the app does, through the Nuxt alias
  resolve: { alias: { '~': app } },
  test: {
    environment: 'node',
    include: ['app/**/*.test.ts', 'i18n/**/*.test.ts'],
  },
})
