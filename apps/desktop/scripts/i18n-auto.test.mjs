import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { compileTemplate, parse } from 'vue/compiler-sfc'

test('converts source text and synchronizes comments without disturbing Vue syntax', (context) => {
  const app = fileURLToPath(new URL('../', import.meta.url))
  const dependencies = realpathSync(join(app, 'node_modules'))
  const fixture = mkdtempSync(join(dependencies, '.i18n-auto-test-'))
  context.after(() => {
    const target = realpathSync(fixture)
    assert.equal(dirname(target), dependencies)
    rmSync(target, { recursive: true })
  })

  const vue = 'src/renderer/src/Case.vue'
  const ts = 'src/main/task.ts'
  const english = "export default { save: 'Save', special: 'Special', item: 'Item' }\n"
  const special = `原文 "双引号" '单引号' & < */ }}\n下一行 {value}`
  const read = (name) => readFileSync(join(fixture, name), 'utf8')
  function write(name, data) {
    const target = join(fixture, name)
    mkdirSync(dirname(target), { recursive: true })
    writeFileSync(target, data, 'utf8')
  }
  function run(...args) {
    return spawnSync(process.execPath, ['scripts/i18n-auto.mjs', ...args], {
      cwd: fixture,
      encoding: 'utf8',
    })
  }

  for (const file of ['scripts/i18n-auto.mjs', 'i18n-auto.config.mjs']) {
    write(file, readFileSync(join(app, file)))
  }
  write(
    'src/locales/zh-CN.ts',
    `export default { save: '保存', special: ${JSON.stringify(special)}, item: '项目' }`,
  )
  write('src/locales/en.ts', english)
  write(
    ts,
    `import { t as tr } from './i18n'
const table = { label: 'save' /* i18n: 过期 */ }
export const messages = [tr('保存'), tr('special', { value: 1 }), 'tr(\\'save\\')', table]
`,
  )
  write(
    vue,
    `<template>
  <div v-pre title="无需词条"><span>保持原样</span></div>
  <button title="保存">保存</button>
  <p :title='&quot;前缀&quot; + t("special", { value: 1 })' v-for='(item, i) in items.filter(() => t("special", { value: 1 }))'>
    {{ i }} {{ t('special', { value: i }) }} {{ t('项目') }}
  </p>
</template>
<script setup lang="ts">
import { useI18n as useTranslator } from 'vue-i18n'
const { t } = useTranslator()
const items = [1, 2]
</script>
`,
  )

  const preview = run('--check', vue)
  assert.equal(preview.status, 1, preview.stderr)
  assert.match(preview.stderr, /需要同步/)
  assert.match(read(vue), /title="保存">保存/)

  const converted = run(vue)
  assert.equal(converted.status, 0, converted.stderr)
  const updated = read(vue)
  assert.match(updated, /\$t\('save' \/\* i18n: 保存 \*\//)
  assert.match(updated, /v-pre title="无需词条"/)
  assert.match(updated, /t\('item' \/\* i18n: 项目 \*\//)
  assert.match(updated, /&amp;/)
  assert.match(updated, /v-for="\(item, i\) in/)
  assert.match(read(ts), /tr\('save' \/\* i18n: 保存 \*\//)
  assert.match(read(ts), /label: 'save' \/\* i18n: 保存 \*\//)
  assert.equal(read('src/locales/en.ts'), english)

  const { descriptor, errors } = parse(updated)
  assert.deepEqual(errors, [])
  const compiled = compileTemplate({
    source: descriptor.template.content,
    filename: vue,
    id: 'case',
  })
  assert.deepEqual(compiled.errors, [])
  assert.equal(run('--check', vue).status, 0)

  const rejected = run(ts)
  assert.equal(rejected.status, 1)
  assert.match(rejected.stderr, /转换范围/)

  const invalid = `${read(ts)}\ntr('missingKey')\n`
  write(ts, invalid)
  const missing = run(vue)
  assert.equal(missing.status, 1)
  assert.match(missing.stderr, /missingKey 未在/)
  assert.equal(read(ts), invalid)
  assert.equal(read(vue), updated)
})
