import assert from 'node:assert/strict'
import { test } from 'node:test'
import { chunkAvBatchIds, formatAvBatchFailureReasons, summarizeAvBatchResult } from './avBatch.ts'

test('chunkAvBatchIds splits at 200 and keeps the remainder', () => {
  const ids = Array.from({ length: 450 }, (_, index) => index + 1)
  const chunks = chunkAvBatchIds(ids)
  assert.deepEqual(
    chunks.map((chunk) => chunk.length),
    [200, 200, 50],
  )
  assert.deepEqual(chunks.flat(), ids)
  assert.deepEqual(chunkAvBatchIds([]), [])
  assert.deepEqual(chunkAvBatchIds([1, 2, 3], 2), [[1, 2], [3]])
  assert.throws(() => chunkAvBatchIds([1], 0), RangeError)
})

test('summarizeAvBatchResult counts ok/failed and groups reasons by count', () => {
  const summary = summarizeAvBatchResult({
    ok: [1, 2, 3],
    failed: [
      { id: 4, message: '该资源不是 AV' },
      { id: 5, message: '未从标题中识别出番号' },
      { id: 6, message: '未从标题中识别出番号' },
      { id: 7, message: '该资源不是 AV' },
      { id: 8, message: '未从标题中识别出番号' },
    ],
  })
  assert.equal(summary.ok, 3)
  assert.equal(summary.failed, 5)
  assert.deepEqual(summary.reasons, [
    { message: '未从标题中识别出番号', count: 3 },
    { message: '该资源不是 AV', count: 2 },
  ])
})

test('summarizeAvBatchResult keeps blank failure reasons visible', () => {
  const summary = summarizeAvBatchResult({
    ok: [],
    failed: [
      { id: 1, message: '' },
      { id: 2, message: '   ' },
      { id: 3, message: '资源不存在' },
    ],
  })
  assert.equal(summary.failed, 3)
  assert.deepEqual(summary.reasons, [
    { message: 'unknown', count: 2 },
    { message: '资源不存在', count: 1 },
  ])
})

test('summarizeAvBatchResult handles all-success without failure text', () => {
  const summary = summarizeAvBatchResult({ ok: [1, 2], failed: [] })
  assert.deepEqual(summary, { ok: 2, failed: 0, reasons: [] })
  assert.equal(formatAvBatchFailureReasons(summary.reasons), '')
})

test('formatAvBatchFailureReasons caps long reason lists with a remainder', () => {
  const text = formatAvBatchFailureReasons(
    [
      { message: '甲', count: 4 },
      { message: '乙', count: 3 },
      { message: '丙', count: 2 },
      { message: '丁', count: 1 },
    ],
    2,
  )
  assert.equal(text, '甲 ×4；乙 ×3；+2 类')
  assert.equal(formatAvBatchFailureReasons([{ message: '甲', count: 1 }]), '甲 ×1')
})
