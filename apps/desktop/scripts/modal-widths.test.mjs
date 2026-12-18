import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join, relative } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { parse } from 'vue/compiler-sfc'

const renderer = fileURLToPath(new URL('../src/renderer/src/', import.meta.url))
const styles = join(renderer, 'ui', 'styles')

function vueFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = join(dir, entry.name)
    return entry.isDirectory() ? vueFiles(full) : entry.name.endsWith('.vue') ? [full] : []
  })
}

function collectModals(node, file, found) {
  if (!node || typeof node !== 'object') return
  if (node.type === 1 && node.tag === 'n-modal') found.push({ node, file })
  for (const child of node.children ?? []) collectModals(child, file, found)
  for (const branch of node.branches ?? []) collectModals(branch, file, found)
}

/** M-07：弹窗宽度只能来自 480 / 640 / 800 三档，不在模板里另写宽度。 */
test('every n-modal takes its width from the three dialog tiers', () => {
  const modals = []
  for (const file of vueFiles(renderer)) {
    const source = readFileSync(file, 'utf8')
    if (!source.includes('<n-modal')) continue
    const { descriptor, errors } = parse(source, { filename: file })
    assert.deepEqual(errors, [], `${relative(renderer, file)} 模板应可解析`)
    collectModals(descriptor.template?.ast, file, modals)
  }

  assert.ok(modals.length > 0, '至少应扫描到一个 n-modal')
  for (const { node, file } of modals) {
    const where = relative(renderer, file).replaceAll('\\', '/')
    let className = ''
    for (const prop of node.props) {
      if (prop.type === 6) {
        if (prop.name === 'class') className = prop.value?.content ?? ''
        if (prop.name === 'style') {
          assert.doesNotMatch(
            prop.value?.content ?? '',
            /width/i,
            `${where} 不要在 n-modal 上另写宽度`,
          )
        }
        assert.notEqual(prop.name, 'width', `${where} 不要用 width 属性给 n-modal 设宽`)
        continue
      }
      if (prop.type === 7 && prop.name === 'bind' && prop.arg?.content === 'style') {
        assert.doesNotMatch(
          prop.exp?.content ?? '',
          /width/i,
          `${where} 不要在 n-modal 的 :style 上另写宽度`,
        )
      }
      if (prop.type === 7 && prop.name === 'bind' && prop.arg?.content === 'width') {
        assert.fail(`${where} 不要用 :width 给 n-modal 设宽`)
      }
    }
    const tiers = className.match(/\bsm-dialog--(?:sm|md|lg)\b/g) ?? []
    assert.equal(tiers.length, 1, `${where} 的 n-modal 必须且只能有一个 sm-dialog--sm/md/lg`)
  }
})

test('dialog width tokens and classes stay in sync', () => {
  const tokens = readFileSync(join(styles, 'tokens.css'), 'utf8')
  const css = readFileSync(join(styles, 'components.css'), 'utf8')
  for (const [tier, px] of [
    ['sm', 480],
    ['md', 640],
    ['lg', 800],
  ]) {
    assert.match(tokens, new RegExp(`--sm-dialog-width-${tier}:\\s*${px}px;`))
    assert.match(
      css,
      new RegExp(`\\.n-modal\\.sm-dialog--${tier}\\s*\\{[^}]*var\\(--sm-dialog-width-${tier}\\)`),
    )
  }
})
