<script setup lang="ts">
/** 全书搜索与本章替换/编辑入口。 */
import { NButton, NInput } from 'naive-ui'
import { t } from '@/i18n'

const query = defineModel<string>('query', { required: true })
const replaceFrom = defineModel<string>('replaceFrom', { required: true })
const replaceTo = defineModel<string>('replaceTo', { required: true })

defineProps<{
  results: { chapterIndex: number; title: string; snippet: string }[]
  searched: boolean
  saving: boolean
  canReset: boolean
}>()

const emit = defineEmits<{
  search: []
  replace: []
  edit: []
  reset: []
  jump: [item: { chapterIndex: number; title: string; snippet: string }]
}>()
</script>

<template>
  <div class="reader-search">
    <div class="reader-search__row">
      <n-input
        v-model:value="query"
        clearable
        :placeholder="t('searchPlaceholder' /* i18n: 搜索整本书中的文字 */)"
        @keyup.enter="emit('search')"
      />
      <n-button size="small" @click="emit('search')">{{ t('search' /* i18n: 搜索 */) }}</n-button>
      <span v-if="searched" class="sm-hint">
        {{ t('readerMatches' /* i18n: 找到 {count} 处 */, { count: results.length }) }}
      </span>
    </div>
    <div v-if="results.length" class="reader-search__results">
      <button
        v-for="(item, index) in results"
        :key="`${item.chapterIndex}-${index}`"
        class="reader-search__result"
        @click="emit('jump', item)"
      >
        <strong>{{ item.title }}</strong>
        <span>{{ item.snippet }}</span>
      </button>
    </div>
    <div class="reader-search__row">
      <n-input v-model:value="replaceFrom" :placeholder="t('replaceFrom' /* i18n: 查找内容 */)" />
      <n-input v-model:value="replaceTo" :placeholder="t('replaceTo' /* i18n: 替换为 */)" />
      <n-button size="small" :disabled="!replaceFrom" :loading="saving" @click="emit('replace')">
        {{ t('replaceCurrent' /* i18n: 替换本章 */) }}
      </n-button>
      <n-button size="small" @click="emit('edit')">
        {{ t('editChapter' /* i18n: 编辑本章 */) }}
      </n-button>
      <n-button v-if="canReset" size="small" :loading="saving" @click="emit('reset')">
        {{ t('resetChapter' /* i18n: 恢复原文 */) }}
      </n-button>
      <span class="sm-hint">{{
        t('persistHint' /* i18n: 保存后会写入书库，可随时恢复原文 */)
      }}</span>
    </div>
  </div>
</template>

<style scoped>
.reader-search {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.reader-search__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.reader-search__results {
  display: grid;
  gap: 4px;
  max-height: 28vh;
  overflow-y: auto;
}
.reader-search__result {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 6px 8px;
  border: 0;
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
  color: inherit;
  text-align: left;
  cursor: pointer;
}
.reader-search__result span {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}
</style>
