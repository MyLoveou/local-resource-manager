import { ref, type Ref } from 'vue'
import { t } from '@/i18n'
import { useMessage } from 'naive-ui'
import { patchResource } from '@/infrastructure/http'
import type { Resource } from '@/domain'

export function useSeriesEdit(resource: Ref<Resource | null>, reload: () => Promise<void>) {
  const message = useMessage()
  const editOpen = ref(false)
  const editTitle = ref('')
  const editSynopsis = ref('')
  const saving = ref(false)

  function openEdit(): void {
    editTitle.value = resource.value?.title ?? ''
    editSynopsis.value = resource.value?.synopsis ?? ''
    editOpen.value = true
  }

  async function saveEdit(): Promise<void> {
    const id = resource.value?.id
    if (id == null) return
    saving.value = true
    try {
      await patchResource(id, {
        title: editTitle.value.trim(),
        synopsis: editSynopsis.value.trim(),
      })
      editOpen.value = false
      message.success(t('seriesInfoSaved' /* i18n: 系列资料已保存 */))
      await reload()
    } catch (error) {
      message.error(
        error instanceof Error ? error.message : t('operationFailed' /* i18n: 操作失败 */),
      )
    } finally {
      saving.value = false
    }
  }

  return { editOpen, editTitle, editSynopsis, saving, openEdit, saveEdit }
}
