import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  INFO_PANEL_DEFAULT_WIDTH,
  INFO_PANEL_MAX_WIDTH,
  INFO_PANEL_MIN_WIDTH,
  clampInfoPanelWidth,
  infoPanelMaxWidth,
} from './infoPanelWidth.ts'

test('元数据面板宽度默认 300，可拖到 260..720', () => {
  assert.equal(INFO_PANEL_DEFAULT_WIDTH, 300)
  assert.equal(clampInfoPanelWidth(300, 1440), 300)
  assert.equal(clampInfoPanelWidth(100, 1440), INFO_PANEL_MIN_WIDTH)
  assert.equal(clampInfoPanelWidth(2000, 1440), INFO_PANEL_MAX_WIDTH)
  assert.equal(clampInfoPanelWidth(510.4, 1440), 510)
})

test('小窗口给主内容区留空间，宽度上限随之收缩但不低于最小宽度', () => {
  assert.equal(infoPanelMaxWidth(1024), 424)
  assert.equal(clampInfoPanelWidth(720, 1024), 424)
  assert.equal(infoPanelMaxWidth(700), INFO_PANEL_MIN_WIDTH)
  assert.equal(clampInfoPanelWidth(500, 700), INFO_PANEL_MIN_WIDTH)
})

test('非法宽度回退默认值并夹到可用范围', () => {
  assert.equal(clampInfoPanelWidth(Number.NaN, 1440), INFO_PANEL_DEFAULT_WIDTH)
  assert.equal(clampInfoPanelWidth(Number.NaN, 700), INFO_PANEL_MIN_WIDTH)
})
