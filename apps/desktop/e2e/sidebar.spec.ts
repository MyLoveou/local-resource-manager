// 2026-12-19 本机 Windows 桌面实跑 13 passed；CI windows-latest 上尚未实跑。
import { expect } from '@playwright/test'
import { test } from './fixtures'

test('侧栏可收起并在库与搜索之间切换', async ({ appWindow: page }) => {
  const nav = page.locator('.menu-bar')
  await nav.getByText('图片', { exact: true }).click()
  await expect(page.locator('.library-workspace')).toBeVisible()
  await nav.getByText('视频', { exact: true }).click()
  await expect(page).toHaveURL(/#\/library\/video$/)
  await expect(nav.locator('.n-menu-item-content--selected')).toHaveText('视频')
  await nav.getByText('搜索', { exact: true }).click()
  await expect(page.locator('.search-page')).toBeVisible()
  await nav.getByRole('button', { name: '«' }).click()
  await expect(nav).toHaveClass(/collapsed/)
  await nav.getByRole('button', { name: '»' }).click()
  await nav.getByText('图片', { exact: true }).click()
  await expect(page.locator('.library-workspace')).toBeVisible()
})

test('左侧分类支持单选切换和修饰键多选', async ({ appWindow: page, request }) => {
  const backend = await page.evaluate(() => window.electron.backend)
  for (const name of ['旅行', '文档']) {
    const response = await request.post(backend.baseUrl + '/library/categories', {
      headers: { Authorization: 'Bearer ' + backend.token },
      data: { type: 'image', name },
    })
    expect(response.ok()).toBe(true)
  }
  await page.locator('.menu-bar').getByText('图片', { exact: true }).click()
  const panel = page.locator('.category-panel')
  const first = panel.getByText('旅行', { exact: true })
  const second = panel.getByText('文档', { exact: true })
  await first.click({ timeout: 5000 })
  const selected = panel.locator('.n-tree-node--selected')
  await expect(selected).toHaveText([/旅行/])
  await second.click()
  await expect(selected).toHaveText([/文档/])
  await first.click({ modifiers: ['ControlOrMeta'] })
  await expect(selected).toHaveCount(2)
  await second.click({ modifiers: ['ControlOrMeta'] })
  await expect(selected).toHaveText([/旅行/])
  await panel.getByRole('button', { name: '全部', exact: true }).click()
  await expect(selected).toHaveCount(0)
})
