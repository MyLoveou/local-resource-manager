import { ref } from 'vue'
import {
  createNovelAnnotation,
  deleteNovelAnnotation,
  getOcrEngine,
  listNovelAnnotations,
  runNovelOcr,
  type NovelAnnotation,
  type NovelOcrResult,
  type OcrEngine,
} from '@/infrastructure/http/novels'

export function useNovelAnnotations(resourceId: () => number) {
  const annotationOpen = ref(false)
  const annotationsOpen = ref(false)
  const annotations = ref<NovelAnnotation[]>([])
  const annotationNote = ref('')
  const annotationBusy = ref(false)
  const selection = ref<{
    chapterIndex: number
    paragraphIndex: number
    startOffset: number
    endOffset: number
    text: string
  } | null>(null)
  const ocrOpen = ref(false)
  const ocrLoading = ref(false)
  const ocr = ref<OcrEngine | null>(null)
  const ocrExtractOpen = ref(false)
  const ocrExtracting = ref(false)
  const ocrLanguage = ref('chi_sim')
  const ocrResult = ref<NovelOcrResult | null>(null)
  const ocrError = ref('')

  function onSelectText(): void {
    const sel = window.getSelection()
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return
    const range = sel.getRangeAt(0)
    const startEl =
      range.startContainer.nodeType === Node.TEXT_NODE
        ? range.startContainer.parentElement?.closest<HTMLElement>('.reader__paragraph')
        : (range.startContainer as HTMLElement).closest<HTMLElement>('.reader__paragraph')
    const endEl =
      range.endContainer.nodeType === Node.TEXT_NODE
        ? range.endContainer.parentElement?.closest<HTMLElement>('.reader__paragraph')
        : (range.endContainer as HTMLElement).closest<HTMLElement>('.reader__paragraph')
    if (!startEl || !endEl || startEl !== endEl) return
    const pre = range.cloneRange()
    pre.selectNodeContents(startEl)
    pre.setEnd(range.startContainer, range.startOffset)
    const startOffset = pre.toString().length
    const text = range.toString()
    if (!text.trim()) return
    selection.value = {
      chapterIndex: Number(startEl.dataset.chapter),
      paragraphIndex: Number(startEl.dataset.paragraph),
      startOffset,
      endOffset: startOffset + text.length,
      text,
    }
  }

  async function loadAnnotations(): Promise<void> {
    if (!Number.isFinite(resourceId())) return
    annotations.value = await listNovelAnnotations(resourceId())
  }

  async function saveAnnotation(): Promise<void> {
    if (!selection.value || annotationBusy.value) return
    annotationBusy.value = true
    try {
      await createNovelAnnotation(resourceId(), {
        chapter_index: selection.value.chapterIndex,
        paragraph_index: selection.value.paragraphIndex,
        start_offset: selection.value.startOffset,
        end_offset: selection.value.endOffset,
        text: selection.value.text,
        note: annotationNote.value,
      })
      annotationOpen.value = false
      annotationNote.value = ''
      selection.value = null
      await loadAnnotations()
    } finally {
      annotationBusy.value = false
    }
  }

  async function removeAnnotation(id: number): Promise<void> {
    await deleteNovelAnnotation(resourceId(), id)
    await loadAnnotations()
  }

  async function loadOcr(): Promise<void> {
    ocrLoading.value = true
    try {
      ocr.value = await getOcrEngine()
    } finally {
      ocrLoading.value = false
    }
  }

  function openOcrEngine(): void {
    ocrOpen.value = true
    void loadOcr()
  }

  function downloadOcr(): void {
    const url = ocr.value?.downloadUrl
    if (!url) return
    const bridge = window.electron as typeof window.electron & {
      shell?: { openExternal?: (url: string) => Promise<void> }
    }
    void bridge?.shell?.openExternal?.(url)
  }

  function openOcrExtract(): void {
    ocrExtractOpen.value = true
    ocrError.value = ''
    if (!ocr.value) void loadOcr()
  }

  async function extractOcrText(): Promise<void> {
    if (ocrExtracting.value) return
    ocrExtracting.value = true
    ocrError.value = ''
    try {
      ocrResult.value = await runNovelOcr(resourceId(), {
        language: ocrLanguage.value,
        maxPages: 10,
      })
    } catch (error) {
      ocrResult.value = null
      ocrError.value = error instanceof Error ? error.message : String(error)
    } finally {
      ocrExtracting.value = false
    }
  }

  return {
    annotationOpen,
    annotationsOpen,
    annotations,
    annotationNote,
    annotationBusy,
    selection,
    ocrOpen,
    ocrLoading,
    ocr,
    ocrExtractOpen,
    ocrExtracting,
    ocrLanguage,
    ocrResult,
    ocrError,
    onSelectText,
    loadAnnotations,
    saveAnnotation,
    removeAnnotation,
    loadOcr,
    openOcrEngine,
    downloadOcr,
    openOcrExtract,
    extractOcrText,
  }
}
