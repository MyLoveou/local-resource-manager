import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  autoVolumeCover,
  defaultVolumeCoverPage,
  groupChaptersByVolume,
  normalizeComicNote,
  withVolumeCover,
} from './comicReading.ts'

const chapters = [
  { id: 1, title: '第1话', startPage: 0, endPage: 9, volume: 2 },
  { id: 2, title: '第2话', startPage: 10, endPage: 19, volume: 2 },
  { id: 3, title: '第1话', startPage: 20, endPage: 29, volume: 1 },
  { id: 4, title: '番外', startPage: 30, endPage: 39, volume: null },
]
const covers = [{ volume: 2, page: 10, fileId: 202, explicit: true }]

test('chapters group by volume in ascending order with matching cover', () => {
  const groups = groupChaptersByVolume(chapters, covers)
  assert.deepEqual(
    groups.map((group) => group.volume),
    [1, 2, null],
  )
  assert.equal(groups[0].cover, null)
  assert.equal(groups[1].cover?.fileId, 202)
  assert.equal(groups[2].cover, null)
  assert.deepEqual(
    groups[1].chapters.map((chapter) => chapter.id),
    [1, 2],
  )
  assert.deepEqual(
    groups[0].chapters.map((chapter) => chapter.id),
    [3],
  )
})

test('grouping tolerates missing covers and sorts chapters inside a volume', () => {
  const unordered = [
    { id: 12, title: 'b', startPage: 5, endPage: 8, volume: 3 },
    { id: 11, title: 'a', startPage: 0, endPage: 4, volume: 3 },
  ]
  const groups = groupChaptersByVolume(unordered, [])
  assert.equal(groups.length, 1)
  assert.equal(groups[0].cover, null)
  assert.deepEqual(
    groups[0].chapters.map((chapter) => chapter.id),
    [11, 12],
  )
})

test('default volume cover is the first page of the earliest chapter', () => {
  assert.equal(defaultVolumeCoverPage(chapters, 2), 0)
  assert.equal(defaultVolumeCoverPage(chapters, 1), 20)
  assert.equal(defaultVolumeCoverPage(chapters, 9), null)
  assert.equal(defaultVolumeCoverPage([], 1), null)
})

test('auto cover resolves the page file and clearing restores explicit=false', () => {
  const pages = Array.from({ length: 4 }, (_, index) => ({ index, fileId: 100 + index }))
  const volumeOne = [
    { id: 2, title: 'b', startPage: 2, endPage: 3, volume: 1 },
    { id: 1, title: 'a', startPage: 1, endPage: 1, volume: 1 },
  ]
  assert.deepEqual(autoVolumeCover(volumeOne, pages, 1), {
    volume: 1,
    page: 1,
    fileId: 101,
    explicit: false,
  })
  assert.equal(
    autoVolumeCover([{ id: 1, title: 'x', startPage: 9, endPage: 9, volume: 1 }], pages, 1),
    null,
  )
})

test('withVolumeCover replaces an existing volume and keeps order', () => {
  const next = withVolumeCover(
    [
      { volume: 2, page: 1, fileId: 11, explicit: true },
      { volume: 1, page: 0, fileId: 10, explicit: true },
    ],
    { volume: 2, page: 3, fileId: 13, explicit: true },
  )
  assert.deepEqual(
    next.map((cover) => [cover.volume, cover.page, cover.fileId]),
    [
      [1, 0, 10],
      [2, 3, 13],
    ],
  )
})

test('notes are trimmed, limited to 200 chars and empty becomes null', () => {
  assert.equal(normalizeComicNote('  转折点  '), '转折点')
  assert.equal(normalizeComicNote('   '), null)
  assert.equal(normalizeComicNote(null), null)
  assert.equal(normalizeComicNote('长'.repeat(250)), '长'.repeat(200))
})
