/**
 * 资源卡片的跨组件编辑意图。
 *
 * 编辑草稿与保存逻辑由 InfoPanel 持有；卡片只登记「想编辑哪个资源」，
 * 等 InfoPanel 完成异步加载与草稿同步后再打开现有编辑弹窗，避免复制一套草稿。
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useResourceEditIntentStore = defineStore('resourceEditIntent', () => {
  const pendingEditId = ref<number | null>(null)

  function requestEdit(resourceId: number): void {
    pendingEditId.value = resourceId
  }

  /** 只清理自己发起的请求，避免异步流程误清后来者的意图。 */
  function clearEdit(resourceId: number): void {
    if (pendingEditId.value === resourceId) pendingEditId.value = null
  }

  return { pendingEditId, requestEdit, clearEdit }
})
