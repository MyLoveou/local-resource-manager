import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { copyFileSync, mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'

test('checks relative and alias imports in Vue scripts while ignoring comments', (context) => {
  const app = fileURLToPath(new URL('../', import.meta.url))
  const dependencies = realpathSync(join(app, 'node_modules'))
  const fixture = mkdtempSync(join(dependencies, '.boundaries-test-'))
  context.after(() => {
    const target = realpathSync(fixture)
    assert.equal(dirname(target), dependencies)
    rmSync(target, { recursive: true })
  })

  const desktop = join(fixture, 'apps', 'desktop')
  const renderer = join(desktop, 'src', 'renderer', 'src')
  const scripts = join(desktop, 'scripts')
  for (const directory of [
    scripts,
    ...['views', 'components', 'ui'].map((dir) => join(renderer, dir)),
  ]) {
    mkdirSync(directory, { recursive: true })
  }
  const checker = 'check-import-boundaries.mjs'
  copyFileSync(join(app, 'scripts', checker), join(scripts, checker))
  const panel = join(renderer, 'ui', 'Panel.vue')
  function run() {
    return spawnSync(process.execPath, [join(scripts, checker)], {
      cwd: fixture,
      env: { ...process.env, IMPORT_BOUNDARY_BASE_SHA: '' },
      encoding: 'utf8',
    })
  }

  writeFileSync(panel, `<script setup lang="ts">\n// import '@/infrastructure/http'\n</script>`)
  assert.equal(run().status, 0)
  writeFileSync(
    panel,
    `<script setup lang="ts">
import { fetchRows } from '../infrastructure/http'
import { store } from '@application/stores/library'
</script>`,
  )
  const failed = run()
  assert.equal(failed.status, 1)
  assert.match(failed.stderr, /@\/infrastructure\/http/)
  assert.match(failed.stderr, /@\/application\/stores\/library/)
})
