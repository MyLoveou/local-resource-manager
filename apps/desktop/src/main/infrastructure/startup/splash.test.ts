import assert from 'node:assert/strict'
import { test } from 'node:test'
import { escapeHtml, renderSplashHtml, type SplashCopy } from './splash.ts'

const copy: SplashCopy = {
  appName: 'Source Manager',
  loadingTitle: '正在启动后端服务…',
  loadingHint: '首次启动可能需要一些时间，请稍候。',
  errorTitle: '后端服务启动失败',
  errorHint: '请查看日志',
  retryLabel: '重试',
}

test('loading splash shows a status message and a spinner, no retry button', () => {
  const html = renderSplashHtml({ phase: 'loading', copy })
  assert.match(html, /正在启动后端服务…/)
  assert.match(html, /首次启动可能需要一些时间/)
  assert.match(html, /role="status"/)
  assert.match(html, /class="spinner"/)
  assert.ok(!html.includes('id="retry"'))
  assert.ok(!html.includes('window.electron'))
})

test('error splash shows the readable, escaped error and a retry button', () => {
  const message = '后端健康检查超时 <img src=x onerror="alert(1)"> & 请查看 logs'
  const html = renderSplashHtml({ phase: 'error', copy, message })
  assert.match(html, /role="alert"/)
  assert.match(html, /后端服务启动失败/)
  assert.match(html, /请查看日志/)
  assert.match(html, /id="retry"[^>]*>重试<\/button>/)
  assert.match(html, /window\.electron\.startup\.retry\(\)/)
  assert.ok(html.includes(escapeHtml(message)))
  assert.ok(!html.includes('<img src=x'))
  assert.ok(!html.includes('onerror="alert(1)"'))
})

test('splash HTML is self-contained and restricts its own CSP', () => {
  for (const view of [
    { phase: 'loading' as const, copy },
    { phase: 'error' as const, copy, message: 'boom' },
  ]) {
    const html = renderSplashHtml(view)
    assert.match(html, /http-equiv="Content-Security-Policy"/)
    assert.match(html, /default-src 'none'/)
    assert.match(html, /<meta charset="utf-8" \/>/)
    assert.ok(!/https?:\/\//.test(html))
    assert.ok(!html.includes('<link'))
  }
})

test('escapeHtml escapes every HTML metacharacter', () => {
  assert.equal(
    escapeHtml(`<a href="x" title='y'>&`),
    '&lt;a href=&quot;x&quot; title=&#39;y&#39;&gt;&amp;',
  )
})
