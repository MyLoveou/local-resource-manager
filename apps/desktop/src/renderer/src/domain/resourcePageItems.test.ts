import assert from 'node:assert/strict'
import { test } from 'node:test'
import { appendUniqueItems } from './resourcePageItems.ts'

function resource(id: number) {
  return { id, title: `r${id}` } as never
}

function collection(id: number) {
  return { cardType: 'collection', id, title: `c${id}`, memberCount: 0 } as never
}

test('第二页并入后不等于第一页，且不重复', () => {
  const page1 = [resource(1), collection(1), resource(3)]
  const page2 = [resource(2), collection(2), resource(4)]
  const merged = appendUniqueItems(page1, page2)

  assert.deepEqual(
    merged.map((item) => (item as { id: number }).id),
    [1, 1, 3, 2, 2, 4],
  )
  assert.equal(merged.length, page1.length + page2.length)
  assert.notDeepEqual(merged, page1)
})

test('同 id 不同命名空间都保留，重复条目只留一份', () => {
  const merged = appendUniqueItems([resource(1)], [resource(1), collection(1), resource(2)])

  assert.deepEqual(
    merged.map((item) => (item as { id: number }).id),
    [1, 1, 2],
  )
  assert.equal((merged[1] as { cardType?: string }).cardType, 'collection')
})

test('没有 id 的条目被丢弃，不会污染列表', () => {
  const merged = appendUniqueItems([resource(1)], [{ title: 'no id' } as never])

  assert.equal(merged.length, 1)
})
