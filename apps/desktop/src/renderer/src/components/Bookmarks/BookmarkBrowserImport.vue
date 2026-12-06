<template>
  <n-modal
    v-model:show="show"
    preset="card"
    style="width: min(560px, 92vw)"
    :title="t('browserImport' /* i18n: 从浏览器导入 */)"
  >
    <p class="workspace-excerpt">
      {{
        t(
          'browserImportHint' /* i18n: 直接读取本机 Chrome、Edge、Firefox 的书签，不会修改浏览器数据。 */,
        )
      }}
    </p>
    <n-list v-if="sources.length" bordered>
      <n-list-item v-for="source in sources" :key="source.id">
        <strong>{{ source.browser }}</strong>
        <span class="workspace-excerpt"> · {{ source.profile }}</span>
        <template #suffix>
          <n-space>
            <span class="sm-hint">{{ source.count }}</span>
            <n-button
              size="small"
              type="primary"
              :loading="importing === source.id"
              @click="runImport(source.id)"
            >
              {{ t('import' /* i18n: 导入 */) }}
            </n-button>
          </n-space>
        </template>
      </n-list-item>
    </n-list>
    <n-empty v-else :description="t('browserImportEmpty' /* i18n: 没有找到可读取的浏览器书签 */)" />
  </n-modal>
</template>

<script setup lang="ts">
import { watch } from 'vue'
import { NButton, NEmpty, NList, NListItem, NModal, NSpace, useMessage } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import { useBookmarkBrowserImport } from '@/hooks/useBookmarkBrowserImport'

const show = defineModel<boolean>('show', { required: true })
const emit = defineEmits<{ imported: [] }>()
const { t } = useI18n()
const message = useMessage()
const { sources, importing, load: loadSources, importSource } = useBookmarkBrowserImport()

async function load() {
  try {
    await loadSources()
  } catch (e) {
    message.error(e instanceof Error ? e.message : t('operationFailed' /* i18n: 操作失败 */))
  }
}

async function runImport(sourceId: string) {
  try {
    const result = await importSource(sourceId)
    if (!result) return
    message.success(
      t('bookmarkImported' /* i18n: 导入完成：新增 {added}，跳过 {skipped} */, {
        added: result.added,
        skipped: result.skipped,
      }),
    )
    emit('imported')
    show.value = false
  } catch (e) {
    message.error(e instanceof Error ? e.message : t('operationFailed' /* i18n: 操作失败 */))
  }
}

watch(show, (open) => {
  if (open) void load()
})
</script>
