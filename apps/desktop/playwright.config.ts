import { defineConfig } from '@playwright/test'

/**
 * Electron 端到端冒烟测试配置。
 *
 * 不使用 Playwright 浏览器：由 `e2e/fixtures.ts` 通过 `_electron.launch()` 直接运行
 * `apps/desktop` 的构建产物（`out/main/index.js`），因此无需 `playwright install`。
 *
 * 运行：`pnpm --filter desktop test:e2e`（会先执行 build）。
 */
export default defineConfig({
  testDir: './e2e',
  // 每条用例都会启动 Electron 与本地后端；串行执行，避免端口与日志互相干扰。
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: 0,
  // 冷启动 Electron + 后端，并允许用例内重新导航；超时给足余量。
  timeout: 120_000,
  expect: { timeout: 20_000 },
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  outputDir: 'test-results',
  // 构建产物缺失时在启动前给出可操作的错误，而不是让 Electron 直接闪退。
  globalSetup: './e2e/global-setup.ts',
})
