import assert from 'node:assert/strict'
import { test } from 'node:test'
import { resolveSelectionIntent } from './selectionIntent.ts'

test('无修饰键的键盘激活 = 打开（不改变选择）', () => {
  assert.equal(resolveSelectionIntent({}), 'open')
  assert.equal(resolveSelectionIntent(undefined), 'open')
  assert.equal(resolveSelectionIntent({ shiftKey: false, ctrlKey: false, metaKey: false }), 'open')
})

test('Ctrl = 切换选中，Cmd(Meta) = 切换选中', () => {
  assert.equal(resolveSelectionIntent({ ctrlKey: true }), 'toggle')
  assert.equal(resolveSelectionIntent({ metaKey: true }), 'toggle')
})

test('Shift = 范围选择，且优先于 Ctrl/Cmd', () => {
  assert.equal(resolveSelectionIntent({ shiftKey: true }), 'range')
  assert.equal(resolveSelectionIntent({ shiftKey: true, ctrlKey: true }), 'range')
  assert.equal(resolveSelectionIntent({ shiftKey: true, metaKey: true }), 'range')
})

test('回归：键盘打开与多选不冲突——任何修饰键都不会退化成 open', () => {
  const modifiers = [
    { ctrlKey: true },
    { metaKey: true },
    { shiftKey: true },
    { ctrlKey: true, shiftKey: true },
    { metaKey: true, shiftKey: true },
  ]
  for (const modifier of modifiers) {
    assert.notEqual(resolveSelectionIntent(modifier), 'open')
  }
})
