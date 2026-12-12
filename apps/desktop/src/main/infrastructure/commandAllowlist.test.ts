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

  it('rejects absolute exe paths containing spaces (模板按空白拆词，旧实现同样打不开)', () => {
    expectProblem('C:\\Program Files\\DAUM\\PotPlayer\\PotPlayerMini64.exe {path}', 'notAllowed')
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
    expectProblem('C:\\Program Files\\VLC\\not-in-table.exe {path}', 'notAllowed')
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

  it('rejects quoted templates and shell-ish tokens', () => {
    expectProblem('"C:\\Program Files\\mpv\\mpv.exe" {path}', 'notAllowed')
    expectProblem('mpv {path} && calc', 'badArgument')
    expectProblem('mpv --fs;calc {path}', 'badArgument')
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

  it('exposes the allowlist for diagnostics', () => {
    const names = allowedCommands()
    assert.ok(names.includes('mpv'))
    assert.ok(!names.includes('cmd'))
    assert.ok(!names.includes('powershell'))
  })
})
