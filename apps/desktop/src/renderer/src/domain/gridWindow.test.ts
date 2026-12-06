import assert from 'node:assert/strict'
import { test } from 'node:test'
import { computeGridWindow, GRID_OVERSCAN_PX, type GridBox } from './gridWindow.ts'

const GAP = 6

/** 模拟 justified-layout 的行优先输出：每行 perRow 个 box，行高逐行给出，行间留 GAP */
function makeBoxes(rowHeights: number[], perRow = 1): GridBox[] {
  const boxes: GridBox[] = []
  let top = 0
  for (const height of rowHeights) {
    for (let column = 0; column < perRow; column += 1) {
      boxes.push({ left: column * 106, top, width: 100, height })
    }
    top += height + GAP
  }
  return boxes
}

test('empty layout yields an empty window', () => {
  assert.deepEqual(computeGridWindow({ boxes: [], scrollTop: 120, viewportHeight: 400 }), {
    start: 0,
    end: 0,
    offset: 0,
    totalHeight: 0,
  })
})

test('only rows intersecting the viewport are selected when overscan is 0', () => {
  // top: 0 / 106 / 212, bottom: 100 / 206 / 312
  const boxes = makeBoxes([100, 100, 100])
  const window = computeGridWindow({ boxes, scrollTop: 0, viewportHeight: 200, overscan: 0 })
  assert.deepEqual(window, { start: 0, end: 2, offset: 0, totalHeight: 312 })
})

test('a box starting exactly at the viewport bottom is excluded', () => {
  const boxes = makeBoxes([100, 100])
  const window = computeGridWindow({ boxes, scrollTop: 0, viewportHeight: 100, overscan: 0 })
  assert.equal(window.start, 0)
  assert.equal(window.end, 1)
})

test('partially visible rows at both edges stay in the window', () => {
  const boxes = makeBoxes([100, 100, 100])
  const window = computeGridWindow({ boxes, scrollTop: 50, viewportHeight: 100, overscan: 0 })
  assert.deepEqual(window, { start: 0, end: 2, offset: 0, totalHeight: 312 })
})

test('overscan pulls in the neighbouring rows around the viewport', () => {
  const boxes = makeBoxes([100, 100, 100])
  // 窗口上沿 = 212 - 100 = 112，第 0 行（bottom 100）已完全离开窗口
  const window = computeGridWindow({ boxes, scrollTop: 212, viewportHeight: 100, overscan: 100 })
  assert.deepEqual(window, { start: 1, end: 3, offset: 106, totalHeight: 312 })
})

test('every tile of a multi-tile row is selected', () => {
  const boxes = makeBoxes([100, 100], 3)
  const window = computeGridWindow({ boxes, scrollTop: 0, viewportHeight: 150, overscan: 0 })
  assert.deepEqual(window, { start: 0, end: 6, offset: 0, totalHeight: 206 })
})

test('default overscan is 600px', () => {
  const boxes = makeBoxes([100, 100, 100])
  const window = computeGridWindow({ boxes, scrollTop: 500, viewportHeight: 100 })
  assert.equal(GRID_OVERSCAN_PX, 600)
  assert.deepEqual(window, { start: 0, end: 3, offset: 0, totalHeight: 312 })
})

test('scrolling past the last box yields an empty window at the layout bottom', () => {
  const boxes = makeBoxes([100, 100, 100])
  const window = computeGridWindow({ boxes, scrollTop: 10_000, viewportHeight: 500, overscan: 0 })
  assert.deepEqual(window, { start: 3, end: 3, offset: 312, totalHeight: 312 })
})

test('containerHeight wins over the last box bottom so the scrollbar stays stable', () => {
  const boxes = makeBoxes([100])
  assert.equal(computeGridWindow({ boxes, scrollTop: 0, viewportHeight: 100 }).totalHeight, 100)
  assert.equal(
    computeGridWindow({ boxes, scrollTop: 0, viewportHeight: 100, containerHeight: 400 })
      .totalHeight,
    400,
  )
})

test('negative scrollTop and non-finite values are clamped', () => {
  const boxes = makeBoxes([100, 100])
  const negative = computeGridWindow({ boxes, scrollTop: -50, viewportHeight: 100, overscan: 0 })
  assert.deepEqual(negative, { start: 0, end: 1, offset: 0, totalHeight: 206 })
  const invalid = computeGridWindow({
    boxes,
    scrollTop: Number.NaN,
    viewportHeight: Number.POSITIVE_INFINITY,
    overscan: Number.NaN,
  })
  assert.deepEqual(invalid, { start: 0, end: 0, offset: 0, totalHeight: 206 })
})

test('zero viewport without overscan renders nothing', () => {
  const boxes = makeBoxes([100, 100])
  const window = computeGridWindow({ boxes, scrollTop: 0, viewportHeight: 0, overscan: 0 })
  assert.deepEqual(window, { start: 0, end: 0, offset: 0, totalHeight: 206 })
})
