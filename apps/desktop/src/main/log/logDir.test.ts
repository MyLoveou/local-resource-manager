import assert from 'node:assert/strict'
import { join } from 'node:path'
import { test } from 'node:test'
import { pickLogDir } from './logDir.ts'

const BOOTSTRAP =
  process.platform === 'win32'
    ? 'C:\\Users\\cwt\\AppData\\Roaming\\local-resource-manager'
    : '/home/cwt/.config/lrm'
const ROOT = process.platform === 'win32' ? 'D:\\Data\\SourceManager' : '/data/source-manager'
const USER_LOGS = join(BOOTSTRAP, 'logs')
const ROOT_LOGS = join(ROOT, 'logs')

test('unified root wins over the log dir left behind by the previous process', () => {
  // app.relaunch 会继承 env；旧进程写进去的 LOG_DIR 不能胜过新的根目录
  assert.equal(
    pickLogDir({
      envDir: USER_LOGS,
      appRoot: ROOT,
      bootstrapDir: BOOTSTRAP,
      userDataLogs: USER_LOGS,
    }),
    ROOT_LOGS,
  )
})

test('an explicit log dir elsewhere still wins', () => {
  const custom = process.platform === 'win32' ? 'E:\\logs' : '/logs'
  assert.equal(
    pickLogDir({ envDir: custom, appRoot: ROOT, bootstrapDir: BOOTSTRAP, userDataLogs: USER_LOGS }),
    custom,
  )
})

test('without a root the env dir wins', () => {
  const custom = process.platform === 'win32' ? 'E:\\logs' : '/logs'
  assert.equal(
    pickLogDir({ envDir: custom, appRoot: null, bootstrapDir: BOOTSTRAP, userDataLogs: USER_LOGS }),
    custom,
  )
})

test('falls back to the dev repo then userData', () => {
  const dev = join(ROOT, 'apps', 'logs')
  assert.equal(
    pickLogDir({
      appRoot: null,
      bootstrapDir: BOOTSTRAP,
      devRepoLogs: dev,
      userDataLogs: USER_LOGS,
    }),
    dev,
  )
  assert.equal(
    pickLogDir({ appRoot: null, bootstrapDir: BOOTSTRAP, userDataLogs: USER_LOGS }),
    USER_LOGS,
  )
})
