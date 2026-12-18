/** 设置弹窗读取设置快照：打开时拉取，失败时给出 toast。 */
import { ref } from 'vue'
import { notify } from '@/application/notify'
import { getSettings, type SettingsView } from '@/infrastructure/http/settings'
import { t } from '@/i18n'

export type { SettingsView } from '@/infrastructure/http/settings'

export function useSettingsView() {
  const view = ref<SettingsView | null>(null)

  async function load(): Promise<void> {
    try {
      view.value = await getSettings()
    } catch (error) {
      notify.fromError(error, {
        context: t('readSettings' /* i18n: 读取设置 */),
      })
    }
  }

  return { view, load }
}
