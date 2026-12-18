import assert from 'node:assert/strict'
import http from 'node:http'
import type { AddressInfo } from 'node:net'
import { test } from 'node:test'
import { healthRetryDelay, waitForHealth } from './health.ts'

test('healthRetryDelay starts fast, doubles, then caps', () => {
  assert.deepEqual(
    [0, 1, 2, 3, 4].map((i) => healthRetryDelay(i, 100, 300)),
    [100, 200, 300, 300, 300],
  )
  assert.deepEqual(
    [0, 1, 2, 3].map((i) => healthRetryDelay(i, 50, 400)),
    [50, 100, 200, 400],
  )
  assert.equal(healthRetryDelay(100, 100, 300), 300)
  assert.equal(healthRetryDelay(0, Number.NaN, Number.NaN), 100)
  // max 小于 initial 时以 initial 为准，避免出现 0 间隔热转
  assert.equal(healthRetryDelay(0, 500, 100), 500)
})

async function withServer(
  handler: (req: http.IncomingMessage, res: http.ServerResponse) => void,
  run: (url: string) => Promise<void>,
): Promise<void> {
  const server = http.createServer(handler)
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve))
  const { port } = server.address() as AddressInfo
  try {
    await run(`http://127.0.0.1:${port}/health`)
  } finally {
    await new Promise<void>((resolve) => server.close(() => resolve()))
  }
}

test('waitForHealth resolves after retries, with the first probes close together', async () => {
  const hitTimes: number[] = []
  await withServer(
    (_req, res) => {
      hitTimes.push(Date.now())
      res.statusCode = hitTimes.length < 3 ? 503 : 200
      res.end('x')
    },
    async (url) => {
      const started = Date.now()
      await waitForHealth(url, { timeoutMs: 3000, initialIntervalMs: 20, maxIntervalMs: 60 })
      const elapsed = Date.now() - started
      assert.equal(hitTimes.length, 3)
      // 第一次探测立即发出；两次退避至少 20 + 40ms
      assert.ok(hitTimes[0] - started < 100)
      assert.ok(elapsed >= 50, `expected backoff, got ${elapsed}ms`)
      assert.ok(elapsed < 2000)
    },
  )
})

test('waitForHealth rejects with the timeout message when never healthy', async () => {
  let hits = 0
  await withServer(
    (_req, res) => {
      hits += 1
      res.statusCode = 503
      res.end('not ready')
    },
    async (url) => {
      await assert.rejects(
        waitForHealth(url, {
          timeoutMs: 180,
          initialIntervalMs: 30,
          maxIntervalMs: 60,
          timeoutMessage: 'timed out for test',
        }),
        (err: unknown) => err instanceof Error && err.message === 'timed out for test',
      )
      assert.ok(hits >= 2, `expected retries, got ${hits} hits`)
    },
  )
})

test('waitForHealth stops polling immediately when aborted', async () => {
  const controller = new AbortController()
  let hits = 0
  await withServer(
    (_req, res) => {
      hits += 1
      res.statusCode = 503
      res.end('not ready')
    },
    async (url) => {
      const pending = waitForHealth(url, {
        timeoutMs: 5000,
        initialIntervalMs: 40,
        maxIntervalMs: 80,
        signal: controller.signal,
      })
      setTimeout(() => controller.abort(), 30)
      await assert.rejects(pending, /cancelled/)
      const hitsAtAbort = hits
      await new Promise((resolve) => setTimeout(resolve, 150))
      assert.equal(hits, hitsAtAbort)
    },
  )
  await assert.rejects(
    waitForHealth('http://127.0.0.1:1/health', {
      timeoutMs: 5000,
      maxIntervalMs: 100,
      signal: controller.signal,
    }),
    /cancelled/,
  )
})
