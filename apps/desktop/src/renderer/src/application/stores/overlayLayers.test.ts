import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  closeTopLayer,
  decideEscape,
  layerDepth,
  registerLayer,
  resetLayersForTests,
  topLayer,
  unregisterLayer,
  type EscapeContext,
  type OverlayLayer,
} from './overlayLayers.ts'

function makeLayer(id: string, closed: string[]): OverlayLayer {
  return { id, close: () => closed.push(id) }
}

const plain: EscapeContext = {
  top: null,
  modalOpen: false,
  inTypingTarget: false,
  inNaivePopup: false,
  fullscreen: false,
}

test('Esc 只关闭栈顶一层，按打开顺序倒序关闭', () => {
  resetLayersForTests()
  const closed: string[] = []
  const a = makeLayer('a', closed)
  const b = makeLayer('b', closed)
  registerLayer(a)
  registerLayer(b)
  assert.equal(layerDepth(), 2)
  assert.equal(topLayer()?.id, 'b')

  assert.equal(closeTopLayer(), true)
  assert.deepEqual(closed, ['b'])
  assert.equal(topLayer()?.id, 'a')

  assert.equal(closeTopLayer(), true)
  assert.deepEqual(closed, ['b', 'a'])
  assert.equal(closeTopLayer(), false)
  resetLayersForTests()
})

test('注销幂等，且重复注册同一 id 不会叠层', () => {
  resetLayersForTests()
  const closed: string[] = []
  const layer = makeLayer('x', closed)
  const off = registerLayer(layer)
  off()
  off()
  assert.equal(layerDepth(), 0)

  registerLayer(layer)
  registerLayer(makeLayer('x', closed))
  assert.equal(layerDepth(), 1)
  unregisterLayer('x')
  unregisterLayer('missing')
  assert.equal(layerDepth(), 0)
  resetLayersForTests()
})

test('弹窗/浮层/输入框上的 Esc 由各自处理，不关覆盖层', () => {
  const top = makeLayer('image', [])
  assert.equal(decideEscape(plain), 'ignore')
  assert.equal(decideEscape({ ...plain, top }), 'close')
  assert.equal(decideEscape({ ...plain, top, modalOpen: true }), 'ignore')
  assert.equal(decideEscape({ ...plain, top, inNaivePopup: true }), 'ignore')
  assert.equal(decideEscape({ ...plain, top, inTypingTarget: true }), 'ignore')
  assert.equal(
    decideEscape({ ...plain, top: { ...top, allowInTypingTarget: true }, inTypingTarget: true }),
    'close',
  )
})

test('内部已消费 / 全屏优先 / 退全屏与关闭互斥', () => {
  const base: OverlayLayer = { id: 'i', close: () => {} }
  assert.equal(decideEscape({ ...plain, top: { ...base, beforeClose: () => true } }), 'handled')
  assert.equal(decideEscape({ ...plain, top: { ...base, beforeClose: () => false } }), 'close')
  assert.equal(
    decideEscape({ ...plain, top: { ...base, exitFullscreenFirst: true }, fullscreen: true }),
    'exit-fullscreen',
  )
  assert.equal(
    decideEscape({ ...plain, top: { ...base, exitFullscreenFirst: true }, fullscreen: false }),
    'close',
  )
})
