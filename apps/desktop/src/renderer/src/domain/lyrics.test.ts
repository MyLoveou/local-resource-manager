import assert from 'node:assert/strict'
import test from 'node:test'
import { activeLyricIndex, parseLrc, parseVtt } from './lyrics.ts'

test('parseLrc 支持一行多时间戳与 offset', () => {
  const lines = parseLrc('[offset:500]\n[00:01.00][00:03.50]第一句\n[00:05.20]第二句')
  assert.deepEqual(
    lines.map((line) => line.text),
    ['第一句', '第一句', '第二句'],
  )
  assert.equal(lines[0].time, 1.5)
  assert.equal(lines[1].time, 4)
})

test('parseVtt 解析 cue 并去掉标签', () => {
  const lines = parseVtt(
    'WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v 主唱>第一句</v>\n\n00:00:04.500 --> 00:00:06.000\n第二句',
  )
  assert.deepEqual(
    lines.map((line) => [line.time, line.text]),
    [
      [1, '第一句'],
      [4.5, '第二句'],
    ],
  )
})

test('activeLyricIndex 取已到达的最后一行', () => {
  const lines = parseLrc('[00:01.00]a\n[00:02.00]b\n[00:05.00]c')
  assert.equal(activeLyricIndex(lines, 0), -1)
  assert.equal(activeLyricIndex(lines, 2.4), 1)
  assert.equal(activeLyricIndex(lines, 99), 2)
})
