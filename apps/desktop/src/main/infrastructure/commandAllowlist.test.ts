/**
 * `shell:runCommand` 白名单的单元测试。
 *
 * 关注点：产品里真实存在的调用形状（`mpv {path}`、`<程序> --flag {path}`）必须
 * 通过；任何「换个 exe / 加脚本参数」的形态必须被拒——这是渲染层拿到任意命令
 * 执行能力的唯一入口。
 */
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { resolve } from 'node:path'
import { tmpdir } from 'node:os'
import { allowedCommands, parseCommandTemplate } from './commandAllowlist.ts'

function expectProblem(template: unknown, problem: string): void {
  const parsed = parseCommandTemplate(template)
  assert.equal(parsed.ok, false)
  if (!parsed.ok) assert.equal(parsed.problem, problem)
}

describe('parseCommandTemplate', () => {
  it('accepts the documented default shape', () => {
    const parsed = parseCommandTemplate('mpv {path}')
    assert.equal(parsed.ok, true)
    if (parsed.ok) {
      assert.equal(parsed.command.exe, 'mpv')
      assert.deepEqual(parsed.command.argTokens, ['{path}'])
    }
  })

  it('accepts a player with safe switches', () => {
    const parsed = parseCommandTemplate('vlc --fullscreen --no-video-title-show {path}')
    assert.equal(parsed.ok, true)
    if (parsed.ok)
      assert.deepEqual(parsed.command.argTokens, [
        '--fullscreen',
        '--no-video-title-show',
        '{path}',
      ])
  })

  it('accepts an absolute allowlisted exe path with .exe suffix', () => {
    const abs = resolve('build', 'tools', 'mpv.exe')
    assert.equal(parseCommandTemplate(`${abs} {path}`).ok, true)
  })

  it('accepts a quoted exe path that contains spaces, keeping it as one segment', () => {
    const parsed = parseCommandTemplate('"C:\\Program Files\\mpv\\mpv.exe" --play {path}')
    assert.equal(parsed.ok, true)
    if (parsed.ok) {
      assert.equal(parsed.command.exe, 'C:\\Program Files\\mpv\\mpv.exe')
      assert.deepEqual(parsed.command.argTokens, ['--play', '{path}'])
    }
  })

  it('accepts a quoted bare program name', () => {
    const parsed = parseCommandTemplate('"mpv" {path}')
    assert.equal(parsed.ok, true)
    if (parsed.ok) assert.equal(parsed.command.exe, 'mpv')
  })

  it('rejects an unquoted space-containing path with an actionable problem code', () => {
    const parsed = parseCommandTemplate('C:\\Program Files\\mpv\\mpv.exe --play {path}')
    assert.equal(parsed.ok, false)
    // 不能落成 notAllowed：用户会以为程序不在白名单，实际只是路径没加引号。
    if (!parsed.ok) assert.equal(parsed.problem, 'pathHasSpaces')
  })

  it('rejects an unclosed quote with an actionable problem code', () => {
    const parsed = parseCommandTemplate('"C:\\Program Files\\mpv\\mpv.exe --play {path}')
    assert.equal(parsed.ok, false)
    if (!parsed.ok) assert.equal(parsed.problem, 'quoteUnclosed')
  })

  it('keeps the allowlist tight for quoted paths', () => {
    assert.equal(parseCommandTemplate('"C:\\Program Files\\7-Zip\\7z.exe" {path}').ok, false)
  })

  it('explains the space-in-path case with a quoting example instead of "not allowed"', async () => {
    const { default: zhCN } = await import('../../locales/zh-CN.ts')
    const message = zhCN.commandPathHasSpaces
    assert.ok(message.includes('引号'), message)
    assert.ok(message.includes('.exe'), message)
    // 不能让用户误以为程序不在白名单。
    assert.equal(message.includes('不在允许列表'), false, message)
  })

  it('explains the unclosed-quote case with a matching example', async () => {
    const { default: zhCN } = await import('../../locales/zh-CN.ts')
    const message = zhCN.commandQuoteUnclosed
    assert.ok(message.includes('引号'), message)
    assert.ok(message.includes('成对'), message)
    assert.equal(message.includes('不在允许列表'), false, message)
  })

  it('rejects an unquoted space-containing absolute path with a quoting hint', () => {
    // 改前这里报「不在允许列表」，用户会以为程序不被支持；现在明确提示缺引号。
    expectProblem('C:\\Program Files\\DAUM\\PotPlayer\\PotPlayerMini64.exe {path}', 'pathHasSpaces')
  })

  it('accepts exe names case-insensitively (与 Windows 语义一致)', () => {
    assert.equal(parseCommandTemplate('MPV.EXE {path}').ok, true)
  })

  it('rejects interpreters and unknown executables', () => {
    expectProblem('cmd.exe /c calc {path}', 'notAllowed')
    expectProblem('C:\\Windows\\System32\\cmd.exe /c {path}', 'notAllowed')
    expectProblem('powershell.exe -Command {path}', 'notAllowed')
    expectProblem('mshta.exe {path}', 'notAllowed')
    expectProblem('C:\\Users\\me\\AppData\\Local\\Temp\\payload.exe {path}', 'notAllowed')
    expectProblem('C:\\Program Files\\VLC\\not-in-table.exe {path}', 'pathHasSpaces')
  })

  it('rejects relative exe paths (可借工作目录指向任意位置)', () => {
    expectProblem('.\\evil.exe {path}', 'notAllowed')
    expectProblem('tools\\evil.exe {path}', 'notAllowed')
  })

  it('rejects allowlisted name with a non-exe extension', () => {
    expectProblem('C:\\Tools\\mpv.bat {path}', 'notAllowed')
    expectProblem('C:\\Tools\\mpv.cmd {path}', 'notAllowed')
  })

  it('rejects UNC paths and parent-directory segments', () => {
    expectProblem('\\\\server\\share\\mpv.exe {path}', 'notAllowed')
    expectProblem('..\\mpv\\mpv.exe {path}', 'notAllowed')
    expectProblem('C:\\Tools\\..\\mpv.exe {path}', 'notAllowed')
  })

  it('rejects programs staged under the temp directory', () => {
    const staged = resolve(tmpdir(), 'mpv.exe')
    expectProblem(`${staged} {path}`, 'notAllowed')
  })

  it('rejects script-loading arguments', () => {
    expectProblem('mpv --script=evil.lua {path}', 'badArgument')
    expectProblem('mpv --scripts=evil.lua {path}', 'badArgument')
    expectProblem('mpv --input-conf=evil.conf {path}', 'badArgument')
    expectProblem('vlc --sout=#transcode {path}', 'badArgument')
  })

  it('accepts a quoted program segment and still rejects shell-ish tokens', () => {
    assert.equal(parseCommandTemplate('"C:\\Program Files\\mpv\\mpv.exe" {path}').ok, true)
    expectProblem('mpv {path} && calc', 'badArgument')
    expectProblem('mpv --fs;calc {path}', 'badArgument')
    expectProblem('"mpv"x {path}', 'badArgument')
  })

  it('rejects empty and placeholder-less templates', () => {
    expectProblem('', 'empty')
    expectProblem('   ', 'empty')
    expectProblem(null, 'empty')
    expectProblem('mpv --fs', 'missingPlaceholder')
  })

  it('rejects oversized templates', () => {
    expectProblem(`mpv ${'--flag '.repeat(40)}{path}`, 'tooLong')
    expectProblem(`mpv --${'a'.repeat(600)} {path}`, 'tooLong')
  })

  it('strips the outer quotes of a quoted placeholder token', () => {
    // 旧实现会把 `"C:\media\a b.mkv"` 连引号一起交给播放器（t40 残留）。
    const parsed = parseCommandTemplate('mpv --play "{path}"')
    assert.equal(parsed.ok, true)
    if (parsed.ok) assert.deepEqual(parsed.command.argTokens, ['--play', '{path}'])
  })

  it('keeps a quoted placeholder as one argv element after replacement', () => {
    const parsed = parseCommandTemplate('mpv --play "{path}"')
    assert.equal(parsed.ok, true)
    if (!parsed.ok) return
    const target = 'C:\\a b.mkv'
    // 与 shellOpen.runCommand 的替换表达式保持一致（split/join，非正则）。
    const args = parsed.command.argTokens.map((token) => token.split('{path}').join(target))
    assert.deepEqual(args, ['--play', 'C:\\a b.mkv'])
    assert.equal(args[1].includes('"'), false)
  })

  it('strips outer quotes from a quoted static argument too', () => {
    const parsed = parseCommandTemplate('mpv "--play" {path}')
    assert.equal(parsed.ok, true)
    if (parsed.ok) assert.deepEqual(parsed.command.argTokens, ['--play', '{path}'])
  })

  it('rejects an unclosed quote in the argument section', () => {
    expectProblem('mpv --play "{path}', 'quoteUnclosed')
  })

  it('rejects a placeholder glued to other characters', () => {
    expectProblem('mpv {path}x', 'badArgument')
  })

  it('keeps the unquoted space-in-path hint unchanged', () => {
    // 加引号能跑通，不加仍提示缺引号（t40 的 pathHasSpaces 不受本次剥离影响）。
    assert.equal(parseCommandTemplate('"C:\\Program Files\\mpv\\mpv.exe" --play {path}').ok, true)
    expectProblem('C:\\Program Files\\mpv\\mpv.exe --play {path}', 'pathHasSpaces')
  })

  it('exposes the allowlist for diagnostics', () => {
    const names = allowedCommands()
    assert.ok(names.includes('mpv'))
    assert.ok(!names.includes('cmd'))
    assert.ok(!names.includes('powershell'))
  })
})
