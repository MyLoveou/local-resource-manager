// 2026-12-19 本机 Windows 桌面实跑 13 passed；CI windows-latest 上尚未实跑。
import { expect } from '@playwright/test'

import { test } from './fixtures'

interface RendererBackend {
  baseUrl: string
  token: string
}

test.describe('桌面端冒烟', () => {
  test('应用启动后出现主窗口与侧栏', async ({ electronApp, appWindow }) => {
    await expect(appWindow).toHaveTitle('Source Manager')
    expect(electronApp.windows()).toHaveLength(1)
    await expect(appWindow.locator('.app-shell')).toBeVisible()

    const menuBar = appWindow.locator('.menu-bar')
    await expect(menuBar.getByText('首页', { exact: true })).toBeVisible()
    await expect(menuBar.getByText('资源库', { exact: true })).toBeVisible()
    await expect(menuBar.getByText('搜索', { exact: true })).toBeVisible()

    // 主进程创建窗口前已确认后端 /health，这里再从渲染层验证一次连接信息与健康检查。
    const health = await appWindow.evaluate(async () => {
      const backend = (window as unknown as { electron?: { backend?: RendererBackend } }).electron
        ?.backend
      if (!backend) throw new Error('渲染层未拿到后端连接信息')
      const response = await fetch(`${backend.baseUrl}/health`, {
        headers: { Authorization: `Bearer ${backend.token}` },
      })
      return { status: response.status, baseUrl: backend.baseUrl }
    })
    expect(health.baseUrl).toMatch(/^http:\/\/127\.0\.0\.1:\d+$/)
    expect(health.status).toBe(200)
  })

  test('侧栏可进入图片库', async ({ appWindow }) => {
    await appWindow.locator('.menu-bar').getByText('图片', { exact: true }).click()

    await expect(appWindow).toHaveURL(/#\/library\/image$/)
    await expect(appWindow.locator('.library-workspace')).toBeVisible()
    // 临时数据库为空：断言空态文案，不依赖任何真实资源。
    await expect(appWindow.getByText('暂无图片，请先在顶栏导入')).toBeVisible()
  })

  test('侧栏可打开搜索页', async ({ appWindow }) => {
    await appWindow.locator('.menu-bar').getByText('搜索', { exact: true }).click()

    await expect(appWindow).toHaveURL(/#\/search$/)
    await expect(appWindow.locator('.search-page')).toBeVisible()
    await expect(appWindow.getByText('输入关键词搜索全库')).toBeVisible()
  })

  test('顶栏搜索框回车跳转到搜索结果', async ({ appWindow }) => {
    const input = appWindow.getByPlaceholder('搜索资源')
    await input.fill('e2e')
    await input.press('Enter')

    await expect(appWindow).toHaveURL(/#\/search\?q=e2e$/)
    await expect(appWindow.locator('.search-page')).toBeVisible()
    await expect(input).toHaveValue('e2e')
  })

  test('命令面板可筛选并执行设置命令', async ({ appWindow }) => {
    await appWindow.keyboard.press('Control+K')
    const palette = appWindow.locator('.command-palette')
    await expect(palette).toBeVisible()
    const input = palette.getByRole('combobox')
    await expect(input).toBeFocused()

    await input.fill('设置')
    await expect(palette.getByRole('option', { name: '设置', exact: true })).toBeVisible()
    await input.press('Enter')

    await expect(palette).toBeHidden()
    const modal = appWindow.locator('.n-modal')
    await expect(modal).toBeVisible()
    await expect(modal.getByText('设置', { exact: true })).toBeVisible()
  })

  test('命令面板按 Esc 关闭并把焦点还给触发前元素', async ({ appWindow }) => {
    const search = appWindow.getByPlaceholder('搜索资源')
    await search.focus()
    await appWindow.keyboard.press('Control+K')
    const palette = appWindow.locator('.command-palette')
    await expect(palette).toBeVisible()
    await expect(palette.getByRole('combobox')).toBeFocused()

    await appWindow.keyboard.press('Escape')
    await expect(palette).toBeHidden()
    await expect(search).toBeFocused()
  })

  test('顶栏可打开设置弹窗', async ({ appWindow }) => {
    await appWindow.getByRole('button', { name: '设置', exact: true }).click()
    const dropdown = appWindow.locator('.n-dropdown')
    await expect(dropdown.getByText('主题', { exact: true })).toBeVisible()
    await dropdown.locator('.n-dropdown-option').filter({ hasText: '设置' }).first().click()

    const modal = appWindow.locator('.n-modal')
    await expect(modal).toBeVisible()
    await expect(modal.getByText('设置', { exact: true })).toBeVisible()
    await expect(modal.getByText('系统', { exact: true })).toBeVisible()
  })
})
