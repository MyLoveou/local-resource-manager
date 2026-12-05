import { createCipheriv, createDecipheriv, randomBytes, randomUUID, scrypt } from 'node:crypto'
import { link, mkdir, open, readFile, readdir, rename, rm, writeFile } from 'node:fs/promises'
import { basename, join } from 'node:path'

const limit = 64 * 1024 * 1024
const marker = Buffer.from('sm-vault-v1')
const derive = (password: string, salt: Buffer) =>
  new Promise<Buffer>((resolve, reject) =>
    scrypt(password, salt, 32, { N: 32768, maxmem: limit }, (err, key) =>
      err ? reject(err) : resolve(key),
    ),
  )

function seal(key: Buffer, plain: Buffer, context: string): Buffer {
  const nonce = randomBytes(12)
  const cipher = createCipheriv('aes-256-gcm', key, nonce)
  cipher.setAAD(Buffer.from(context))
  const body = Buffer.concat([cipher.update(plain), cipher.final()])
  return Buffer.concat([nonce, cipher.getAuthTag(), body])
}

function unseal(key: Buffer, sealed: Buffer, context: string): Buffer {
  const cipher = createDecipheriv('aes-256-gcm', key, sealed.subarray(0, 12))
  cipher.setAAD(Buffer.from(context))
  cipher.setAuthTag(sealed.subarray(12, 28))
  return Buffer.concat([cipher.update(sealed.subarray(28)), cipher.final()])
}

export class PrivateVault {
  private key?: Buffer
  private epoch = 0
  private readonly root: string
  constructor(root: string) {
    this.root = root
  }
  private get header() {
    return join(this.root, 'vault-v1')
  }
  async state() {
    try {
      await readFile(this.header)
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') return 'new'
      throw error
    }
    return this.key ? 'open' : 'locked'
  }
  lock() {
    this.epoch++
    this.key?.fill(0)
    this.key = undefined
  }
  private session() {
    if (!this.key) throw new Error('vaultLocked')
    return this.key
  }
  async unlock(password: string, create: boolean) {
    this.lock()
    const epoch = this.epoch
    if (
      typeof password !== 'string' ||
      password.length > 1024 ||
      !password.length ||
      (create && password.length < 8)
    )
      throw new Error('vaultPasswordRule')
    await mkdir(this.root, { recursive: true, mode: 0o700 })
    const header = create ? randomBytes(16) : await readFile(this.header)
    const key = await derive(password, header.subarray(0, 16))
    try {
      if (epoch !== this.epoch) throw new Error('vaultLocked')
      if (create) {
        // Publish a complete header once, including when two instances create the vault.
        const temporary = join(this.root, randomUUID() + '.tmp')
        try {
          await writeFile(temporary, Buffer.concat([header, seal(key, marker, 'header')]), {
            flag: 'wx',
            mode: 0o600,
          })
          await link(temporary, this.header)
        } finally {
          await rm(temporary, { force: true })
        }
      } else if (!unseal(key, header.subarray(16), 'header').equals(marker))
        throw new Error('vaultUnlockFailed')
      if (epoch !== this.epoch) throw new Error('vaultLocked')
      this.key = key
    } finally {
      if (this.key !== key) key.fill(0)
    }
  }
  private file(id: string) {
    if (!/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(id))
      throw new Error('vaultInvalidEntry')
    return join(this.root, id + '.entry')
  }
  async importFile(path: string) {
    const key = this.session()
    const id = randomUUID()
    const file = await open(path, 'r')
    const target = this.file(id)
    try {
      const stat = await file.stat()
      if (!stat.isFile() || stat.size > limit) throw new Error('vaultFileLimit')
      const bytes = Buffer.alloc(stat.size)
      let offset = 0
      while (offset < bytes.length) {
        const { bytesRead } = await file.read(bytes, offset, bytes.length - offset, offset)
        if (!bytesRead) throw new Error('vaultFileChanged')
        offset += bytesRead
      }
      if ((await file.stat()).size !== stat.size) throw new Error('vaultFileChanged')
      if (this.session() !== key) throw new Error('vaultLocked')
      const meta = seal(
        key,
        Buffer.from(JSON.stringify({ name: basename(path), size: stat.size })),
        id + '/meta',
      )
      const prefix = Buffer.alloc(4)
      prefix.writeUInt32BE(meta.length)
      const encrypted = seal(key, bytes, id + '/body')
      bytes.fill(0)
      await writeFile(target + '.tmp', Buffer.concat([prefix, meta, encrypted]), {
        flag: 'wx',
        mode: 0o600,
      })
      if (this.session() !== key) throw new Error('vaultLocked')
      await rename(target + '.tmp', target)
    } finally {
      await file.close()
      await rm(target + '.tmp', { force: true })
    }
  }
  async entries() {
    const key = this.session()
    const rows: { id: string; name: string; size: number }[] = []
    for (const name of await readdir(this.root)) {
      if (!name.endsWith('.entry')) continue
      const id = name.slice(0, -6)
      const file = await open(this.file(id), 'r')
      try {
        const prefix = Buffer.alloc(4)
        await file.read(prefix, 0, 4, 0)
        const length = prefix.readUInt32BE()
        if (length < 28 || length > 8192) throw new Error('vaultInvalidEntry')
        const meta = Buffer.alloc(length)
        await file.read(meta, 0, length, 4)
        rows.push({ id, ...JSON.parse(unseal(key, meta, id + '/meta').toString()) })
      } finally {
        await file.close()
      }
    }
    if (this.session() !== key) throw new Error('vaultLocked')
    return rows
  }
  async exportBytes(id: string) {
    const key = this.session()
    const bytes = await readFile(this.file(id))
    if (this.session() !== key) throw new Error('vaultLocked')
    return unseal(key, bytes.subarray(4 + bytes.readUInt32BE()), id + '/body')
  }
  async remove(id: string) {
    this.session()
    await rm(this.file(id))
  }
}
