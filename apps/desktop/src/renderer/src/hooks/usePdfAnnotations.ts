/** PDF page notes, kept beside the file so the PDF itself stays untouched. */
import { ref, watch, type Ref } from 'vue'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import {
  createPdfAnnotation,
  deletePdfAnnotation,
  listPdfAnnotations,
  type PdfAnnotation,
} from '@/infrastructure/http'

export function usePdfAnnotations(resourceId: Ref<number>, open: Ref<boolean>) {
  const items = ref<PdfAnnotation[]>([])
  const loading = ref(false)
  const busy = ref(false)

  async function load(): Promise<void> {
    if (!open.value || resourceId.value <= 0) return
    loading.value = true
    try {
      items.value = await listPdfAnnotations(resourceId.value)
    } catch {
      notify.toast.error(t('pdfAnnotationLoadFailed' /* i18n: PDF 批注加载失败 */))
    } finally {
      loading.value = false
    }
  }

  async function add(page: number, note: string): Promise<void> {
    const text = note.trim()
    if (!text || busy.value || resourceId.value <= 0) return
    busy.value = true
    try {
      const created = await createPdfAnnotation(resourceId.value, page, text)
      items.value = [...items.value, created].sort((a, b) => a.page - b.page)
    } catch {
      notify.toast.error(t('pdfAnnotationFailed' /* i18n: PDF 批注保存失败 */))
    } finally {
      busy.value = false
    }
  }

  async function remove(id: number): Promise<void> {
    if (busy.value || resourceId.value <= 0) return
    busy.value = true
    try {
      await deletePdfAnnotation(resourceId.value, id)
      items.value = items.value.filter((item) => item.id !== id)
    } catch {
      notify.toast.error(t('pdfAnnotationDeleteFailed' /* i18n: PDF 批注删除失败 */))
    } finally {
      busy.value = false
    }
  }

  watch([resourceId, open], () => void load(), { immediate: true })

  return { items, loading, busy, load, add, remove }
}
