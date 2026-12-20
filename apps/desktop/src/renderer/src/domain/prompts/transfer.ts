import { t } from '@/i18n'

/** 提示词存档的导出/导入：与界面无关，便于复用与测试。 */
export interface ImportResult {
  saves: number
  customTags: number
  customPresets: number
  skipped: number
}

/**
 * 传输端口：HTTP 实现由 hooks 注入，domain 不直接依赖 infrastructure。
 * 这样导出/导入逻辑仍可脱离 axios 单测，分层门禁也不会把 domain 判成 IO 层。
 */
export interface PromptTransferPort {
  exportPrompts: () => Promise<Record<string, unknown>>
  importPrompts: (payload: Record<string, unknown>) => Promise<ImportResult>
  exportPromptLibrary: () => Promise<Record<string, unknown>>
  importPromptLibrary: (payload: Record<string, unknown>) => Promise<{
    categories: number
    characters: number
    presets: number
    templates: number
    danbooru: number
    path: string
  }>
}

export function createPromptTransfer(port: PromptTransferPort) {
  async function downloadBackup(): Promise<number> {
    const payload = await port.exportPrompts()
    const blob = new Blob([JSON.stringify(payload, null, 1)], {
      type: 'application/json',
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `prompts-${new Date().toISOString().slice(0, 10)}.json`
    link.click()
    URL.revokeObjectURL(url)
    return Array.isArray(payload.saves) ? payload.saves.length : 0
  }

  async function importBackup(file: File): Promise<ImportResult> {
    const text = await file.text()
    const payload = JSON.parse(text) as Record<string, unknown>
    return port.importPrompts(payload)
  }

  /** 下载内置库（安装包不带数据时用它补给） */
  async function downloadLibrary(): Promise<number> {
    const payload = await port.exportPromptLibrary()
    const blob = new Blob([JSON.stringify(payload)], {
      type: 'application/json',
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `prompt-library-${new Date().toISOString().slice(0, 10)}.json`
    link.click()
    URL.revokeObjectURL(url)
    const categories = Array.isArray(payload.categories) ? payload.categories.length : 0
    const danbooru = Array.isArray(payload.danbooru) ? payload.danbooru.length : 0
    return categories + danbooru
  }

  async function importLibrary(file: File): Promise<string> {
    const text = await file.text()
    const payload = JSON.parse(text) as Record<string, unknown>
    const result = await port.importPromptLibrary(payload)
    return t(
      'builtInLibraryImportedCategoriesName1' /* i18n: 内置库已导入：分类 {name1} · 角色 {name2} · 预设 {name3} · 模板 {name4} · Danbooru {name5} */,
      {
        name1: result.categories,
        name2: result.characters,
        name3: result.presets,
        name4: result.templates,
        name5: result.danbooru,
      },
    )
  }

  return { downloadBackup, importBackup, downloadLibrary, importLibrary }
}
