import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { PrivateVault } from './privateVault.ts'

test('vault authenticates contents and metadata, locks, and reopens across instances', async (t) => {
  const dir = await mkdtemp(join(tmpdir(), 'sm-vault-test-'))
  t.after(() => rm(dir, { force: true, recursive: true }))
  const root = join(dir, 'private'),
    vault = new PrivateVault(root)
  const name = 'private-test-name.txt',
    body = 'private-test-body'
  await writeFile(join(dir, name), body)
  assert.equal(await vault.state(), 'new')
  await vault.unlock('test-passphrase', true)
  await vault.importFile(join(dir, name))
  const [row] = await vault.entries()
  assert.equal(row.name, name)
  const stored = join(root, row.id + '.entry'),
    encrypted = await readFile(stored)
  assert.equal(encrypted.includes(name), false)
  assert.equal(encrypted.includes(body), false)
  vault.lock()
  await assert.rejects(vault.exportBytes(row.id))
  const reopened = new PrivateVault(root)
  await assert.rejects(reopened.unlock('wrong-password', false))
  await assert.rejects(reopened.unlock('another-password', true))
  await reopened.unlock('test-passphrase', false)
  assert.equal((await reopened.exportBytes(row.id)).toString(), body)
  await assert.rejects(reopened.remove('../vault-v1'))
  encrypted[encrypted.length - 1] ^= 1
  await writeFile(stored, encrypted)
  await assert.rejects(reopened.exportBytes(row.id))
  encrypted[6] ^= 1
  await writeFile(stored, encrypted)
  await assert.rejects(reopened.entries())
  await reopened.remove(row.id)
  assert.deepEqual(await reopened.entries(), [])
})
