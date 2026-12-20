import assert from 'node:assert/strict'
import { join } from 'node:path'
import { test } from 'node:test'
import { UI_STATE_ENTRIES, parseRootConfig, rootLayout } from './appRootLayout.ts'

const ROOT = process.platform === 'win32' ? 'D:\\Data\\SourceManager' : '/data/source-manager'

test('accepts an absolute root', () => {
  assert.equal(parseRootConfig(JSON.stringify({ root: ROOT })), ROOT)
})

test('rejects relative, empty and broken config', () => {
  assert.equal(parseRootConfig('{"root":"data"}'), null)
  assert.equal(parseRootConfig('{"root":"   "}'), null)
  assert.equal(parseRootConfig('not json'), null)
  assert.equal(parseRootConfig('{"root": 42}'), null)
})

test('layout keeps data at the root and logs/cache beside it', () => {
  const layout = rootLayout(ROOT)
  assert.equal(layout.data, ROOT)
  assert.equal(layout.db, join(ROOT, 'library.db'))
  assert.equal(layout.logs, join(ROOT, 'logs'))
  assert.equal(layout.cache, join(ROOT, 'cache'))
})

test('ui state entries cover theme and sessions', () => {
  assert.ok(UI_STATE_ENTRIES.includes('Local Storage'))
  assert.ok(UI_STATE_ENTRIES.includes('Preferences'))
})
