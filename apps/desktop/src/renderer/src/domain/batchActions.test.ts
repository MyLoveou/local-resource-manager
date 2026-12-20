import assert from 'node:assert/strict'
import { test } from 'node:test'
import { batchActionAvailability } from './batchActions.ts'

test('工作目录：分类 / 标签 / 合集可用，但隐私与刮削不适用', () => {
  assert.deepEqual(batchActionAvailability(['work_directory']), {
    categories: true,
    privacy: false,
    scrape: false,
  })
})

test('混选不同类型时分类不可用；含工作目录时隐私不可用；有任一可刮削类型时保留刮削', () => {
  assert.deepEqual(batchActionAvailability(['work_directory', 'image']), {
    categories: false,
    privacy: false,
    scrape: false,
  })
  assert.deepEqual(batchActionAvailability(['image', 'anime']), {
    categories: false,
    privacy: true,
    scrape: true,
  })
})

test('单类型按自身能力判断：图片不刮削，小说可刮削；类型未知时保留动作', () => {
  assert.deepEqual(batchActionAvailability(['image']), {
    categories: true,
    privacy: true,
    scrape: false,
  })
  assert.deepEqual(batchActionAvailability(['novel']), {
    categories: true,
    privacy: true,
    scrape: true,
  })
  assert.deepEqual(batchActionAvailability([]), {
    categories: true,
    privacy: true,
    scrape: true,
  })
  assert.deepEqual(batchActionAvailability(['model', 'model']), {
    categories: true,
    privacy: true,
    scrape: false,
  })
})
