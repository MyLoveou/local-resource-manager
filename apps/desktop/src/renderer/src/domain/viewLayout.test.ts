import assert from 'node:assert/strict'
import { test } from 'node:test'
import { normalizeBrowserLayout } from './viewLayout.ts'

test('keeps the two supported browser layouts', () => {
  assert.equal(normalizeBrowserLayout('visual'), 'visual')
  assert.equal(normalizeBrowserLayout('compact'), 'compact')
})

test('maps legacy and invalid persisted values safely', () => {
  assert.equal(normalizeBrowserLayout('list'), 'compact')
  assert.equal(normalizeBrowserLayout('grid'), 'visual')
  assert.equal(normalizeBrowserLayout(undefined), 'visual')
  assert.equal(normalizeBrowserLayout(null), 'visual')
  assert.equal(normalizeBrowserLayout(''), 'visual')
  assert.equal(normalizeBrowserLayout({ layout: 'compact' }), 'visual')
})
