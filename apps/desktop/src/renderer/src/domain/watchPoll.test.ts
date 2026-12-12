import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  WATCH_POLL_INTERVAL_MS,
  WATCH_POLL_JITTER_MS,
  createWatchPoller,
  watchPollDelayMs,
} from './watchPoll.ts'

test('可见时轮询间隔落在 20–25s，隐藏时返回 null（暂停）', () => {
  assert.equal(
    watchPollDelayMs(true, () => 0),
    WATCH_POLL_INTERVAL_MS,
  )
  assert.equal(
    watchPollDelayMs(true, () => 1),
    WATCH_POLL_INTERVAL_MS + WATCH_POLL_JITTER_MS,
  )
  // 随机源越界时夹到区间内
  assert.equal(
    watchPollDelayMs(true, () => 2),
    WATCH_POLL_INTERVAL_MS + WATCH_POLL_JITTER_MS,
  )
  assert.equal(
    watchPollDelayMs(true, () => -1),
    WATCH_POLL_INTERVAL_MS,
  )
  assert.equal(
    watchPollDelayMs(false, () => 0),
    null,
  )
})

/** 假定时器 + 假可见性，用来跑状态机的「可见/隐藏」两态。 */
function setup(options: { visible?: boolean; poll?: () => Promise<void> } = {}) {
  let now = 0
  let seq = 1
  const timers = new Map<number, { at: number; fn: () => void }>()
  const polls: number[] = []
  const state = { visible: options.visible ?? true, stopped: false }
  const poller = createWatchPoller({
    poll:
      options.poll ??
      (async () => {
        polls.push(now)
      }),
    isVisible: () => state.visible,
    setTimer: (fn, ms) => {
      const id = seq++
      timers.set(id, { at: now + ms, fn })
      return id
    },
    clearTimer: (id) => {
      timers.delete(id)
    },
    random: () => 0,
  })
  async function settle() {
    // 让 `.then(schedule)` 的微任务跑完
    for (let i = 0; i < 5; i += 1) await new Promise((r) => setImmediate(r))
  }
  async function advance(ms: number) {
    const target = now + ms
    while (true) {
      const due = [...timers.entries()]
        .filter(([, t]) => t.at <= target)
        .sort((a, b) => a[1].at - b[1].at)[0]
      if (!due) break
      const [id, t] = due
      timers.delete(id)
      now = t.at
      t.fn()
      await settle()
    }
    now = target
    await settle()
  }
  return { poller, state, polls, timers, advance, settle }
}

test('可见态：立即拉一次，之后每 20s 一拍；隐藏时不再发请求，回到前台立即补一次', async () => {
  const h = setup()
  h.poller.start()
  await h.settle()
  assert.deepEqual(h.polls, [0], '挂载即拉一次')
  assert.equal(h.timers.size, 1, '排了下一拍')
  assert.equal(h.poller.currentDelay(), WATCH_POLL_INTERVAL_MS)

  await h.advance(WATCH_POLL_INTERVAL_MS - 1)
  assert.deepEqual(h.polls, [0], '未到点不发请求')

  await h.advance(1)
  assert.deepEqual(h.polls, [0, WATCH_POLL_INTERVAL_MS], '到点拉一次')

  // 隐藏：暂停
  h.state.visible = false
  h.poller.onVisibilityChange()
  assert.equal(h.timers.size, 0, '隐藏后清掉定时器')
  assert.equal(h.poller.currentDelay(), null)
  await h.advance(10 * 60_000)
  assert.equal(h.polls.length, 2, '隐藏 10 分钟零请求')

  // 恢复可见：立即补一次并续拍
  h.state.visible = true
  h.poller.onVisibilityChange()
  await h.settle()
  assert.equal(h.polls.length, 3, '回到前台立即补一次')
  assert.equal(h.timers.size, 1)
})

test('卸载后不再排拍；在途请求不会叠出第二次', async () => {
  let release: (() => void) | undefined
  const polls: number[] = []
  const h = setup({
    poll: async () => {
      polls.push(polls.length)
      await new Promise<void>((r) => {
        release = r
      })
    },
  })
  h.poller.start()
  await h.settle()
  assert.equal(polls.length, 1, '首次请求在途')

  // 在途期间再触发一次可见性事件：不应并发第二次
  h.poller.onVisibilityChange()
  await h.settle()
  assert.equal(polls.length, 1, '在途请求去重')

  release?.()
  await h.settle()
  assert.equal(h.timers.size, 1, '在途结束后照常排下一拍')

  h.poller.stop()
  assert.equal(h.timers.size, 0, '卸载清掉定时器')
  assert.equal(h.poller.currentDelay(), null)
  await h.advance(10 * 60_000)
  assert.equal(polls.length, 1, '卸载后零请求')
  h.poller.start()
  await h.settle()
  assert.equal(polls.length, 1, 'stop 后 start 不会复活轮询')
})

test('隐藏态下 start 只拉一次、不排拍', async () => {
  const h = setup({ visible: false })
  h.poller.start()
  await h.settle()
  assert.equal(h.timers.size, 0)
  assert.equal(h.poller.currentDelay(), null)
})
