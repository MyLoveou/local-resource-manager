/**
 * 提示词工作台的「存档 / 导入导出」部分。
 *
 * 从 views/Prompts 抽出来：页面只保留标签库与暂存区，弹窗、文件输入、
 * 存档增删和导入导出都在这里，避免单文件继续膨胀。
 */
import { ref, type Ref } from 'vue'
import {
  copyPromptSave,
  createPromptSave,
  deletePromptSave,
  exportPromptLibrary,
  exportPrompts,
  getPromptLibrary,
  importPromptLibrary,
  importPrompts,
  patchPromptSave,
  type PromptLibrary,
  type PromptSave,
} from '@/infrastructure/http/prompts'
import { notify } from '@/application/notify'
import { formatLocaleDateTime } from '@/domain/datetime'
import { shrinkImage, trimEnd, type PickedTag } from '@/domain/prompts/format'
import { createPromptTransfer } from '@/domain/prompts/transfer'
import { t } from '@/i18n'

export function usePromptTransfer(deps: {
  model: Ref<string>
  tab: Ref<'positive' | 'negative'>
  pos: Ref<PickedTag[]>
  neg: Ref<PickedTag[]>
  positive: Ref<string>
  negative: Ref<string>
  saves: Ref<PromptSave[]>
  library: Ref<PromptLibrary | null>
  loadSaves: () => Promise<void>
}) {
  const promptTransfer = createPromptTransfer({
    exportPrompts,
    importPrompts,
    exportPromptLibrary,
    importPromptLibrary,
  })
  const saveOpen = ref(false)
  const saveTitle = ref('')
  const saving = ref(false)
  const draftImage = ref('')
  const fileInput = ref<HTMLInputElement | null>(null)
  const saveInput = ref<HTMLInputElement | null>(null)
  const libInput = ref<HTMLInputElement | null>(null)

  const transferOptions = [
    { label: t('exportArchive' /* i18n: 导出存档 */), key: 'export-saves' },
    { label: t('importArchive' /* i18n: 导入存档 */), key: 'import-saves' },
    { label: t('exportBuiltInLibrary' /* i18n: 导出内置库 */), key: 'export-library' },
    { label: t('importBuiltInLibrary' /* i18n: 导入内置库 */), key: 'import-library' },
  ]

  function pickImage(): void {
    fileInput.value?.click()
  }

  async function onPickImage(event: Event): Promise<void> {
    const file = (event.target as HTMLInputElement).files?.[0]
    if (!file) return
    try {
      draftImage.value = await shrinkImage(file)
    } catch {
      notify.toast.error(t('imageProcessingFailed' /* i18n: 图片处理失败 */))
    }
  }

  async function doExport(): Promise<void> {
    const count = await promptTransfer.downloadBackup()
    notify.toast.success(
      count
        ? t('exportedName1ArchiveEntries' /* i18n: 已导出 {name1} 条存档 */, { name1: count })
        : t('noArchivesToExport' /* i18n: 当前没有存档可导出 */),
    )
  }

  function onTransfer(key: string): void {
    if (key === 'export-saves') void doExport()
    else if (key === 'import-saves') saveInput.value?.click()
    else if (key === 'export-library') void doLibraryExport()
    else if (key === 'import-library') libInput.value?.click()
  }

  async function doLibraryExport(): Promise<void> {
    const count = await promptTransfer.downloadLibrary().catch(() => -1)
    if (count < 0) notify.toast.error(t('failedToExportBuiltInLibrary' /* i18n: 内置库导出失败 */))
    else
      notify.toast.success(
        t('exportedBuiltInLibraryName1Items' /* i18n: 已导出内置库（{name1} 项） */, {
          name1: count,
        }),
      )
  }

  async function onLibraryFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    try {
      notify.toast.success(await promptTransfer.importLibrary(file))
      deps.library.value = await getPromptLibrary()
    } catch (error) {
      const detail = error instanceof Error ? error.message : ''
      notify.toast.error(
        detail
          ? t('importFailedName1' /* i18n: 导入失败：{name1} */, { name1: detail })
          : t('importFailed' /* i18n: 导入失败 */),
      )
    } finally {
      input.value = ''
    }
  }

  async function onImportFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    try {
      const result = await promptTransfer.importBackup(file)
      if (!result.saves && !result.skipped) {
        notify.toast.warning(
          t('theFileContainsNoImportableArchives' /* i18n: 文件里没有可导入的存档 */),
        )
        return
      }
      notify.toast.success(
        t(
          'importCompleteArchivesName1TagsName2' /* i18n: 导入完成：存档 {name1} · 标签 {name2} · 预设 {name3}（跳过 {name4}） */,
          {
            name1: result.saves,
            name2: result.customTags,
            name3: result.customPresets,
            name4: result.skipped,
          },
        ),
      )
      await deps.loadSaves()
    } catch (error) {
      const detail = error instanceof Error ? error.message : ''
      notify.toast.error(
        detail
          ? t('importFailedName1' /* i18n: 导入失败：{name1} */, { name1: detail })
          : t('importFailed' /* i18n: 导入失败 */),
      )
    } finally {
      input.value = ''
    }
  }

  async function doSave(): Promise<void> {
    const title =
      saveTitle.value.trim() ||
      t('promptName1' /* i18n: 提示词 {name1} */, { name1: formatLocaleDateTime(new Date()) })
    saving.value = true
    try {
      await createPromptSave({
        title,
        model: deps.model.value,
        positive: deps.positive.value,
        negative: deps.negative.value,
        tags: deps.pos.value.map((item) => item.en),
        image_data: draftImage.value || undefined,
      })
      notify.toast.success(t('saved' /* i18n: 已保存 */))
      saveOpen.value = false
      saveTitle.value = ''
      draftImage.value = ''
      await deps.loadSaves()
    } catch (error) {
      const detail = error instanceof Error ? error.message : ''
      notify.toast.error(
        detail
          ? t('saveFailedName1' /* i18n: 保存失败：{name1} */, { name1: detail })
          : t('saveFailed' /* i18n: 保存失败 */),
      )
    } finally {
      saving.value = false
    }
  }

  /** 解析一条已保存的提示词：去掉模型前缀、还原 (tag:1.2) 权重、去重。 */
  function parsePrompt(text: string, head: string): PickedTag[] {
    let body = text.trim()
    if (head && body.startsWith(head)) {
      body = body.slice(head.length).replace(/^[\s,，]+/, '')
    }
    const seen = new Set<string>()
    const result: PickedTag[] = []
    for (const part of body.split(',')) {
      const piece = part.trim()
      if (!piece) continue
      const weighted = piece.match(/^\((.*):([\d.]+)\)$/)
      const en = weighted ? weighted[1].trim() : piece
      if (!en || seen.has(en)) continue
      seen.add(en)
      result.push({ en, zh: '', weight: weighted ? Number(weighted[2]) : 1 })
    }
    return result
  }

  function loadSave(item: PromptSave): void {
    loadPrompt(item)
  }

  /** 载入一条提示词文本（存档 / 历史共用）：按该记录自己的模型前缀清洗正向。 */
  function loadPrompt(item: { model: string; positive: string; negative: string }): void {
    deps.model.value = item.model
    // 用该记录自己的模型前缀清理，避免把前缀当成普通标签又拼一次
    const ownPrefix = trimEnd(deps.library.value?.models?.[item.model]?.prefix ?? '')
    deps.pos.value = parsePrompt(item.positive, ownPrefix)
    deps.neg.value = parsePrompt(item.negative, '')
    deps.tab.value = 'positive'
  }

  /** 把自定义预设的 tags_text 按逗号拆开，去重后追加到正向。 */
  function applyPreset(text: string): void {
    const existing = new Set(deps.pos.value.map((item) => item.en))
    for (const tag of parsePrompt(text, '')) {
      if (existing.has(tag.en)) continue
      existing.add(tag.en)
      deps.pos.value.push(tag)
    }
    deps.tab.value = 'positive'
  }

  async function removeSave(id: number): Promise<void> {
    await deletePromptSave(id)
    await deps.loadSaves()
  }

  async function copySave(id: number): Promise<void> {
    await copyPromptSave(id)
    await deps.loadSaves()
  }

  async function pinSave(item: PromptSave): Promise<void> {
    await patchPromptSave(item.id, { favorite: !item.favorite })
    await deps.loadSaves()
  }

  return {
    saveOpen,
    saveTitle,
    saving,
    draftImage,
    fileInput,
    saveInput,
    libInput,
    transferOptions,
    pickImage,
    onPickImage,
    onTransfer,
    onLibraryFile,
    onImportFile,
    doSave,
    loadSave,
    loadPrompt,
    applyPreset,
    removeSave,
    copySave,
    pinSave,
  }
}
