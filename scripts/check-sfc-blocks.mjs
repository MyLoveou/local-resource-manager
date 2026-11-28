#!/usr/bin/env node
/**
 * SFC 块检查（门禁）。
 *
 * Vue 编译器会**静默忽略** <template>/<script>/<style> 之外的文本：把 CSS 落在
 * </script> 与 <style> 之间时，构建不报错、样式却不生效。这类 bug 表现为
 * 「某个 class 明明写了却没生效」（例如季封面按原图尺寸铺满页面）。
 *
 * 只检查块外是否有可见文本，不解析 CSS 本身。
 */
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(fileURLToPath(new URL('..', import.meta.url)))
const SRC = join(ROOT, 'apps/desktop/src')
const BLOCK_TAG = /<(\/?)(template|script|style)\b[^>]*>/g

function vueFiles(dir) {
  const out = []
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry)
    if (statSync(path).isDirectory()) out.push(...vueFiles(path))
    else if (entry.endsWith('.vue')) out.push(path)
  }
  return out
}

function lineOf(text, index) {
  return text.slice(0, index).split('\n').length
}

/** 块外允许注释（顶层注释不参与渲染），其它可见文本都算问题。 */
function visibleText(raw) {
  return raw.replace(/<!--[\s\S]*?-->/g, '').trim()
}

function issuesOf(file) {
  const text = readFileSync(file, 'utf-8')
  const issues = []
  let open = null
  let depth = 0
  let lastEnd = 0
  let match
  BLOCK_TAG.lastIndex = 0
  while ((match = BLOCK_TAG.exec(text))) {
    const closing = match[1] === '/'
    const kind = match[2]
    if (open === null) {
      const gap = visibleText(text.slice(lastEnd, match.index))
      if (gap) {
        issues.push({ line: lineOf(text, lastEnd), sample: gap.split('\n')[0] })
      }
      if (closing) {
        issues.push({ line: lineOf(text, match.index), sample: `多余的 ${match[0]}` })
        continue
      }
      open = kind
      depth = 1
      lastEnd = BLOCK_TAG.lastIndex
      continue
    }
    if (!closing) {
      depth += 1
    } else {
      depth -= 1
      if (depth === 0) {
        open = null
        lastEnd = BLOCK_TAG.lastIndex
      }
    }
  }
  const tail = visibleText(text.slice(lastEnd))
  if (tail) {
    issues.push({ line: lineOf(text, lastEnd), sample: tail.split('\n')[0] })
  }
  if (open !== null) {
    issues.push({ line: lineOf(text, lastEnd), sample: `<${open}> 没有闭合` })
  }
  return issues
}

const failures = []
for (const file of vueFiles(SRC)) {
  const issues = issuesOf(file)
  if (!issues.length) continue
  failures.push({ file, issues })
}

if (failures.length) {
  console.error('[sfc-blocks] FAIL：以下文本落在 SFC 块外，会被 Vue 编译器静默忽略')
  for (const { file, issues } of failures) {
    for (const issue of issues) {
      console.error(`  - ${relative(ROOT, file)}:${issue.line}  ${issue.sample}`)
    }
  }
  process.exit(1)
}

console.log('[sfc-blocks] OK：所有 .vue 的块外只有空白')
