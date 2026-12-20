// 2026-12-19 本机 Windows 桌面实跑 13 passed；CI windows-latest 上尚未实跑。
import { expect } from '@playwright/test'

import { test } from './fixtures'

const pages = [
  { name: 'home', hash: '/' },
  { name: 'library-image', hash: '/library/image' },
  { name: 'bookmarks', hash: '/bookmarks' },
]

test.describe('视觉基线', () => {
  for (const page of pages) {
    test(`${page.name} 无横向溢出并留存截图`, async ({ appWindow }, testInfo) => {
      await appWindow.evaluate((hash) => {
        window.location.hash = hash
      }, page.hash)
      await appWindow.waitForTimeout(800)

      const overflow = await appWindow.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      )
      expect(overflow).toBeLessThanOrEqual(1)

      const shot = await appWindow.screenshot({ animations: 'disabled' })
      await testInfo.attach(`${page.name}.png`, { body: shot, contentType: 'image/png' })
    })
  }
})
