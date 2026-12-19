/**
 * 启动时 userData 目录解析（纯逻辑，不依赖 electron，方便单测）。
 *
 * 默认：打包态固定为 <appData>/local-resource-manager（ASCII，不随中文 productName
 * 漂移）；开发态沿用 Electron 提供的 userData。SM_USER_DATA_DIR（绝对路径）可显式
 * 覆盖，供自动化/隔离测试把 userData、root.json、日志与默认 DB 全部指到临时目录。
 */
import { isAbsolute, join, resolve } from 'path'

export const USER_DATA_DIR_ENV = 'SM_USER_DATA_DIR'

export interface UserDataDirInput {
  packaged: boolean
  /** process.env.SM_USER_DATA_DIR；未设置或空串视作未启用 */
  override?: string
  /** app.getPath('appData')；仅无显式覆盖的打包态会查询 */
  getAppData: () => string
  /** app.getPath('userData')；仅无显式覆盖的开发态会查询 */
  getUserData: () => string
}

export interface UserDataDirDecision {
  dir: string
  /** true：调用方需 app.setPath('userData', dir) 才生效（打包态固定路径或显式覆盖） */
  apply: boolean
}

export function resolveUserDataDir(input: UserDataDirInput): UserDataDirDecision {
  const override = input.override?.trim()
  if (override) {
    if (!isAbsolute(override)) {
      throw new Error(`${USER_DATA_DIR_ENV} must be an absolute path: ${override}`)
    }
    return { dir: resolve(override), apply: true }
  }
  if (input.packaged) {
    return { dir: join(input.getAppData(), 'local-resource-manager'), apply: true }
  }
  return { dir: input.getUserData(), apply: false }
}
