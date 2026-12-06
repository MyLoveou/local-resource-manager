import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

import { _electron as electron, test as base } from '@playwright/test'
import type { ElectronApplication, Page } from '@playwright/test'

const desktopDir = resolve(__dirname, '..')
// 仓库根目录：主进程用 PROJECT_ROOT 定位 apps/backend 与其虚拟环境，避免从 out/ 反推。
const repoRoot = resolve(desktopDir, '..', '..')

export interface ElectronFixtures {
  electronApp: ElectronApplication
  appWindow: Page
}

/**
 * 一条用例一套全新的 Electron 实例，保证用例之间互不污染：
 * - `--user-data-dir` 指向临时目录（dev 模式下即 `app.getPath('userData')`）
 * - `BACKEND_DB_PATH` / `LOG_DIR` 让自动拉起的后端使用临时库与临时日志，绝不写真实库
 * - 用例结束后关闭应用并删除临时目录（后端随应用退出停止）
 */
export const test = base.extend<ElectronFixtures>({
  // Playwright 要求 fixture 首参必须是对象解构；此处不依赖其它 fixture，故为空对象。
  // eslint-disable-next-line no-empty-pattern
  electronApp: async ({}, use) => {
    const baseDir = mkdtempSync(join(tmpdir(), 'source-manager-e2e-'))
    const userDataDir = join(baseDir, 'user-data')
    const env = buildEnv({
      dataDir: join(baseDir, 'data'),
      logDir: join(baseDir, 'logs'),
    })

    let app: ElectronApplication | undefined
    try {
      app = await electron.launch({
        args: ['.', `--user-data-dir=${userDataDir}`],
        cwd: desktopDir,
        env,
        timeout: 90_000,
      })
      await use(app)
    } finally {
      await app?.close().catch(() => undefined)
      rmSync(baseDir, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 })
    }
  },

  appWindow: async ({ electronApp }, use) => {
    const window = await electronApp.firstWindow()
    await window.waitForLoadState('domcontentloaded')
    // 主进程在创建窗口前已等待后端 /health；菜单栏可见即代表渲染层已挂载完成。
    await window.locator('.menu-bar').first().waitFor({ state: 'visible', timeout: 30_000 })
    await use(window)
  },
})

function buildEnv({
  dataDir,
  logDir,
}: {
  dataDir: string
  logDir: string
}): Record<string, string> {
  const env: Record<string, string> = {}
  for (const [key, value] of Object.entries(process.env)) {
    // ELECTRON_RUN_AS_NODE 会让 Electron 以纯 Node 模式启动而不创建窗口，必须剔除。
    if (key === 'ELECTRON_RUN_AS_NODE' || value === undefined) continue
    env[key] = value
  }
  env.PROJECT_ROOT = repoRoot
  env.BACKEND_DB_PATH = join(dataDir, 'library.db')
  env.LOG_DIR = logDir
  return env
}
