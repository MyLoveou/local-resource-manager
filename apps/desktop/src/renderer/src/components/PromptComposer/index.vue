<template>
  <aside class="composer sm-panel">
    <div class="composer__tabs">
      <button
        type="button"
        :class="['composer__tab', { 'is-active': tab === 'positive' }]"
        @click="$emit('update:tab', 'positive')"
      >
        {{ t('positive' /* i18n: 正面 */) }} <em>{{ positiveCount }}</em>
      </button>
      <button
        type="button"
        :class="['composer__tab', { 'is-active': tab === 'negative' }]"
        @click="$emit('update:tab', 'negative')"
      >
        {{ t('negative' /* i18n: 负面 */) }} <em>{{ negativeCount }}</em>
      </button>
      <button
        v-if="tab === 'negative'"
        type="button"
        class="composer__link"
        @click="$emit('fill-negative')"
      >
        {{ t('loadModelNegative' /* i18n: 载入模型负面 */) }}
      </button>
    </div>

    <div class="composer__chips">
      <span v-for="(item, index) in items" :key="item.en" class="composer__chip">
        <span class="composer__chip-name" :title="item.en">{{ item.zh || item.en }}</span>
        <template v-if="tab === 'positive'">
          <button type="button" @click="$emit('bump', index, -0.1)">−</button>
          <em>{{ item.weight.toFixed(1) }}</em>
          <button type="button" @click="$emit('bump', index, 0.1)">+</button>
        </template>
        <button type="button" class="composer__x" @click="$emit('remove', index)">×</button>
      </span>
      <p v-if="!items.length" class="composer__muted">
        {{
          tab === 'positive'
            ? t('clickTagsInTheMiddleTo' /* i18n: 从中间点选标签 */)
            : t('leaveBlankOrLoadTheModel' /* i18n: 可留空，或载入模型负面 */)
        }}
      </p>
    </div>

    <textarea
      class="composer__out"
      rows="6"
      :readonly="tab === 'positive'"
      :value="output"
      @input="$emit('write', ($event.target as HTMLTextAreaElement).value)"
    />

    <div class="composer__head sm-panel__head">
      <strong class="sm-panel__title">
        {{ t('recentSaves' /* i18n: 最近存档 */) }}
        <em v-if="saves.length">{{ saves.length }}</em>
      </strong>
      <n-input
        v-if="savesOpen && saves.length"
        v-model:value="saveQuery"
        size="tiny"
        clearable
        class="composer__save-search"
        :placeholder="t('recentSavesSearch' /* i18n: 搜索最近存档 */)"
      />
      <button type="button" class="composer__link" @click="savesOpen = !savesOpen">
        {{ savesOpen ? t('collapse' /* i18n: 收起 */) : t('expand' /* i18n: 展开 */) }}
      </button>
      <button type="button" class="composer__link" @click="$emit('refresh-saves')">
        {{ t('refresh' /* i18n: 刷新 */) }}
      </button>
    </div>
    <ul v-if="savesOpen && visibleSaves.length" class="composer__saves">
      <li v-for="item in visibleSaves" :key="item.id">
        <img v-if="item.image_data" class="composer__thumb" :src="item.image_data" alt="" />
        <span v-else class="composer__thumb composer__thumb--empty" />
        <button
          type="button"
          class="composer__save-name"
          :title="item.positive"
          @click="$emit('load-save', item)"
        >
          {{ item.title }}
        </button>
        <button
          type="button"
          class="composer__pin"
          :class="{ 'is-on': item.favorite }"
          :title="item.favorite ? t('unpin' /* i18n: 取消置顶 */) : t('pinToTop' /* i18n: 置顶 */)"
          @click="$emit('pin-save', item)"
        >
          ★
        </button>
        <button
          type="button"
          class="composer__copy"
          :title="t('copySave' /* i18n: 复制存档 */)"
          @click="$emit('copy-save', item.id)"
        >
          ⧉
        </button>
        <button type="button" class="composer__x" @click="$emit('remove-save', item.id)">×</button>
      </li>
    </ul>
    <p v-else-if="savesOpen" class="composer__muted">
      {{
        saveQuery.trim()
          ? t('promptNoSavesMatch' /* i18n: 没有匹配的存档 */)
          : t('noSavesYet' /* i18n: 还没有存档 */)
      }}
    </p>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NInput } from 'naive-ui'
const { t } = useI18n()

import type { PromptSave } from '@/infrastructure/http/prompts'

export interface ComposerTag {
  en: string
  zh: string
  weight: number
}

const props = defineProps<{
  tab: 'positive' | 'negative'
  items: ComposerTag[]
  output: string
  positiveCount: number
  negativeCount: number
  saves: PromptSave[]
}>()

const savesOpen = ref(true)
const saveQuery = ref('')
const visibleSaves = computed(() => {
  const keyword = saveQuery.value.trim().toLowerCase()
  const list = keyword
    ? props.saves.filter((item) =>
        `${item.title} ${item.positive} ${item.negative} ${item.model}`
          .toLowerCase()
          .includes(keyword),
      )
    : props.saves
  return list.slice(0, keyword ? 20 : 8)
})

defineEmits<{
  'update:tab': [value: 'positive' | 'negative']
  bump: [index: number, delta: number]
  remove: [index: number]
  'fill-negative': []
  write: [text: string]
  'refresh-saves': []
  'load-save': [item: PromptSave]
  'remove-save': [id: number]
  'pin-save': [item: PromptSave]
  'copy-save': [id: number]
}>()
</script>

<style scoped lang="less">
.composer {
  min-height: 0;
  overflow: auto;
}

.composer__head {
  gap: var(--sm-space-2);
  flex-wrap: wrap;
}

.composer__head .composer__link {
  margin-left: 0;
}

.composer__head .sm-panel__title em {
  font-style: normal;
  margin-left: 3px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  font-weight: 400;
}

.composer__save-search {
  margin-left: auto;
  width: 132px;
}

.composer__tabs {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
}

.composer__tab {
  border: 1px solid var(--sm-color-border);
  background: transparent;
  border-radius: 999px;
  padding: 3px var(--sm-space-3);
  font-size: var(--sm-font-base);
  color: inherit;
  cursor: pointer;
}

.composer__tab.is-active {
  border-color: var(--sm-color-primary);
  color: var(--sm-color-primary);
}

.composer__tab em {
  font-style: normal;
  opacity: 0.65;
  margin-left: 2px;
}

.composer__link {
  margin-left: auto;
  border: none;
  background: transparent;
  color: var(--sm-color-accent);
  font-size: var(--sm-font-sm);
  cursor: pointer;
  padding: 0;
}

.composer__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  min-height: 54px;
  max-height: 150px;
  overflow: auto;
  border: 1px dashed var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  padding: var(--sm-space-2);
}

.composer__chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  border: 1px solid var(--sm-color-border);
  border-radius: 999px;
  padding: 2px 6px 2px 9px;
  font-size: var(--sm-font-sm);
}

.composer__chip-name {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.composer__chip button {
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font-size: var(--sm-font-sm);
  padding: 0 2px;
  opacity: 0.7;
}

.composer__chip em {
  font-style: normal;
  min-width: 22px;
  text-align: center;
  color: var(--sm-color-text-muted);
}

.composer__pin,
.composer__copy {
  border: 0;
  background: transparent;
  color: var(--sm-color-text-muted);
  cursor: pointer;
  padding: 0 2px;
  line-height: 1;
}
.composer__pin.is-on {
  color: var(--sm-color-warning);
}
.composer__pin:hover,
.composer__copy:hover {
  color: var(--sm-color-accent);
}
.composer__x {
  opacity: 0.45;
}

.composer__out {
  width: 100%;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  padding: var(--sm-space-2);
  font-size: var(--sm-font-base);
  line-height: var(--sm-line-base);
  font-family: inherit;
  resize: vertical;
  background: transparent;
  color: inherit;
}

.composer__muted {
  margin: 0;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}

.composer__saves {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.composer__saves li {
  display: flex;
  align-items: center;
  gap: 6px;
}

.composer__thumb {
  width: 24px;
  height: 24px;
  object-fit: cover;
  border-radius: var(--sm-radius-sm);
  flex-shrink: 0;
}

.composer__thumb--empty {
  background: var(--sm-color-bg-muted);
}

.composer__save-name {
  flex: 1;
  min-width: 0;
  text-align: left;
  border: none;
  background: transparent;
  font-size: var(--sm-font-base);
  color: inherit;
  cursor: pointer;
  padding: 3px 4px;
  border-radius: var(--sm-radius-control);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.composer__save-name:hover {
  background: var(--sm-color-bg-muted);
}
</style>
