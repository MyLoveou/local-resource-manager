// 2026-12-19 本机 Windows 桌面实跑 13 passed；CI windows-latest 上尚未实跑。
import { expect } from '@playwright/test'
import { test } from './fixtures'

test('private vault, bookmarks, prompts, game history and tray use the desktop entry points', async ({
  appWindow: page,
  electronApp,
  request,
}) => {
  const menu = page.locator('.menu-bar')
  // 隐私库入口在顶栏右侧（ToolBar），已不在左侧导航菜单里。
  await page.locator('.tool-bar__privacy').click()
  await page.getByPlaceholder('密码', { exact: true }).fill('test-passphrase')
  await page.getByPlaceholder('再次输入密码').fill('test-passphrase')
  await page.getByRole('button', { name: '设置密码并解锁' }).click()
  await expect(page.getByRole('button', { name: '立即锁定' })).toBeVisible()
  await page.getByRole('button', { name: '立即锁定' }).click()
  await expect(page.getByRole('button', { name: '解锁', exact: true })).toBeVisible()
  await page.getByPlaceholder('密码', { exact: true }).fill('test-passphrase')
  await page.getByRole('button', { name: '解锁', exact: true }).click()
  await expect(page.getByRole('button', { name: '立即锁定' })).toBeVisible()
  await menu.getByText('书签管理', { exact: true }).click()
  await page.getByRole('button', { name: '添加书签' }).click()
  await page.getByPlaceholder('标题', { exact: true }).fill('SQLite docs')
  await page.getByPlaceholder('https://…').fill('https://sqlite.org')
  await page.getByPlaceholder('分组（可选）').fill('Documentation')
  await page.getByRole('button', { name: '保存', exact: true }).click()
  await expect(page.getByText('SQLite docs', { exact: true })).toBeVisible()
  const backend = await page.evaluate(() => window.electron.backend)
  const path = backend.baseUrl + '/library/bookmarks'
  const headers = { Authorization: 'Bearer ' + backend.token }
  expect(
    (
      await request.post(path, {
        headers,
        data: { title: 'Duplicate', url: 'https://sqlite.org/' },
      })
    ).status(),
  ).toBe(409)
  expect(
    (await request.post(path, { headers, data: { title: 'Invalid', url: 'invalid' } })).status(),
  ).toBe(422)
  await page.getByRole('button', { name: '编辑', exact: true }).click()
  await page.getByPlaceholder('标题', { exact: true }).fill('SQLite reference')
  await page.getByRole('button', { name: '保存', exact: true }).click()
  await expect(page.getByText('SQLite reference', { exact: true })).toBeVisible()
  await page.getByPlaceholder('搜索标题、网址或分组').fill('missing')
  await expect(page.getByText('没有匹配的书签')).toBeVisible()
  await menu.getByText('提示词', { exact: true }).click()
  await page.getByRole('button', { name: '新建提示词' }).click()
  await page.getByPlaceholder('标题', { exact: true }).fill('Outline')
  await page.getByPlaceholder('提示词正文').fill('Write a short outline.')
  await page.getByRole('button', { name: '保存', exact: true }).click()
  await expect(page.getByText('Outline', { exact: true })).toBeVisible()
  await menu.getByText('游戏', { exact: true }).click()
  await page.getByRole('button', { name: '最近启动' }).click()
  await expect(page.getByText('从资源库启动游戏后，记录会显示在这里')).toBeVisible()
  if (process.platform === 'win32') {
    const settings = await page.evaluate(() => window.electron.desktop.set('closeToTray', true))
    expect(settings.closeToTray).toBe(true)
    expect(settings.loginAvailable).toBe(false)
    // Exercise the packaged IPC branch without writing a Windows login entry.
    await electronApp.evaluate(({ app }) => {
      Object.defineProperty(app, 'isPackaged', { configurable: true, value: true })
      let enabled = false
      const previous = app.getLoginItemSettings()
      app.setLoginItemSettings = (options) => {
        if (options?.path !== process.execPath || options.args?.[0] !== '--login-start')
          throw new Error('Unexpected login target')
        enabled = options.openAtLogin === true
      }
      app.getLoginItemSettings = () => ({ ...previous, openAtLogin: enabled })
    })
    expect(
      (await page.evaluate(() => window.electron.desktop.set('openAtLogin', true))).openAtLogin,
    ).toBe(true)
    expect(
      (await page.evaluate(() => window.electron.desktop.set('openAtLogin', false))).openAtLogin,
    ).toBe(false)
    const hidden = await electronApp.evaluate(({ BrowserWindow }) => {
      const win = BrowserWindow.getAllWindows()[0]
      win.close()
      return !win.isDestroyed() && !win.isVisible()
    })
    expect(hidden).toBe(true)
  }
})
