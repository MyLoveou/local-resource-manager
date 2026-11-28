/**
 * 提示词工作台的「存档 / 导入导出」部分。
 *
 * 从 views/Prompts 抽出来：页面只保留标签库与暂存区，弹窗、文件输入、
 * 存档增删和导入导出都在这里，避免单文件继续膨胀。
 */
import { ref, type Ref } from 'vue'
import {
  createPromptSave,
  deletePromptSave,
  getPromptLibrary,
  type PromptLibrary,
  type PromptSave,
} from '@/infrastructure/http/prompts'
import { notify } from '@/application/notify'
import { shrinkImage, trimEnd, type PickedTag } from '@/domain/prompts/format'
import {
  downloadBackup,
  downloadLibrary,
  importBackup,
  importLibrary,
} from '@/domain/prompts/transfer'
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
  const saveOpen = ref(false)
  const saveTitle = ref('')
  const saving = ref(false)
  const draftImage = ref('')
  const fileInput = ref<HTMLInputElement | null>(null)
  const saveInput = ref<HTMLInputElement | null>(null)
  const libInput = ref<HTMLInputElement | null>(null)

  const transferOptions = [
    { label: t('a9817d7a2ad90f7a'), key: 'export-saves' },
    { label: t('b956c305a07120fd'), key: 'import-saves' },
    { label: t('fcd3dcd5650d4f42'), key: 'export-library' },
    { label: t('1e1e2aee4b3a7976'), key: 'import-library' },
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
      notify.toast.error(t('2034fef9ce258de4'))
    }
  }

  async function doExport(): Promise<void> {
    const count = await downloadBackup()
    notify.toast.success(count ? t('40b698c438b30cf6', { name1: count }) : t('2a83db4fb09d37c7'))
  }

  function onTransfer(key: string): void {
    if (key === 'export-saves') void doExport()
    else if (key === 'import-saves') saveInput.value?.click()
    else if (key === 'export-library') void doLibraryExport()
    else if (key === 'import-library') libInput.value?.click()
  }

  async function doLibraryExport(): Promise<void> {
    const count = await downloadLibrary().catch(() => -1)
    if (count < 0) notify.toast.error(t('95d744656ebd28bd'))
    else notify.toast.success(t('1354a99e59cc8723', { name1: count }))
  }

  async function onLibraryFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    try {
      notify.toast.success(await importLibrary(file))
      deps.library.value = await getPromptLibrary()
    } catch (error) {
      const detail = error instanceof Error ? error.message : ''
      notify.toast.error(detail ? t('bcbbdfbd11c06130', { name1: detail }) : t('4d62944039df8e42'))
    } finally {
      input.value = ''
    }
  }

  async function onImportFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    try {
      const result = await importBackup(file)
      if (!result.saves && !result.skipped) {
        notify.toast.warning(t('c31bd0d6b1c9d1fe'))
        return
      }
      notify.toast.success(
        t('f48648a1d276fddc', {
          name1: result.saves,
          name2: result.customTags,
          name3: result.customPresets,
          name4: result.skipped,
        }),
      )
      await deps.loadSaves()
    } catch (error) {
      const detail = error instanceof Error ? error.message : ''
      notify.toast.error(detail ? t('bcbbdfbd11c06130', { name1: detail }) : t('4d62944039df8e42'))
    } finally {
      input.value = ''
    }
  }

  async function doSave(): Promise<void> {
    const title =
      saveTitle.value.trim() || t('a7b3d28b330fff41', { name1: new Date().toLocaleString() })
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
      notify.toast.success(t('ad7ec2fa3f986672'))
      saveOpen.value = false
      saveTitle.value = ''
      draftImage.value = ''
      await deps.loadSaves()
    } catch (error) {
      const detail = error instanceof Error ? error.message : ''
      notify.toast.error(detail ? t('caa49335a13e8d8d', { name1: detail }) : t('cb16e56579b5d001'))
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
    deps.model.value = item.model
    // 用该存档自己的模型前缀清理，避免把前缀当成普通标签又拼一次
    const ownPrefix = trimEnd(deps.library.value?.models?.[item.model]?.prefix ?? '')
    deps.pos.value = parsePrompt(item.positive, ownPrefix)
    deps.neg.value = parsePrompt(item.negative, '')
    deps.tab.value = 'positive'
  }

  async function removeSave(id: number): Promise<void> {
    await deletePromptSave(id)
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
    removeSave,
  }
}
