import { ref, type Ref } from 'vue'
import { t } from '@/i18n'
import { notify } from '@/application/notify'
import { useLibraryStore } from '@/application/stores/library'
import { seedDemoLibrary } from '@/infrastructure/http'

/** 首页空态动作：用户主动导入示例素材或打开「图片 → 目录」导入向导。 */
export function useEmptyLibraryActions(): {
  seeding: Ref<boolean>
  seedDemo: () => Promise<void>
  openLocalImageFolder: () => void
} {
  const library = useLibraryStore()
  const seeding = ref(false)

  /** 只调用用户主动触发的种子接口，库中已有内容时后端不会写入。 */
  async function seedDemo(): Promise<void> {
    if (seeding.value) return
    seeding.value = true
    try {
      const result = await seedDemoLibrary()
      if (result.created > 0) {
        notify.toast.success(
          t('demoContentImported' /* i18n: 已导入 {count} 条示例素材 */, { count: result.created }),
        )
        library.invalidate({ resources: true, home: true })
      } else {
        notify.toast.info(t('demoContentAlreadyPresent' /* i18n: 库中已有内容，未导入示例素材 */))
      }
    } catch (err) {
      notify.fromError(err, { context: t('importDemoFailed' /* i18n: 导入示例素材失败 */) })
    } finally {
      seeding.value = false
    }
  }

  /** 复用顶栏 ImportWizard：直接停在「图片 → 目录」的来源步骤。 */
  function openLocalImageFolder(): void {
    window.dispatchEvent(
      new CustomEvent('sm:open-import', { detail: { type: 'image', sourceKind: 'directory' } }),
    )
  }

  return { seeding, seedDemo, openLocalImageFolder }
}
