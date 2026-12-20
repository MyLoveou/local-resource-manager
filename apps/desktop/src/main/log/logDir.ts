/**
 * 日志目录选择（纯逻辑，可单测）。
 *
 * `app.relaunch()` 会继承当前进程的环境变量：如果进程启动时把 LOG_DIR 写进 env，
 * 重启后的新进程会把它当成「外部指定」而一直沿用，统一根目录的日志就永远切不过去。
 * 所以这里只忽略一个特定的值——指向默认 userData 的 logs（即我们上一版自己写进去的），
 * 真正由用户/脚本显式指定的其它目录仍然优先。
 */
import { join, resolve } from 'path'

export interface LogDirInput {
  /** process.env.LOG_DIR */
  envDir?: string
  /** 统一根目录；null = 未启用 */
  appRoot: string | null
  /** 固定的默认 userData（指针目录） */
  bootstrapDir: string
  /** 开发态仓库 apps/logs；生产为 undefined */
  devRepoLogs?: string
  /** 默认 userData/logs */
  userDataLogs: string
}

export function pickLogDir(input: LogDirInput): string {
  const envDir = input.envDir?.trim()
  if (envDir && !(input.appRoot && samePath(envDir, join(input.bootstrapDir, 'logs')))) {
    return envDir
  }
  if (input.appRoot) return join(input.appRoot, 'logs')
  if (input.devRepoLogs) return input.devRepoLogs
  return input.userDataLogs
}

function samePath(a: string, b: string): boolean {
  const left = resolve(a)
  const right = resolve(b)
  return process.platform === 'win32' ? left.toLowerCase() === right.toLowerCase() : left === right
}
