import assert from 'node:assert/strict'
import { test } from 'node:test'
import { resourcePageFromApi } from './resourceWire.ts'

test('resource page decoding preserves collection cards and normalizes null IDs', () => {
  const card = { cardType: 'collection', id: 2, title: '合集', memberCount: 1 } as const
  const result = resourcePageFromApi({
    items: [
      {
        id: 2,
        type: 'image',
        title: '图片',
        storageKind: 'owned',
        status: 'active',
        scrapePending: false,
        files: [{ id: null, resourceId: 2, path: 'photo.jpg', role: 'primary' }],
      },
      card,
    ],
    total: 2,
    limit: 80,
    offset: 0,
    hasMore: false,
  })
  const [first, second] = result.items
  assert.ok('files' in first)
  assert.equal(first.files?.[0].id, undefined)
  assert.equal(second, card)
})
