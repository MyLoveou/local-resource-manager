/** 浏览视图选项（跨分区共享，持久化） */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { normalizeBrowserLayout, type BrowserLayout } from '@/domain/viewLayout'

export const useViewOptionsStore = defineStore(
  'viewOptions',
  () => {
    /** 主库列表是否显示已加入合集的资源 */
    const includeCollected = ref(false)
    /** 资源浏览器布局：visual 沿用能力分支（网格/瀑布流），compact 为紧凑单列 */
    const layout = ref<BrowserLayout>('visual')

    function setIncludeCollected(value: boolean): void {
      includeCollected.value = value
    }

    function setLayout(value: BrowserLayout): void {
      layout.value = normalizeBrowserLayout(value)
    }

    return { includeCollected, layout, setIncludeCollected, setLayout }
  },
  {
    persist: {
      pick: ['includeCollected', 'layout'],
      afterHydrate: ({ store }) => {
        store.layout = normalizeBrowserLayout(store.layout)
      },
    },
  },
)
