<template>
  <div class="info-panel-footer">
    <div class="info-panel-actions">
      <n-button size="small" :loading="saving" :disabled="!dirty" @click="emit('save')">
        {{ t('9fe16103b2e338ac') }}
      </n-button>
      <n-button
        v-if="resourceType === 'image'"
        size="small"
        :loading="thumbnailBusy"
        @click="emit('rebuild-thumbnail')"
      >
        {{ t('881e6c3ab0ed7ecf') }}
      </n-button>
      <n-input
        v-if="needsScrapeQuery"
        size="small"
        :placeholder="scrapeQueryPlaceholder"
        :value="scrapeQuery"
        style="width: 220px"
        @update:value="emit('update:scrape-query', $event)"
      />
      <n-button
        v-if="isShellOpen"
        size="small"
        :disabled="!canShellOpen || shellBusy"
        @click="emit('open-default')"
      >
        {{ shellActionLabel }}
      </n-button>
      <n-button size="small" @click="emit('edit')">
        {{ t('2089471ff577b2ca') }}
      </n-button>
      <n-dropdown
        v-if="moreOptions.length > 0"
        trigger="click"
        :options="moreOptions"
        @select="emit('more', $event)"
      >
        <n-button size="small">
          {{ t('87b8eee8218289a1') }}
        </n-button>
      </n-dropdown>
      <n-popconfirm
        v-if="resourceStatus !== 'trashed'"
        :positive-text="t('9e9f92afc9f5ad3c')"
        :negative-text="t('76882f60d46d99d1')"
        @positive-click="emit('delete')"
      >
        <template #trigger>
          <n-button size="small" type="error" :disabled="deleting" ghost>
            {{ t('bd5fb7ae8e2b1bc1') }}
          </n-button>
        </template>
        资源会进入回收站，之后仍可恢复。
      </n-popconfirm>
      <n-popconfirm
        v-else
        :positive-text="t('9e9f92afc9f5ad3c')"
        :negative-text="t('76882f60d46d99d1')"
        @positive-click="emit('restore')"
      >
        <template #trigger>
          <n-button size="small" :disabled="deleting">
            {{ t('2a6e592e864c490e') }}
          </n-button>
        </template>
        从回收站恢复这个资源。
      </n-popconfirm>
      <n-popconfirm
        v-if="resourceStatus === 'trashed'"
        :positive-text="t('ef4074bbb0804ee0')"
        :negative-text="t('76882f60d46d99d1')"
        @positive-click="emit('purge')"
      >
        <template #trigger>
          <n-button size="small" type="error" :disabled="deleting" ghost>
            {{ t('ef4074bbb0804ee0') }}
          </n-button>
        </template>
        彻底删除会移除库内文件，且不可撤销。
      </n-popconfirm>
    </div>
    <p v-if="errorMessage" class="info-panel-error">
      {{ errorMessage }}
    </p>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { NButton, NDropdown, NInput, NPopconfirm } from 'naive-ui'
import type { DropdownOption } from 'naive-ui'
import type { ResourceType } from '@/domain'

defineProps<{
  saving: boolean
  dirty: boolean
  resourceType: ResourceType
  thumbnailBusy: boolean
  needsScrapeQuery: boolean
  scrapeQueryPlaceholder: string
  scrapeQuery: string
  isShellOpen: boolean
  canShellOpen: boolean
  shellBusy: boolean
  shellActionLabel: string
  moreOptions: DropdownOption[]
  deleting: boolean
  resourceStatus: string
  errorMessage: string
}>()

const emit = defineEmits<{
  save: []
  'rebuild-thumbnail': []
  'update:scrape-query': [value: string]
  'open-default': []
  edit: []
  more: [key: string | number]
  delete: []
  restore: []
  purge: []
}>()
</script>

<style scoped lang="less">
.info-panel-footer {
  padding: 12px 0 4px;
  border-top: 1px solid var(--sm-color-border);
}

.info-panel-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.info-panel-error {
  margin: 8px 0 0;
  color: var(--sm-color-danger, #d03050);
  font-size: 12px;
}
</style>
