import assert from 'node:assert/strict'
import { test } from 'node:test'
import { mixedItemKey } from './resourcePageItems.ts'

test('资源与合集 id 各自成键，不会互相当成重复', () => {
  assert.equal(mixedItemKey({ id: 3 }), 'resource:3')
  assert.equal(mixedItemKey({ id: 3, cardType: 'collection' }), 'collection:3')
  assert.notEqual(mixedItemKey({ id: 3 }), mixedItemKey({ id: 3, cardType: 'collection' }))
})

test('没有 id 的条目没有键（不参与去重、也不进列表）', () => {
  assert.equal(mixedItemKey(null), null)
  assert.equal(mixedItemKey(undefined), null)
  assert.equal(mixedItemKey({}), null)
})
