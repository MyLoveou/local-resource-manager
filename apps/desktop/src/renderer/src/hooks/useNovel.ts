/** 小说阅读：目录、清理规则、进度与本章改写。 */
import { ref } from 'vue'
import {
  createNovelRule,
  deleteNovelRule,
  getNovel,
  getNovelProgress,
  listNovelRules,
  previewNovelRules,
  resetNovelChapter,
  saveNovelChapter,
  saveNovelProgress,
  updateNovelRule,
  type NovelBook,
  type NovelChapter,
  type NovelProgress,
  type NovelRule,
  type NovelRuleInput,
  type NovelPreview,
} from '@/infrastructure/http/novels'
import { mapHttpError } from '@/application/notify/mapHttpError'

export type { NovelChapter, NovelProgress, NovelRule } from '@/infrastructure/http/novels'

export function useNovel() {
  const book = ref<NovelBook | null>(null)
  const loading = ref(true)
  const error = ref('')
  const saving = ref(false)
  const rules = ref<NovelRule[]>([])
  const progress = ref<NovelProgress | null>(null)

  async function load(resourceId: number): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      book.value = await getNovel(resourceId)
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
    } finally {
      loading.value = false
    }
  }

  async function saveChapter(
    resourceId: number,
    index: number,
    content: string,
    title?: string | null,
  ): Promise<NovelChapter | null> {
    saving.value = true
    try {
      const chapter = await saveNovelChapter(resourceId, index, { content, title })
      const target = book.value?.chapters.find((item) => item.index === index)
      if (target) {
        target.content = chapter.content
        target.title = chapter.title
      }
      return chapter
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
      return null
    } finally {
      saving.value = false
    }
  }

  async function resetChapter(resourceId: number, index: number): Promise<NovelChapter | null> {
    saving.value = true
    try {
      const chapter = await resetNovelChapter(resourceId, index)
      const target = book.value?.chapters.find((item) => item.index === index)
      if (target) {
        target.content = chapter.content
        target.title = chapter.title
      }
      return chapter
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
      return null
    } finally {
      saving.value = false
    }
  }

  async function loadRules(): Promise<void> {
    try {
      rules.value = await listNovelRules()
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
    }
  }

  async function addRule(body: NovelRuleInput): Promise<NovelRule | null> {
    try {
      const rule = await createNovelRule(body)
      rules.value = [...rules.value, rule]
      return rule
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
      return null
    }
  }

  async function editRule(ruleId: number, body: Partial<NovelRuleInput>): Promise<boolean> {
    try {
      const rule = await updateNovelRule(ruleId, body)
      rules.value = rules.value.map((item) => (item.id === ruleId ? rule : item))
      return true
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
      return false
    }
  }

  async function removeRule(ruleId: number): Promise<boolean> {
    try {
      await deleteNovelRule(ruleId)
      rules.value = rules.value.filter((item) => item.id !== ruleId)
      return true
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
      return false
    }
  }

  async function preview(
    resourceId: number,
    rule?: NovelRuleInput | null,
  ): Promise<NovelPreview | null> {
    try {
      return await previewNovelRules(resourceId, rule)
    } catch (caught) {
      error.value = mapHttpError(caught).description ?? ''
      return null
    }
  }

  async function loadProgress(resourceId: number): Promise<void> {
    try {
      progress.value = await getNovelProgress(resourceId)
    } catch {
      progress.value = null
    }
  }

  async function saveProgress(resourceId: number, next: NovelProgress): Promise<void> {
    progress.value = next
    try {
      progress.value = await saveNovelProgress(resourceId, next)
    } catch {
      // 进度保存失败不打断阅读。
    }
  }

  return {
    book,
    loading,
    error,
    saving,
    rules,
    progress,
    load,
    saveChapter,
    resetChapter,
    loadRules,
    addRule,
    editRule,
    removeRule,
    preview,
    loadProgress,
    saveProgress,
  }
}
