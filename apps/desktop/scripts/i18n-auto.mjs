import { globSync, readFileSync, writeFileSync } from 'node:fs'
import { extname, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { DecodingMode, EntityDecoder, htmlDecodeTree } from 'entities/decode'
import prettier from 'prettier'
import ts from 'typescript'
import { parse } from 'vue/compiler-sfc'
import { exclude, i18nPath, include } from '../i18n-auto.config.mjs'

const app = fileURLToPath(new URL('../', import.meta.url))
const read = (file) => readFileSync(resolve(app, file), 'utf8')
const parseTs = (code) => ts.createSourceFile('source.ts', code, ts.ScriptTarget.Latest, true)
const dictionary = parseTs(read(i18nPath)).statements.find(ts.isExportAssignment)?.expression
if (!dictionary || !ts.isObjectLiteralExpression(dictionary)) {
  throw new Error(`${i18nPath} 必须默认导出词条对象`)
}

const messages = new Map()
const keysByText = new Map()
for (const property of dictionary.properties) {
  if (
    !ts.isPropertyAssignment(property) ||
    !(ts.isIdentifier(property.name) || ts.isStringLiteral(property.name)) ||
    !ts.isStringLiteralLike(property.initializer)
  ) {
    throw new Error(`${i18nPath} 的词条必须是静态键和字符串`)
  }
  const key = property.name.text
  const message = property.initializer.text
  messages.set(key, message)
  const keys = keysByText.get(message) ?? []
  keys.push(key)
  keysByText.set(message, keys)
}

const hasChinese = /\p{Script=Han}/u
const sourceComment = /^\s*(\/\* i18n:[\s\S]*?\*\/)/
const textAttrs = new Set(['alt', 'aria-label', 'label', 'placeholder', 'title'])

function fromText(message, file) {
  const keys = keysByText.get(message)
  if (keys?.length === 1) return keys[0]
  const detail = keys ? `多个候选键（${keys.join('、')}），请在调用处指定键` : '请先添加中英词条'
  throw new Error(`${file} 中的「${message}」${detail}`)
}

function commentFor(key) {
  const text = messages
    .get(key)
    .replaceAll('*/', '*\\/')
    .replaceAll('}}', '}\\u007d')
    .replace(/<(\/script)/gi, '\\u003c$1')
    .replace(/[\n\r\t\u2028\u2029]/g, (char) => JSON.stringify(char).slice(1, -1))
  return `/* i18n: ${text} */`
}

const quoteKey = (key) => `'${key.replaceAll('\\', '\\\\').replaceAll("'", "\\'")}'`

// Vue 表达式 AST 使用解码后的偏移量，写回时要定位至原始 HTML。
function rawOffsets(raw, decoded, mode) {
  if (raw === decoded) return (offset) => offset
  const offsets = [0]
  let decodedText = ''
  let entity = ''
  const decoder = new EntityDecoder(htmlDecodeTree, (point) => {
    entity += String.fromCodePoint(point)
  })
  for (let index = 0; index < raw.length;) {
    entity = ''
    let consumed = 0
    if (raw[index] === '&') {
      decoder.startEntity(mode)
      consumed = decoder.write(raw, index + 1)
      if (consumed < 0) consumed = decoder.end()
    }
    if (!consumed) {
      consumed = 1
      entity = raw[index]
    }
    index += consumed
    decodedText += entity
    for (let unit = 0; unit < entity.length; unit++) offsets.push(index)
  }
  if (decodedText !== decoded) throw new Error(`无法定位模板表达式 ${raw}`)
  return (offset) => offsets[offset]
}

function translateNames(tree) {
  const names = new Set()
  const composers = new Set()
  for (const statement of tree.statements) {
    if (!ts.isImportDeclaration(statement) || !ts.isStringLiteral(statement.moduleSpecifier)) {
      continue
    }
    const source = statement.moduleSpecifier.text
    const bindings = statement.importClause?.namedBindings
    if (!bindings || !ts.isNamedImports(bindings)) continue
    for (const specifier of bindings.elements) {
      const imported = (specifier.propertyName ?? specifier.name).text
      if (source === 'vue-i18n' && imported === 'useI18n') composers.add(specifier.name.text)
      if (
        (source === '@/i18n' || /^\.{1,2}\/.*\bi18n(?:\.ts)?$/.test(source)) &&
        imported === 't'
      ) {
        names.add(specifier.name.text)
      }
    }
  }
  for (const statement of tree.statements.filter(ts.isVariableStatement)) {
    for (const binding of statement.declarationList.declarations) {
      const init = binding.initializer
      if (
        ts.isObjectBindingPattern(binding.name) &&
        init &&
        ts.isCallExpression(init) &&
        ts.isIdentifier(init.expression) &&
        composers.has(init.expression.text)
      ) {
        for (const element of binding.name.elements) {
          if (
            (element.propertyName ?? element.name).getText(tree) === 't' &&
            ts.isIdentifier(element.name)
          ) {
            names.add(element.name.text)
          }
        }
      }
    }
  }
  return names
}

function transform(source, file, convertTemplate) {
  const edits = []

  function visitCalls(tree, names, edit) {
    function visit(node) {
      if (ts.isStringLiteralLike(node)) {
        const parent = node.parent
        const isKey =
          ts.isCallExpression(parent) &&
          parent.arguments[0] === node &&
          ts.isIdentifier(parent.expression) &&
          names.has(parent.expression.text)
        const trailing = sourceComment.exec(tree.text.slice(node.end))
        if (isKey || trailing) {
          const key = isKey && hasChinese.test(node.text) ? fromText(node.text, file) : node.text
          if (!messages.has(key)) throw new Error(`${file} 中的翻译键 ${key} 未在 ${i18nPath} 定义`)
          if (key !== node.text) edit(node.getStart(tree), node.end, quoteKey(key))
          const comment = commentFor(key)
          if (!trailing) edit(node.end, node.end, ` ${comment}`)
          else if (trailing[1] !== comment) {
            const end = node.end + trailing[0].length
            edit(end - trailing[1].length, end, comment)
          }
        }
      }
      ts.forEachChild(node, visit)
    }
    visit(tree)
  }

  const add = (start, end, text) => edits.push({ start, end, text })
  const names = new Set(['$t'])
  function script(code, start) {
    const tree = parseTs(code)
    const scriptNames = translateNames(tree)
    for (const name of scriptNames) names.add(name)
    visitCalls(tree, scriptNames, (from, to, text) => add(start + from, start + to, text))
  }

  if (extname(file) === '.vue') {
    const { descriptor, errors } = parse(source, {
      filename: file,
      templateParseOptions: { expressionPlugins: ['typescript'] },
    })
    if (errors.length) throw new Error(`${file}: ${errors.map(String).join('\n')}`)
    for (const block of [descriptor.script, descriptor.scriptSetup]) {
      if (block) script(block.content, block.loc.start.offset)
    }

    const html = (text, quote) =>
      text
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll(quote ?? '\0', quote === '"' ? '&quot;' : '&apos;')

    function expression(exp, content, attribute = false) {
      if (!exp || !content) return
      const wrapped = parseTs(`(${content})`)
      const tree = wrapped.parseDiagnostics.length ? parseTs(content) : wrapped
      const prefix = tree === wrapped ? 1 : 0
      const start = exp.loc.start.offset
      const startInExpression = exp.content.lastIndexOf(content)
      const delimiter = source[start - 1]
      const quote = attribute && (delimiter === '"' || delimiter === "'") ? delimiter : undefined
      const offset = rawOffsets(
        exp.loc.source,
        exp.content,
        attribute ? DecodingMode.Attribute : DecodingMode.Legacy,
      )
      const editCount = edits.length
      visitCalls(tree, names, (from, to, text) => {
        add(
          start + offset(startInExpression + from - prefix),
          start + offset(startInExpression + to - prefix),
          html(text, attribute ? (quote ?? '"') : undefined),
        )
      })
      if (attribute && !quote && edits.length > editCount) {
        add(exp.loc.end.offset, exp.loc.end.offset, '"')
        add(start, start, '"')
      }
    }

    function templateCall(message, quote) {
      const key = fromText(message, file)
      return html(`$t(${quoteKey(key)} ${commentFor(key)})`, quote)
    }

    function template(node) {
      if (node.type === 1) {
        const propStart = node.loc.start.offset + node.tag.length + 1
        const propEnd = node.props.reduce(
          (end, prop) => Math.max(end, prop.loc.end.offset),
          propStart,
        )
        const tagEnd = source.indexOf('>', propEnd)
        const attrs = source.slice(propStart, tagEnd).replace(/"[^"]*"|'[^']*'/g, '')
        if (/\sv-pre(?=[\s/]|$)/.test(attrs)) return
      }
      if (node.type === 5) expression(node.content, node.content.content) // 插值
      if (convertTemplate && node.type === 2 && hasChinese.test(node.content)) {
        const raw = node.loc.source
        const start = node.loc.start.offset
        add(
          start + raw.length - raw.trimStart().length,
          start + raw.trimEnd().length,
          `{{ ${templateCall(node.content.trim())} }}`,
        )
      }
      for (const prop of node.props ?? []) {
        if (prop.type === 7) {
          // v-for 的循环变量和来源由 Vue 分开解析，保留原来的指令结构。
          const content =
            prop.name === 'for' ? prop.forParseResult?.source.content : prop.exp?.content
          expression(prop.exp, content, true)
        } else if (
          convertTemplate &&
          textAttrs.has(prop.name) &&
          hasChinese.test(prop.value?.content ?? '')
        ) {
          add(
            prop.loc.start.offset,
            prop.loc.end.offset,
            `:${prop.name}="${templateCall(prop.value.content, '"')}"`,
          )
        }
      }
      for (const child of node.children ?? []) template(child)
    }
    if (descriptor.template?.ast) template(descriptor.template.ast)
  } else {
    script(source, 0)
  }

  return edits
    .sort((a, b) => b.start - a.start || b.end - a.end)
    .reduce((code, edit) => code.slice(0, edit.start) + edit.text + code.slice(edit.end), source)
}

const args = process.argv.slice(2)
const check = args.includes('--check')
const convertExclusions = exclude.map((pattern) =>
  pattern.endsWith('/') ? `${pattern}**` : pattern,
)
const convertible = new Set(globSync(include, { cwd: app, exclude: convertExclusions }))
const selected = new Set(
  args.filter((arg) => arg !== '--check').map((arg) => relative(app, resolve(arg))),
)
for (const file of selected) {
  if (!convertible.has(file))
    throw new Error(`转换范围仅包含 ${include.join('、')} 内的组件：${file}`)
}

const files = globSync(['src/**/*.vue', 'src/**/*.ts'], {
  cwd: app,
  exclude: ['src/locales/**', '**/*.d.ts'],
})
const updates = []
for (const file of files) {
  const original = read(file)
  const updated = transform(original, file, selected.has(file))
  if (updated === original) continue
  const filepath = resolve(app, file)
  const config = await prettier.resolveConfig(filepath)
  const formatted = await prettier.format(updated, { ...config, filepath })
  if (formatted !== original) updates.push({ filepath, formatted })
}

if (check && updates.length) {
  console.error(`[i18n-auto] ${updates.length} 个文件需要同步，运行 pnpm i18n:auto`)
  for (const { filepath } of updates) console.error(`  ${relative(app, filepath)}`)
  process.exitCode = 1
} else {
  for (const { filepath, formatted } of updates) writeFileSync(filepath, formatted, 'utf8')
  console.log(
    `[i18n-auto] ${updates.length ? `已更新 ${updates.length} 个文件` : '原文注释已同步'}`,
  )
}
