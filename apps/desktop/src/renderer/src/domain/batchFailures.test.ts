import assert from 'node:assert/strict'
import { test } from 'node:test'
import { buildBatchFailureReport } from './batchFailures.ts'

test('前 N 条逐条展示（带标题回退），其余按原因聚合且数量降序', () => {
  const failed = [
    { id: 1, message: 'category type mismatch' },
    { id: 2, message: 'resource not found' },
    { id: 3, message: 'category type mismatch' },
    { id: 4, message: 'resource is not trashed' },
    { id: 5, message: 'category type mismatch' },
    { id: 6, message: 'resource not found' },
  ]
  const report = buildBatchFailureReport(failed, (id) => (id === 1 ? '  项目 A  ' : undefined), 2)
  assert.deepEqual(report.shown, [
    { id: 1, reason: 'category type mismatch', title: '项目 A' },
    { id: 2, reason: 'resource not found' },
  ])
  assert.equal(report.omitted, 4)
  assert.deepEqual(report.groups, [
    { reason: 'category type mismatch', count: 2 },
    { reason: 'resource is not trashed', count: 1 },
    { reason: 'resource not found', count: 1 },
  ])
})

test('全部失败都能逐条展示时不产生聚合项', () => {
  const report = buildBatchFailureReport([{ id: 7, message: 'empty tags' }], () => '标题')
  assert.deepEqual(report.shown, [{ id: 7, reason: 'empty tags', title: '标题' }])
  assert.equal(report.omitted, 0)
  assert.deepEqual(report.groups, [])
})

test('同一 id 重复上报只算一次；空原因兜底、空标题不回填', () => {
  const report = buildBatchFailureReport(
    [
      { id: 9, message: 'resource not found' },
      { id: 9, message: 'category type mismatch' },
      { id: 10, message: '   ' },
    ],
    () => '   ',
  )
  assert.equal(report.shown.length, 2)
  assert.equal(report.omitted, 0)
  assert.deepEqual(report.shown[1], { id: 10, reason: 'unknown error' })
})

test('空失败列表与 limit=0 边界', () => {
  assert.deepEqual(buildBatchFailureReport([]), { shown: [], omitted: 0, groups: [] })
  const report = buildBatchFailureReport(
    [
      { id: 1, message: 'a' },
      { id: 2, message: 'b' },
      { id: 3, message: 'a' },
    ],
    () => undefined,
    0,
  )
  assert.deepEqual(report.shown, [])
  assert.equal(report.omitted, 3)
  assert.deepEqual(report.groups, [
    { reason: 'a', count: 2 },
    { reason: 'b', count: 1 },
  ])
})
