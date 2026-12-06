import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  countActiveMediaFilters,
  emptyMediaFilter,
  hasActiveMediaFilters,
  mediaFilterParams,
  normalizeMediaFilter,
} from './mediaFilters.ts'

test('empty filter has no query params', () => {
  const filter = emptyMediaFilter()
  assert.equal(countActiveMediaFilters(filter), 0)
  assert.equal(hasActiveMediaFilters(filter), false)
  assert.deepEqual(mediaFilterParams(filter), {})
})

test('converts duration minutes and bitrate Mbps to backend units', () => {
  const filter = {
    ...emptyMediaFilter(),
    minDuration: '1.5',
    maxDuration: '90',
    minBitrate: '0.5',
    maxBitrate: '20',
  }
  assert.deepEqual(mediaFilterParams(filter), {
    minDuration: 90,
    maxDuration: 5400,
    minBitrate: 500000,
    maxBitrate: 20_000_000,
  })
})

test('keeps text filters and numeric dimensions', () => {
  const filter = {
    ...emptyMediaFilter(),
    codec: ' h264 ',
    audioCodec: 'AAC',
    audioLanguage: 'jpn',
    minWidth: '1920',
    minHeight: '',
  }
  assert.deepEqual(mediaFilterParams(filter), {
    codec: 'h264',
    audioCodec: 'AAC',
    audioLanguage: 'jpn',
    minWidth: 1920,
  })
  assert.equal(countActiveMediaFilters(filter), 4)
})

test('drops invalid or negative numbers', () => {
  const filter = {
    ...emptyMediaFilter(),
    minWidth: '-1',
    maxWidth: 'wide',
    minFps: '0',
  }
  assert.deepEqual(mediaFilterParams(filter), { minFps: 0 })
})

test('normalizes partial persisted sessions', () => {
  const filter = normalizeMediaFilter({ codec: 'hevc', minWidth: 1080 as unknown as string })
  assert.equal(filter.codec, 'hevc')
  assert.equal(filter.minWidth, '')
  assert.equal(normalizeMediaFilter(filter), filter)
  assert.equal(emptyMediaFilter().maxFps, '')
})
