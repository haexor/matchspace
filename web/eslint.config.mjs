// @ts-check
import withNuxt from './.nuxt/eslint.config.mjs'

export default withNuxt(
  { ignores: ['data/**', 'models/**', '.output/**', 'dist/**'] },
  // Time-limited exception (spec 016, FR-008): the moved scene modules keep their code except for import specifiers
  // until they are typed in the follow-up; rules about the code style of that code are off for them.
  { files: ['app/lib/scene/*.js'], rules: { 'no-unused-vars': 'off' } },
  // The previous viewer scripts are replaced page by page and are not linted.
  { ignores: ['*.js', 'review/**'] },
)
