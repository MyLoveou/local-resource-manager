/**
 * 应用根目录：把数据、日志、Electron 缓存收进同一个目录（root.json 指针）。
 *
 * 指针必须放在固定的默认 userData：如果它也放进根目录，根目录被搬走后
 * 程序就再也找不到它。启用后：
 *   <root>/library.db, library/, models/, backups/, downloads/   ← 数据
 *   <root>/logs                                                  ← 日志
 *   <root>/cache                                                 ← Electron userData
 */
import { app } from 'electron'
import { mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'fs'
import { join } from 'path'
import { ROOT_FILE, parseRootConfig } from './appRootLayout'

let bootstrapDir: string | null = null
let activeRoot: string | null = null

/**
 * 必须在任何 app.setPath 之前、app ready 之前调用一次。
 * 返回统一根目录；未启用返回 null（保持系统默认布局）。
 */
export function initAppRoot(defaultUserData: string): string | null {
  bootstrapDir = defaultUserData
  const root = readRootFile()
  if (!root) return null
  activeRoot = root
  try {
    mkdirSync(join(root, 'cache'), { recursive: true })
  } catch {
    // 盘没挂上时不要在这里崩：启动检查会用更明确的弹窗退出
  }
  app.setPath('userData', join(root, 'cache'))
  app.setPath('sessionData', join(root, 'cache'))
  try {
    app.setPath('crashDumps', join(root, 'cache', 'crash'))
  } catch {
    // crashDumps 是可选路径，部分平台/版本不支持就算了
  }
  return root
}

export function getAppRoot(): string | null {
  return activeRoot
}

/** 固定的默认 userData（指针文件所在目录） */
export function getBootstrapDir(): string {
  if (!bootstrapDir) throw new Error('app root is not initialized')
  return bootstrapDir
}

export function bootstrapFile(): string {
  return join(getBootstrapDir(), ROOT_FILE)
}

export function readRootFile(): string | null {
  if (!bootstrapDir) return null
  try {
    return parseRootConfig(readFileSync(bootstrapFile(), 'utf8'))
  } catch {
    return null
  }
}

/** 原子写入指针，断电不会留下半个 JSON */
export function writeRootFile(root: string): void {
  const file = bootstrapFile()
  const tmp = `${file}.tmp`
  const payload = { root, updatedAt: new Date().toISOString() }
  writeFileSync(tmp, `${JSON.stringify(payload, null, 2)}\n`, 'utf8')
  renameSync(tmp, file)
}

export function clearRootFile(): void {
  rmSync(bootstrapFile(), { force: true })
}
