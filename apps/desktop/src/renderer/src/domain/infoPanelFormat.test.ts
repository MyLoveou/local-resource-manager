import assert from 'node:assert/strict'
import { test } from 'node:test'
import { catalogInfoboxRows } from './infoPanelFormat.ts'

test('catalog details filter source field names and keep the first eight visible values', () => {
  const details = Array.from({ length: 9 }, (_, index) => ({
    key: `制作资料 ${index + 1}`,
    value: [{ v: `值 ${index + 1}` }],
  }))
  assert.deepEqual(
    catalogInfoboxRows([
      { key: '中文名', value: '作品名' },
      { key: '话数', value: 12 },
      { key: '空字段', value: null },
      ...details,
    ]),
    details.slice(0, 8).map(({ key, value }) => ({ key, text: value[0].v })),
  )
})
