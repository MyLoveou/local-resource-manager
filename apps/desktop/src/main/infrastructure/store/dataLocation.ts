import { t } from '../../i18n'
/**
 * 数据目录位置（主进程侧持久化）。
 *
 * 数据库默认在 userData；迁移到别的盘后，这里记下新的数据目录，
 * 下次启动用它拼 `library.db` 的路径。文件必须放在 userData（ASCII 目录），
 * 否则换盘后连"新位置在哪"都找不到。
 */
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'fs'
import { dirname, isAbsolute, join } from 'path'
import { getBootstrapDir } from './appRoot'
const FILE_NAME = 'data-location.json'

/** 配置文件绝对路径（固定在默认 userData，不随统一根目录移动） */
export function dataLocationFile(): string {
  return join(getBootstrapDir(), FILE_NAME)
}

/** 读取已迁移的数据目录；没有配置或配置无效返回 null（走默认位置） */
export function loadDataRoot(): string | null {
  const file = dataLocationFile()
  if (!existsSync(file)) return null
  try {
    const parsed = JSON.parse(readFileSync(file, 'utf8')) as {
      dataRoot?: unknown
    }
    const root = typeof parsed.dataRoot === 'string' ? parsed.dataRoot.trim() : ''
    return root && isAbsolute(root) ? root : null
  } catch {
    return null
  }
}

/** 原子写入数据目录（先写临时文件再改名，断电不会留下半个 JSON） */
export function saveDataRoot(root: string): void {
  const value = root.trim()
  if (!value || !isAbsolute(value))
    throw new Error(t('dataDirectoryMustBeAnAbsolute' /* i18n: 数据目录必须是绝对路径 */))
  const file = dataLocationFile()
  mkdirSync(dirname(file), {
    recursive: true,
  })
  const tmp = `${file}.tmp`
  const payload = {
    dataRoot: value,
    updatedAt: new Date().toISOString(),
  }
  writeFileSync(tmp, `${JSON.stringify(payload, null, 2)}\n`, 'utf8')
  renameSync(tmp, file)
}
