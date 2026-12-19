import assert from 'node:assert/strict'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import { USER_DATA_DIR_ENV, resolveUserDataDir } from './userDataDir.ts'

const APPDATA =
  process.platform === 'win32' ? 'C:\\Users\\tester\\AppData\\Roaming' : '/home/tester/.config'
const ELECTRON_USER_DATA =
  process.platform === 'win32'
    ? 'C:\\Users\\tester\\AppData\\Roaming\\desktop'
    : '/home/tester/.config/desktop'
const OVERRIDE =
  process.platform === 'win32' ? 'E:\\LRM\\verify-user-data' : '/tmp/lrm-verify-user-data'

test('packaged default stays in appData ASCII dir', () => {
  const result = resolveUserDataDir({
    packaged: true,
    getAppData: () => APPDATA,
    getUserData: () => ELECTRON_USER_DATA,
  })
  assert.equal(result.dir, join(APPDATA, 'local-resource-manager'))
  assert.equal(result.apply, true)
})

test('dev default keeps Electron userData without setPath', () => {
  const result = resolveUserDataDir({
    packaged: false,
    getAppData: () => APPDATA,
    getUserData: () => ELECTRON_USER_DATA,
  })
  assert.equal(result.dir, ELECTRON_USER_DATA)
  assert.equal(result.apply, false)
})

test('absolute override wins in packaged and dev without querying default dirs', () => {
  let queried = false
  const unused = (): string => {
    queried = true
    return 'should-not-be-used'
  }
  for (const packaged of [true, false]) {
    const result = resolveUserDataDir({
      packaged,
      override: `  ${OVERRIDE}  `,
      getAppData: unused,
      getUserData: unused,
    })
    assert.equal(result.dir, resolve(OVERRIDE))
    assert.equal(result.apply, true)
  }
  assert.equal(queried, false)
})

test('blank override is treated as unset', () => {
  const result = resolveUserDataDir({
    packaged: false,
    override: '   ',
    getAppData: () => APPDATA,
    getUserData: () => ELECTRON_USER_DATA,
  })
  assert.equal(result.dir, ELECTRON_USER_DATA)
  assert.equal(result.apply, false)
})

test('relative override is rejected', () => {
  for (const packaged of [true, false]) {
    assert.throws(
      () =>
        resolveUserDataDir({
          packaged,
          override: 'relative-user-data',
          getAppData: () => APPDATA,
          getUserData: () => ELECTRON_USER_DATA,
        }),
      (error: unknown) => error instanceof Error && error.message.includes(USER_DATA_DIR_ENV),
    )
  }
})
