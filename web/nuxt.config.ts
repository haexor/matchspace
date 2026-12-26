import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import { THEME_HEAD_SCRIPT } from './app/lib/theme'

const local = (path: string) => fileURLToPath(new URL(path, import.meta.url))

export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  extends: ['@haex-space/ui'],
  modules: ['@nuxt/eslint', '@nuxtjs/i18n'],
  ssr: false,
  devtools: { enabled: false },
  devServer: { host: '127.0.0.1', port: 8765 }, // the documented viewer links keep working (IPv4: localhost may resolve to ::1)
  css: ['~/assets/css/main.css'],
  build: { transpile: ['reka-ui'] },
  // the theme class on <html> comes from the stored choice before the first paint (light or dark, DESIGN.md section 1)
  app: { head: { script: [{ innerHTML: THEME_HEAD_SCRIPT }] } },
  experimental: { appManifest: false }, // no /_nuxt/builds/* requests
  // the scene data (gigabytes) and models are served next to the app, never scanned or copied into the build
  ignore: ['data/**', 'models/**'],
  nitro: {
    prerender: { routes: ['/player', '/play', '/photoreal', '/squad', '/compare', '/review', '/fidelity'] },
    hooks: {
      // With ssr: false Nuxt prerenders both '/' and its SPA shell '/index.html'; both write .output/public/index.html at the same
      // time, and the shorter text then ends in the rest of the longer one (a second, partial page after </html>). Only the shell.
      'prerender:routes'(routes) {
        routes.delete('/')
      },
    },
  },
  vite: {
    plugins: [tailwindcss()],
    server: { watch: { ignored: ['**/web/data/**', '**/web/models/**'] } },
    // one instance of three for the addons, which import it too
    optimizeDeps: {
      include: [
        'three',
        'three/addons/controls/OrbitControls.js',
        'three/addons/loaders/GLTFLoader.js',
        'three/addons/utils/SkeletonUtils.js',
      ],
    },
  },
  $development: {
    nitro: {
      publicAssets: [
        { dir: local('./data'), baseURL: '/data', maxAge: 0 },
        { dir: local('./models'), baseURL: '/models', maxAge: 0 },
      ],
    },
  },
  i18n: {
    strategy: 'no_prefix',
    defaultLocale: 'de',
    types: 'composition',
    detectBrowserLanguage: { useCookie: false }, // the review page sets no cookies
    locales: [
      { code: 'de', language: 'de-DE', file: 'de.json', isCatchallLocale: true },
      { code: 'en', language: 'en-US', file: 'en.json' },
    ],
  },
  typescript: {
    strict: true,
    // with the option on, every Int16Array read in the track maths becomes `number | undefined`
    tsConfig: { compilerOptions: { noUncheckedIndexedAccess: false } },
  },
})
