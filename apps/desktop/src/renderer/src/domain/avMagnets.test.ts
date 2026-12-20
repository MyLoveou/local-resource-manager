import assert from 'node:assert/strict'
import { test } from 'node:test'
import { magnetsFromExtra, normalizeMagnetLines } from './avMagnets.ts'

test('AV 磁力草稿一行一条，忽略空白、去重并保留顺序', () => {
  assert.deepEqual(
    normalizeMagnetLines(
      '  magnet:?xt=urn:btih:aaa  \n\nmagnet:?xt=urn:btih:bbb\nmagnet:?xt=urn:btih:aaa\n',
    ),
    ['magnet:?xt=urn:btih:aaa', 'magnet:?xt=urn:btih:bbb'],
  )
  assert.deepEqual(normalizeMagnetLines(''), [])
})

test('读取 extra.magnets 兼容缺失/非数组/混杂类型', () => {
  assert.deepEqual(magnetsFromExtra(undefined), [])
  assert.deepEqual(magnetsFromExtra({}), [])
  assert.deepEqual(magnetsFromExtra({ magnets: 'magnet:?xt=urn:btih:aaa' }), [])
  assert.deepEqual(
    magnetsFromExtra({
      magnets: [' magnet:?xt=urn:btih:aaa ', 42, 'magnet:?xt=urn:btih:bbb', null],
    }),
    ['magnet:?xt=urn:btih:aaa', 'magnet:?xt=urn:btih:bbb'],
  )
})
