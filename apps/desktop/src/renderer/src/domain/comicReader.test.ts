import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  canComicStep,
  clampComicPage,
  comicPageAtLine,
  comicSideOffset,
  comicSpread,
  comicStepSize,
  comicStepTarget,
  parseComicReaderDirection,
  parseComicReaderFit,
  parseComicReaderMode,
} from './comicReader.ts'

test('invalid or missing reader preferences fall back to the defaults', () => {
  assert.equal(parseComicReaderMode(null), 'single')
  assert.equal(parseComicReaderMode('unknown'), 'single')
  assert.equal(parseComicReaderMode('double'), 'double')
  assert.equal(parseComicReaderMode('scroll'), 'scroll')
  assert.equal(parseComicReaderFit(null), 'contain')
  assert.equal(parseComicReaderFit('stretch'), 'contain')
  assert.equal(parseComicReaderFit('width'), 'width')
  assert.equal(parseComicReaderFit('height'), 'height')
  assert.equal(parseComicReaderDirection(null), 'rtl')
  assert.equal(parseComicReaderDirection('ltr'), 'ltr')
})

test('page clamping keeps indexes inside the book, including empty books', () => {
  assert.equal(clampComicPage(-3, 10), 0)
  assert.equal(clampComicPage(4, 10), 4)
  assert.equal(clampComicPage(99, 10), 9)
  assert.equal(clampComicPage(3, 0), 0)
})

test('double-page mode advances two pages and stops at both ends', () => {
  assert.equal(comicStepSize('single'), 1)
  assert.equal(comicStepSize('double'), 2)
  assert.equal(comicStepSize('scroll'), 1)
  assert.equal(comicStepTarget(2, 1, 'double', 10), 4)
  assert.equal(comicStepTarget(8, 1, 'double', 10), 9)
  assert.equal(comicStepTarget(0, -1, 'single', 10), 0)
  assert.equal(comicStepTarget(5, 1, 'single', 0), 0)
})

test('side buttons follow reading direction and disable at the edges', () => {
  assert.equal(comicSideOffset(-1, 'rtl'), 1)
  assert.equal(comicSideOffset(-1, 'ltr'), -1)
  assert.equal(comicSideOffset(1, 'rtl'), -1)

  // RTL：屏幕左侧按钮是下一页。
  assert.equal(canComicStep(0, -1, 'single', 'rtl', 3), true)
  assert.equal(canComicStep(0, 1, 'single', 'rtl', 3), false)
  assert.equal(canComicStep(2, -1, 'single', 'rtl', 3), false)
  assert.equal(canComicStep(2, 1, 'single', 'rtl', 3), true)

  // LTR：屏幕左侧按钮是上一页。
  assert.equal(canComicStep(0, -1, 'single', 'ltr', 3), false)
  assert.equal(canComicStep(0, 1, 'single', 'ltr', 3), true)

  // 双页模式一次跨两页，最后一张不完整的跨页仍不能继续前进。
  assert.equal(canComicStep(4, 1, 'double', 'ltr', 6), false)
  assert.equal(canComicStep(4, -1, 'double', 'ltr', 6), true)
})

test('spread shows one page, or two adjacent pages in reading order', () => {
  const pages = [{ index: 0 }, { index: 1 }, { index: 2 }, { index: 3 }]
  assert.deepEqual(comicSpread(pages, 1, 'single', 'rtl'), [{ index: 1 }])
  assert.deepEqual(comicSpread(pages, 1, 'double', 'ltr'), [{ index: 1 }, { index: 2 }])
  assert.deepEqual(comicSpread(pages, 1, 'double', 'rtl'), [{ index: 2 }, { index: 1 }])
  // 最后一页没有配对页，仍显示单页。
  assert.deepEqual(comicSpread(pages, 3, 'double', 'ltr'), [{ index: 3 }])
  assert.deepEqual(comicSpread(pages, 9, 'single', 'ltr'), [])
  assert.deepEqual(comicSpread([], 0, 'double', 'rtl'), [])
})

test('scroll position picks the last page whose top passed the reference line', () => {
  assert.equal(comicPageAtLine([-200, 100, 500], 300), 1)
  assert.equal(comicPageAtLine([-200, 100, 500], 50), 0)
  assert.equal(comicPageAtLine([-200, 100, 500], 900), 2)
  assert.equal(comicPageAtLine([null, 10, undefined], 300), 1)
  assert.equal(comicPageAtLine([null, undefined], 300), 0)
  assert.equal(comicPageAtLine([], 300), 0)
})
