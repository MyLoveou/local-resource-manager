import { existsSync } from 'node:fs'
import { join, resolve } from 'node:path'

const desktopDir = resolve(__dirname, '..')
const requiredArtifacts = ['out/main/index.js', 'out/renderer/index.html']

/** 在启动 Electron 前确认构建产物存在，缺失时给出明确的修复命令。 */
export default function globalSetup(): void {
  const missing = requiredArtifacts.filter((relative) => !existsSync(join(desktopDir, relative)))
  if (missing.length > 0) {
    throw new Error(
      `Electron e2e 需要 apps/desktop 的构建产物，缺少：${missing.join('、')}。` +
        '请先在仓库根目录运行 `pnpm --filter desktop build`。',
    )
  }
}
