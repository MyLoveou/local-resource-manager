import assert from 'node:assert/strict'
import { once } from 'node:events'
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { app, BrowserWindow } from 'electron'

// Report the promise result even when the test destroys its only window.
app.on('window-all-closed', () => {})

async function until(operation, description) {
  const expires = Date.now() + 10000
  while (Date.now() < expires) {
    if (await operation()) return
    await delay(40)
  }
  throw new Error(`Timed out waiting for ${description}`)
}

function audioFixture() {
  const rate = 8000
  const sampleBytes = rate * 4 * 2
  const wave = Buffer.alloc(44 + sampleBytes)
  wave.write('RIFF', 0)
  wave.writeUInt32LE(wave.length - 8, 4)
  wave.write('WAVEfmt ', 8)
  wave.writeUInt32LE(16, 16)
  wave.writeUInt16LE(1, 20)
  wave.writeUInt16LE(1, 22)
  wave.writeUInt32LE(rate, 24)
  wave.writeUInt32LE(rate * 2, 28)
  wave.writeUInt16LE(2, 32)
  wave.writeUInt16LE(16, 34)
  wave.write('data', 36)
  wave.writeUInt32LE(sampleBytes, 40)
  return wave
}

async function main() {
  const temp = await mkdtemp(join(tmpdir(), 'source-manager-electron-'))
  await mkdir(join(temp, 'profile'))
  app.setPath('userData', join(temp, 'profile'))
  const directory = join(temp, 'fixture')
  const submitted = []
  const requests = new Set()
  let cancelRequested = false
  const wave = audioFixture()
  const server = createServer(async (request, response) => {
    const path = new URL(request.url, 'http://localhost').pathname
    requests.add(path)
    response.setHeader('Access-Control-Allow-Origin', '*')
    response.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
    response.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization')
    if (request.method === 'OPTIONS') {
      response.writeHead(204).end()
      return
    }
    let data = { items: [] }
    if (path === '/fixture.wav') {
      const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.range ?? '')
      const start = Number(range?.[1] ?? 0)
      const end = Math.min(range?.[2] ? Number(range[2]) : wave.length - 1, wave.length - 1)
      const body = wave.subarray(start, end + 1)
      response.setHeader('Accept-Ranges', 'bytes')
      response.setHeader('Content-Type', 'audio/wav')
      if (range) response.setHeader('Content-Range', `bytes ${start}-${end}/${wave.length}`)
      response.writeHead(range ? 206 : 200, { 'Content-Length': body.length }).end(body)
      return
    }
    if (path === '/fixture.vtt') {
      response.writeHead(200, { 'Content-Type': 'text/vtt' })
      response.end('WEBVTT\n\n00:00:01.200 --> 00:00:02.600\n时间定位\n')
      return
    }
    if (path === '/ai/subtitles/search') {
      data = [
        {
          resourceId: 41,
          resourceType: 'video',
          fileId: 17,
          trackId: 39,
          ordinal: 0,
          title: 'Smoke video',
          trackTitle: 'Fixture',
          startMs: 1200,
          endMs: 2600,
          excerpt: '时间定位',
        },
      ]
    } else if (path === '/library/resources/41/files/17/audio-tracks') {
      data = []
    } else if (path === '/library/resources/41/subtitles') {
      data = [
        {
          id: 39,
          fileId: 18,
          label: 'Fixture',
          language: 'zh',
          renderable: true,
          format: 'vtt',
          url: `http://127.0.0.1:${server.address().port}/fixture.vtt`,
        },
      ]
    } else if (path === '/library/resources/41') {
      data = {
        id: 41,
        type: 'video',
        status: 'active',
        title: 'Smoke video',
        files: [
          {
            id: 17,
            role: 'primary',
            format: 'wav',
            contentUrl: `http://127.0.0.1:${server.address().port}/fixture.wav`,
          },
        ],
      }
    } else if (path === '/library/imports/preview/initial-draft') {
      const bytes = []
      for await (const chunk of request) bytes.push(chunk)
      const { files } = JSON.parse(Buffer.concat(bytes).toString())
      data = {
        ok: true,
        title: 'Revised series',
        planId: 'confirmed-plan',
        draftId: 'confirmed-plan',
        sourceFiles: files.map((item) => item.file),
        extras: [],
        seasons: [{ season: 1, episodes: files.filter((item) => item.kind === 'episode') }],
        message: 'Revised preview',
      }
    } else if (path === '/library/imports/preview') {
      data = {
        ok: false,
        title: 'Smoke series',
        draftId: 'initial-draft',
        planId: null,
        sourceFiles: ['S01E01.mkv', 'copy.mkv'],
        duplicates: ['S01E01.mkv', 'copy.mkv'],
        totalFiles: 1,
        message: 'Fixture preview',
        seasons: [
          {
            season: 1,
            episodes: [
              { season: 1, episode: 1, file: 'S01E01.mkv' },
              { season: 1, episode: 2, file: 'copy.mkv' },
            ],
          },
        ],
      }
    } else if (path === '/library/imports' && request.method === 'POST') {
      const bytes = []
      for await (const chunk of request) bytes.push(chunk)
      submitted.push(JSON.parse(Buffer.concat(bytes).toString()))
      data = { jobId: String(submitted.length) }
    } else if (path === '/library/imports/1') {
      data = {
        jobId: '1',
        status: 'done',
        phase: 'done',
        total: 1,
        done: 1,
        percent: 100,
        imported: 1,
        skippedDuplicate: 0,
        skippedError: 0,
      }
    } else if (path === '/library/imports/2') {
      data = {
        jobId: '2',
        taskId: 'task-2',
        status: cancelRequested ? 'cancelled' : 'running',
        phase: 'copy',
        total: 2,
        done: 1,
        percent: 50,
        imported: 1,
        skippedDuplicate: 0,
        skippedError: 0,
        cancelable: !cancelRequested,
        cancelRequested,
      }
    } else if (path === '/tasks/task-2/cancel') {
      cancelRequested = true
      data = { id: 'task-2', state: 'running', cancelRequested: true }
    } else if (path === '/library/import-settings') {
      data = { aiTitle: false }
    }
    response.writeHead(200, { 'Content-Type': 'application/json' })
    response.end(JSON.stringify({ code: 0, status: 'success', message: 'OK', data }))
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  const preload = join(temp, 'preload.cjs')
  await writeFile(
    preload,
    `const { contextBridge } = require('electron')
contextBridge.exposeInMainWorld('electron', {
  backend: { baseUrl: 'http://127.0.0.1:${server.address().port}' },
  selectDirectory: async () => ${JSON.stringify(directory)},
  selectFiles: async () => [${JSON.stringify(join(temp, 'fixture.jpg'))}],
  update: { getState: async () => ({ phase: 'idle', currentVersion: '' }), onStatus: () => () => {} }
})`,
  )
  let window
  try {
    await app.whenReady()
    window = new BrowserWindow({
      show: false,
      webPreferences: { preload, contextIsolation: true, sandbox: true },
    })
    await window.loadFile(join(import.meta.dirname, '..', 'out', 'renderer', 'index.html'))
    const click = (label) =>
      until(
        () =>
          window.webContents.executeJavaScript(`
      (() => {
        const item = [...document.querySelectorAll('button, label, [role="radio"]')]
          .find(item => item.textContent.trim() === ${JSON.stringify(label)} &&
                        item.getClientRects().length && !item.disabled)
        if (!item) return false
        item.click()
        return true
      })()
    `),
        `control ${label}`,
      )
    const hasText = (label) =>
      until(
        () =>
          window.webContents.executeJavaScript(
            `document.body.innerText.includes(${JSON.stringify(label)})`,
          ),
        `text ${label}`,
      )
    await click('导入')
    await click('番剧')
    await click('下一步')
    await click('选择目录并预览')
    await hasText('Smoke series')
    await click('调整文件归属')
    await window.webContents.executeJavaScript(`
      const rows = document.querySelectorAll('.assignment')
      const input = rows[0].querySelectorAll('input')[1]
      input.value = '7'
      input.dispatchEvent(new Event('input', { bubbles: true }))
      const select = rows[1].querySelector('select')
      select.value = 'exclude'
      select.dispatchEvent(new Event('change', { bubbles: true }))
    `)
    await click('校验并预览')
    await hasText('Revised series')
    await hasText('07 · S01E01.mkv')
    await hasText('本次排除 · 1')
    assert.equal(submitted.length, 0)
    if (process.argv.includes('--capture-quality-fixture')) {
      const target = join(import.meta.dirname, '../../backend/scripts/quality/import-preview.png')
      const capture = await window.webContents.capturePage(undefined, { stayHidden: true })
      await writeFile(target, capture.toPNG())
    }
    await click('确认导入')
    await until(() => submitted.length === 1, 'confirmed plan submission')
    assert.deepEqual(submitted[0].paths, [directory])
    assert.equal(submitted[0].planId, 'confirmed-plan')
    await click('完成')
    await click('导入')
    await click('图片')
    await click('下一步')
    await click('选择并导入')
    await click('取消')
    await hasText('导入已停止')
    assert.equal(submitted[1].type, 'image')
    assert.ok(cancelRequested)
    await click('完成')
    await window.webContents.executeJavaScript("location.hash = '#/ai?tab=subtitles'")
    await until(
      () =>
        window.webContents.executeJavaScript(`
      (() => {
        const input = document.querySelector('input[placeholder="搜索字幕中的文字"]')
        if (!input) return false
        input.value = '时间定位'
        input.dispatchEvent(new Event('input', { bubbles: true }))
        return true
      })()
    `),
      'subtitle search input',
    )
    await window.webContents.executeJavaScript(`
      [...document.querySelectorAll('.subtitle-actions button')]
        .find(button => button.textContent.trim() === '搜索').click()
    `)
    await hasText('时间定位')
    await window.webContents.executeJavaScript(
      `document.addEventListener('seeking', (event) => {
        if (event.target.matches('.video-player-overlay video')) {
          const data = document.documentElement.dataset
          data.subtitleSeek = [data.subtitleSeek, event.target.currentTime].filter(Boolean).join(',')
        }
      }, true)
      document.querySelector('.subtitle-hit').click()`,
      true,
    )
    const mediaState = () =>
      window.webContents.executeJavaScript(`
      (() => {
        const video = document.querySelector('.video-player-overlay video')
        return video && {
          source: video.currentSrc,
          seek: (document.documentElement.dataset.subtitleSeek ?? '').split(',').map(Number),
          time: video.currentTime,
          duration: video.duration,
          track: document.querySelector('.video-player-subs select')?.value,
          error: video.error?.message,
        }
      })()
    `)
    try {
      await until(async () => {
        const state = await mediaState()
        return (
          state?.track === '39' &&
          state.seek.some((time) => Math.abs(time - 1.2) < 0.05) &&
          requests.has('/fixture.vtt')
        )
      }, 'subtitle seek and track activation')
    } catch (error) {
      error.message += ` (${JSON.stringify(await mediaState())}; ${[...requests].join(', ')})`
      throw error
    }
    process.stdout.write(
      'Electron smoke passed: import confirmation, cancellation and subtitle seek\n',
    )
  } finally {
    window?.destroy()
    server.close()
    await rm(temp, { recursive: true, force: true }).catch(() => undefined)
  }
}

main().then(
  () => app.exit(0),
  (error) => {
    process.stderr.write(`${error.stack}\n`)
    app.exit(1)
  },
)
