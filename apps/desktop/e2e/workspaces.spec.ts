import { expect } from '@playwright/test'
import { mkdtemp, writeFile, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from './fixtures'

test('private vault, bookmarks, prompts, game history and tray use the desktop entry points', async ({
  appWindow: page,
  electronApp,
  request,
}) => {
  const menu = page.locator('.menu-bar')
  await menu.getByText('隐私库', { exact: true }).click()
  await page.getByPlaceholder('隐私库密码', { exact: true }).fill('test-passphrase')
  await page.getByPlaceholder('再次输入密码').fill('test-passphrase')
  await page.getByRole('button', { name: /创建隐私库/ }).click()
  await expect(page.getByRole('button', { name: '立即锁定' })).toBeVisible()
  const directory = await mkdtemp(join(tmpdir(), 'sm-ui-vault-'))
  try {
    const source = join(directory, 'example.txt'),
      target = join(directory, 'restored.txt')
    await writeFile(source, 'vault test data')
    await electronApp.evaluate(
      ({ dialog }, { source, target }) => {
        dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [source] })
        dialog.showSaveDialog = async () => ({ canceled: false, filePath: target })
      },
      { source, target },
    )
    await page.getByRole('button', { name: '导入文件副本' }).click()
    await expect(page.getByText(/example\.txt/)).toBeVisible()
    await page.getByRole('button', { name: '导出明文副本' }).click()
    await expect.poll(() => readFile(target, 'utf8').catch(() => null)).toBe('vault test data')
    expect(await readFile(source, 'utf8')).toBe('vault test data')
  } finally {
    await rm(directory, { recursive: true, force: true })
  }
  await menu.getByText('书签管理', { exact: true }).click()
  await expect.poll(() => page.evaluate(() => window.electron.vault.state())).toBe('locked')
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
