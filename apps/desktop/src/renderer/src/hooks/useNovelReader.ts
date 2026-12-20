/** 小说阅读器状态：目录、样式、搜索、解析规则、原版模式与进度。 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useNovel, type NovelChapter } from '@/hooks/useNovel'
import { useNovelOcrPolling } from '@/hooks/useNovelOcrPolling'

export function useNovelReader(resourceId: () => number, readerOnly: () => boolean) {
  const {
    book,
    loading,
    error,
    saving,
    load,
    saveChapter,
    resetChapter,
    progress,
    loadProgress,
    saveProgress,
  } = useNovel()

  const current = ref(0)
  const customChapters = ref<NovelChapter[] | null>(null)
  const bodyRef = ref<HTMLElement | null>(null)
  const chapterRefs = new Map<number, HTMLElement>()
  const rulesOpen = ref(false)
  const rulesText = ref('')
  const preview = ref<{ count: number; titles: string[] } | null>(null)
  const settingsOpen = ref(false)
  const fontSize = ref(Number(localStorage.getItem('novel-font-size')) || 18)
  const lineHeight = ref(Number(localStorage.getItem('novel-line-height')) || 1.8)
  const fontFamily = ref(localStorage.getItem('novel-font-family') || 'serif')
  const themeName = ref(localStorage.getItem('novel-theme') || 'light')
  const width = ref(localStorage.getItem('novel-width') || 'medium')
  const searchOpen = ref(false)
  const query = ref('')
  const searched = ref(false)
  const replaceFrom = ref('')
  const replaceTo = ref('')
  const editorOpen = ref(false)
  const editorText = ref('')
  const mode = ref<'scroll' | 'page'>('scroll')
  const viewMode = ref<'text' | 'native'>('text')
  const initialLocator = ref<string | null>(null)
  const cleanRulesOpen = ref(false)
  let progressTimer: number | undefined
  const { ocrState, ocrPending, startOcrPoll, stopOcrPoll, retryOcr } = useNovelOcrPolling(
    book,
    resourceId,
    load,
  )

  const nativeAvailable = computed(
    () =>
      Boolean(book.value?.contentUrl) &&
      (book.value?.format === 'pdf' || book.value?.format === 'epub'),
  )
  const chapters = computed<NovelChapter[]>(
    () => customChapters.value ?? book.value?.chapters ?? [],
  )
  const chapter = computed(() => chapters.value[current.value] ?? null)
  const paragraphs = computed(() =>
    (chapter.value?.content ?? '')
      .split(/\n+/)
      .map((line) => line.trim())
      .filter(Boolean),
  )
  const scrollIndexes = ref<number[]>([0])
  const scrollChapters = computed<NovelChapter[]>(() =>
    scrollIndexes.value.map((index) => chapters.value[index]).filter(Boolean),
  )

  function paragraphsOf(index: number): string[] {
    return (chapters.value[index]?.content ?? '')
      .split(/\n+/)
      .map((line) => line.trim())
      .filter(Boolean)
  }

  function resetScrollChapters(): void {
    scrollIndexes.value = [current.value]
  }

  function onBodyScroll(): void {
    if (mode.value !== 'scroll') return
    const el = bodyRef.value
    if (!el) return
    if (el.scrollHeight - el.scrollTop - el.clientHeight > 600) return
    const last = scrollIndexes.value[scrollIndexes.value.length - 1] ?? current.value
    if (last >= chapters.value.length - 1) return
    const next = [last + 1, last + 2].filter((index) => index < chapters.value.length)
    scrollIndexes.value = [...scrollIndexes.value, ...next]
  }

  watch(current, resetScrollChapters)
  watch(chapters, resetScrollChapters)

  const bodyStyle = computed(() => ({
    fontSize: `${fontSize.value}px`,
    lineHeight: String(lineHeight.value),
    fontFamily:
      fontFamily.value === 'serif'
        ? 'var(--sm-font-serif, Georgia, "Songti SC", "SimSun", serif)'
        : 'var(--sm-font-sans, "PingFang SC", "Microsoft YaHei", sans-serif)',
  }))
  const results = computed<{ chapterIndex: number; title: string; snippet: string }[]>(() => {
    const needle = query.value.trim()
    if (!needle || !searched.value) return []
    const lower = needle.toLowerCase()
    const rows: { chapterIndex: number; title: string; snippet: string }[] = []
    for (const item of chapters.value) {
      const index = item.content.toLowerCase().indexOf(lower)
      if (index < 0) continue
      rows.push({
        chapterIndex: item.index,
        title: item.title,
        snippet: item.content.slice(Math.max(0, index - 18), index + needle.length + 30),
      })
      if (rows.length >= 100) break
    }
    return rows
  })

  function setChapterRef(index: number, el: unknown): void {
    if (el instanceof HTMLElement) chapterRefs.set(index, el)
  }

  function scrollActiveIntoView(): void {
    chapterRefs.get(current.value)?.scrollIntoView({ block: 'nearest' })
  }

  function saveTextProgress(index: number): void {
    const id = book.value?.resourceId
    if (id == null) return
    const total = Math.max(1, chapters.value.length)
    void saveProgress(id, {
      mode: 'text',
      locatorType: 'text',
      locator: `chapter:${index}`,
      percent: index / total,
    })
  }

  function go(index: number): void {
    const length = chapters.value.length
    if (!length) return
    const next = Math.min(Math.max(index, 0), length - 1)
    current.value = next
    if (viewMode.value === 'text') saveTextProgress(next)
    nextTick(() => {
      if (bodyRef.value) bodyRef.value.scrollTop = 0
      scrollActiveIntoView()
    })
  }

  function toggleMode(): void {
    mode.value = mode.value === 'scroll' ? 'page' : 'scroll'
    nextTick(() => {
      if (bodyRef.value) bodyRef.value.scrollTop = 0
    })
  }

  function pageBy(delta: number): void {
    const el = bodyRef.value
    if (!el) return
    el.scrollTop += delta * Math.max(120, el.clientHeight - 40)
  }

  function toggleView(): void {
    if (!nativeAvailable.value) return
    viewMode.value = viewMode.value === 'native' ? 'text' : 'native'
    if (viewMode.value === 'native') {
      initialLocator.value = null
    } else {
      saveTextProgress(current.value)
    }
  }

  function onNativeProgress(payload: {
    locatorType: 'pdf' | 'epub'
    locator: string
    percent: number
  }): void {
    const id = book.value?.resourceId
    if (id == null) return
    window.clearTimeout(progressTimer)
    progressTimer = window.setTimeout(() => {
      void saveProgress(id, {
        mode: 'native',
        locatorType: payload.locatorType,
        locator: payload.locator,
        percent: payload.percent,
      })
    }, 700)
  }

  function openWindow(): void {
    const id = resourceId()
    if (!Number.isFinite(id)) return
    const bridge = window.electron as typeof window.electron & {
      openReaderWindow?: (value: number) => Promise<void>
    }
    if (!bridge?.openReaderWindow) return
    void bridge.openReaderWindow(id)
  }

  function runSearch(): void {
    searched.value = true
  }

  function jumpTo(item: { chapterIndex: number; title: string; snippet: string }): void {
    go(item.chapterIndex)
    void nextTick(() => {
      const el = bodyRef.value
      if (!el) return
      const needle = query.value.trim()
      if (!needle) return
      for (const paragraph of el.querySelectorAll('p')) {
        if (paragraph.textContent?.includes(needle)) {
          paragraph.scrollIntoView({ block: 'center' })
          break
        }
      }
    })
  }

  function baseChapters(): NovelChapter[] {
    return chapters.value.map((item) => ({ ...item }))
  }

  async function replaceCurrent(): Promise<void> {
    const needle = replaceFrom.value
    if (!needle || !chapter.value) return
    const canPersist = customChapters.value === null
    const next = customChapters.value ?? baseChapters()
    const target = next.find((item) => item.index === current.value)
    if (!target) return
    const replaced = target.content.split(needle).join(replaceTo.value)
    if (replaced === target.content) return
    target.content = replaced
    if (canPersist) {
      const original = book.value?.chapters.find((item) => item.index === current.value)
      if (original) original.content = replaced
    } else {
      customChapters.value = next
    }
    replaceFrom.value = ''
    const id = book.value?.resourceId
    if (canPersist && id != null) {
      await saveChapter(id, current.value, replaced, chapter.value.title)
    }
  }

  async function resetCurrent(): Promise<void> {
    const id = book.value?.resourceId
    if (id == null) return
    const chapterValue = await resetChapter(id, current.value)
    if (chapterValue) customChapters.value = null
  }

  function openEditor(): void {
    editorText.value = chapter.value?.content ?? ''
    editorOpen.value = true
  }

  async function saveEditor(): Promise<void> {
    if (!chapter.value) return
    const canPersist = customChapters.value === null
    const next = customChapters.value ?? baseChapters()
    const target = next.find((item) => item.index === current.value)
    if (!target) return
    target.content = editorText.value
    if (canPersist) {
      const original = book.value?.chapters.find((item) => item.index === current.value)
      if (original) original.content = editorText.value
    } else {
      customChapters.value = next
    }
    editorOpen.value = false
    const id = book.value?.resourceId
    if (canPersist && id != null) {
      await saveChapter(id, current.value, editorText.value, chapter.value.title)
    }
  }

  function parseByRules(): NovelChapter[] {
    const base = book.value?.chapters ?? []
    const patterns = rulesText.value
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
    if (!patterns.length) return []
    let matcher: RegExp
    try {
      matcher = new RegExp(patterns.map((line) => `(?:${line})`).join('|'), 'gm')
    } catch {
      return []
    }
    const text = base.map((item) => `${item.title}\n${item.content}`).join('\n\n')
    const matches = [...text.matchAll(matcher)]
    return matches.map((match, index) => {
      const start = (match.index ?? 0) + match[0].length
      const end =
        index + 1 < matches.length ? (matches[index + 1].index ?? text.length) : text.length
      return {
        index,
        title: match[0].trim().slice(0, 160),
        content: text.slice(start, end).trim(),
      }
    })
  }

  function previewRule(): void {
    const parsed = parseByRules()
    preview.value = { count: parsed.length, titles: parsed.slice(0, 5).map((item) => item.title) }
  }

  function applyRules(): void {
    const parsed = parseByRules()
    if (!parsed.length) {
      preview.value = { count: 0, titles: [] }
      return
    }
    customChapters.value = parsed
    current.value = 0
    const id = resourceId()
    if (Number.isFinite(id)) localStorage.setItem(`novel-rules:${id}`, rulesText.value)
    preview.value = { count: parsed.length, titles: parsed.slice(0, 5).map((item) => item.title) }
  }

  async function reloadBook(): Promise<void> {
    const id = resourceId()
    if (Number.isFinite(id)) await load(id)
  }

  watch(book, async (value) => {
    if (!value) return
    const id = resourceId()
    const stored = Number.isFinite(id) ? localStorage.getItem(`novel-rules:${id}`) : null
    rulesText.value = stored ?? ''
    customChapters.value = null
    current.value = 0
    if (stored?.trim()) applyRules()
    if (!Number.isFinite(id)) return
    await loadProgress(id)
    const saved = progress.value
    if (saved?.mode === 'native' && nativeAvailable.value) {
      initialLocator.value = saved.locator
      viewMode.value = 'native'
      return
    }
    const match = /^chapter:(\d+)$/.exec(saved?.locator ?? '')
    if (match) go(Number(match[1]))
    if (ocrPending.value) startOcrPoll()
  })

  watch([fontSize, lineHeight, fontFamily, themeName, width], () => {
    localStorage.setItem('novel-font-size', String(fontSize.value))
    localStorage.setItem('novel-line-height', String(lineHeight.value))
    localStorage.setItem('novel-font-family', fontFamily.value)
    localStorage.setItem('novel-theme', themeName.value)
    localStorage.setItem('novel-width', width.value)
  })

  onMounted(() => {
    const id = resourceId()
    if (Number.isFinite(id)) void load(id)
  })

  onBeforeUnmount(() => {
    window.clearTimeout(progressTimer)
    stopOcrPoll()
  })

  return {
    book,
    loading,
    error,
    saving,
    current,
    chapters,
    scrollChapters,
    paragraphsOf,
    onBodyScroll,
    customChapters,
    chapter,
    paragraphs,
    bodyStyle,
    bodyRef,
    rulesOpen,
    rulesText,
    preview,
    settingsOpen,
    fontSize,
    lineHeight,
    fontFamily,
    themeName,
    width,
    searchOpen,
    query,
    searched,
    results,
    replaceFrom,
    replaceTo,
    editorOpen,
    editorText,
    mode,
    viewMode,
    initialLocator,
    cleanRulesOpen,
    ocrState,
    ocrPending,
    retryOcr,
    nativeAvailable,
    readerOnly,
    setChapterRef,
    go,
    toggleMode,
    pageBy,
    toggleView,
    onNativeProgress,
    openWindow,
    runSearch,
    jumpTo,
    replaceCurrent,
    resetCurrent,
    openEditor,
    saveEditor,
    previewRule,
    applyRules,
    reloadBook,
  }
}
