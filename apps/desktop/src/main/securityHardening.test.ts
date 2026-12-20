import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'

/** 安全加固回归：L-1（不经 argv/env 传 token）、L-8（sandbox）、L-9（CSP）。 */
function source(relative: string): string {
  return readFileSync(new URL(relative, import.meta.url), 'utf8')
}

const mainIndex = source('./index.ts')
const mainWindow = source('./infrastructure/mainWindow.ts')
const servicesIndex = source('./infrastructure/services/index.ts')
const backend = source('./infrastructure/services/backend.ts')
const preload = source('../preload/index.ts')
const rendererHtml = source('../renderer/index.html')
const viteConfig = source('../../electron.vite.config.ts')

test('窗口不把后端地址/token 放进 additionalArguments 或 argv', () => {
  for (const file of [mainIndex, mainWindow]) {
    assert.doesNotMatch(file, /additionalArguments/)
    assert.doesNotMatch(file, /--backend-(url|token)/)
  }
})

test('主窗口与阅读窗口都启用 sandbox + contextIsolation', () => {
  for (const file of [mainWindow, mainIndex]) {
    assert.match(file, /sandbox:\s*true/)
    assert.doesNotMatch(file, /sandbox:\s*false/)
    assert.match(file, /contextIsolation:\s*true/)
  }
})

test('preload 只经同步 IPC 取后端连接，不读 argv / env', () => {
  assert.match(preload, /ipcRenderer\.sendSync\(\s*['"]app:get-backend-connection['"]\s*\)/)
  assert.match(mainIndex, /ipcMain\.on\(\s*['"]app:get-backend-connection['"]/)
  assert.doesNotMatch(preload, /process\.argv|process\.env|readArg\s*\(/)
  assert.doesNotMatch(preload, /--backend-(url|token)|BACKEND_(URL|TOKEN)/)
})

test('主进程不再把 token 镜像进自己的 process.env；仅后端子进程 env 携带', () => {
  assert.doesNotMatch(servicesIndex, /process\.env(?:\.|\[)\s*['"]?BACKEND_(URL|TOKEN)/)
  assert.doesNotMatch(servicesIndex, /BACKEND_(URL|TOKEN)/)
  // Python 后端的 Settings 从 BACKEND_TOKEN 读取，这是子进程 env（不是 Electron 主进程 env）。
  assert.match(backend, /BACKEND_TOKEN:\s*token/)
})

test('渲染页 CSP 去掉 unsafe-eval，仅保留 libass wasm 所需的 wasm-unsafe-eval', () => {
  const content = /content="(default-src[^"]+)"/.exec(rendererHtml)?.[1]
  assert.ok(content, 'CSP meta content not found')
  const scriptSrc = /(?:^|;\s*)script-src([^;]*)/.exec(content)?.[1]
  assert.ok(scriptSrc, 'script-src directive not found')
  const tokens = scriptSrc.trim().split(/\s+/)
  assert.deepEqual([...tokens].sort(), ["'self'", "'wasm-unsafe-eval'"].sort())
  assert.ok(!tokens.includes("'unsafe-eval'"))
  assert.ok(!tokens.includes("'unsafe-inline'"))
})

test('electron-log 的 preload 桥被内联，sandbox preload 不 require node_modules', () => {
  // sandboxed preload 的 require 只能加载 electron 等少数内置模块；electron-log 必须打包进产物。
  assert.match(
    viteConfig,
    /externalizeDepsPlugin\(\s*\{\s*exclude:\s*\[['"]electron-log['"]\]\s*\}\s*\)/,
  )
})
