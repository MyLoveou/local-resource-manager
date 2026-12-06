import { computed, ref, type Ref } from 'vue'
import { t } from '@/i18n'
import {
  openAny,
  openLaunchOrPrimary,
  openPrimaryWithOther,
  revealInFolder,
} from '@/infrastructure/shell/openLibraryFile'
import type { Resource } from '@/domain'
import type { CaptureInfoPanelSelection } from './useInfoPanelSelection'

export function useShellActions(deps: {
  captureSelection: CaptureInfoPanelSelection
  resource: Ref<Resource | null>
  errorMessage: Ref<string>
}) {
  const shellBusy = ref(false)
  const isWork = computed(() => deps.resource.value?.type === 'work_directory')

  async function runShell(action: (row: Resource | null) => Promise<string | null>): Promise<void> {
    const target = deps.captureSelection()
    if (!target) return
    shellBusy.value = true
    deps.errorMessage.value = ''
    try {
      const message = await action(target.resource)
      if (message && target.isCurrent()) deps.errorMessage.value = message
    } catch (error) {
      if (target.isCurrent()) deps.errorMessage.value = t('failedToOpen' /* i18n: 打开失败 */)
      console.error(error)
    } finally {
      shellBusy.value = false
    }
  }

  function onReveal(): void {
    void runShell(revealInFolder)
  }

  function onOpenDefault(): void {
    void runShell(isWork.value ? openAny : openLaunchOrPrimary)
  }

  function onOpenWith(): void {
    void runShell(openPrimaryWithOther)
  }

  return { shellBusy, onReveal, onOpenDefault, onOpenWith }
}
