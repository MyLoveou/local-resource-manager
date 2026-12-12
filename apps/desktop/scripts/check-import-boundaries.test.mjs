import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { copyFileSync, mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'

/** 在 node_modules 下建一个最小 desktop 夹具，复制门禁脚本并返回运行器。 */
function makeFixture(context) {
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
    ...['views', 'components', 'ui', 'domain', 'infrastructure'].map((dir) => join(renderer, dir)),
  ]) {
    mkdirSync(directory, { recursive: true })
  }
  const checker = 'check-import-boundaries.mjs'
  copyFileSync(join(app, 'scripts', checker), join(scripts, checker))
  function run(args = []) {
    return spawnSync(process.execPath, [join(scripts, checker), ...args], {
      cwd: fixture,
      env: { ...process.env, IMPORT_BOUNDARY_BASE_SHA: '' },
      encoding: 'utf8',
    })
  }
  return { renderer, run }
}

test('checks relative and alias imports in Vue scripts while ignoring comments', (context) => {
  const { renderer, run } = makeFixture(context)
  const panel = join(renderer, 'ui', 'Panel.vue')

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

test('domain 不得依赖 infrastructure / application', (context) => {
  const { renderer, run } = makeFixture(context)
  writeFileSync(
    join(renderer, 'domain', 'rules.ts'),
    `import { putSettings } from '../infrastructure/http/prompts'\n`,
  )
  const failed = run()
  assert.equal(failed.status, 1)
  assert.match(failed.stderr, /\[domain 层\] @\/infrastructure\/http\/prompts/)

  writeFileSync(join(renderer, 'domain', 'rules.ts'), 'export const ok = 1\n')
  writeFileSync(
    join(renderer, 'domain', 'state.ts'),
    `import { useLibraryStore } from '@application/stores/library'\n`,
  )
  const failedApp = run()
  assert.equal(failedApp.status, 1)
  assert.match(failedApp.stderr, /\[domain 层\] @\/application\/stores\/library/)
})

test('infrastructure 不得依赖 application（含 stores）', (context) => {
  const { renderer, run } = makeFixture(context)
  writeFileSync(
    join(renderer, 'infrastructure', 'players.ts'),
    `import { useVideoPlayerStore } from '@/application/stores/videoPlayer'\nimport { notify } from '@/application/notify'\n`,
  )
  const failed = run()
  assert.equal(failed.status, 1)
  assert.match(failed.stderr, /\[infrastructure 层\] @\/application\/stores\/videoPlayer/)
  assert.match(failed.stderr, /\[infrastructure 层\] @\/application\/notify/)
})

test('domain / infrastructure 违规不能被写进基线', (context) => {
  const { renderer, run } = makeFixture(context)
  writeFileSync(
    join(renderer, 'domain', 'rules.ts'),
    `import { putSettings } from '@/infrastructure/http/prompts'\n`,
  )
  const failed = run(['--update-baseline'])
  assert.equal(failed.status, 1)
  assert.match(failed.stderr, /不能写入基线/)
})
