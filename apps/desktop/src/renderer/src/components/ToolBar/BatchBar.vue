<template>
  <div class="tool-bar__batch">
    <template v-if="!batchMode">
      <span v-if="isTrash">{{ t('6cce120d360606c8') }} {{ total }} 项</span>
      <n-popconfirm
        v-if="isTrash"
        :positive-text="t('e545eddc51d2184d')"
        :negative-text="t('76882f60d46d99d1')"
        @positive-click="emptyTrash"
      >
        <template #trigger>
          <n-button size="tiny" type="error" ghost :disabled="busy">
            {{ t('9bdc1a1e4eb1574b') }}
          </n-button>
        </template>
        彻底删除回收站内全部条目，不可恢复。只删除库内副本，不删除你电脑上的原文件。
      </n-popconfirm>
      <n-button size="tiny" :disabled="busy" @click="enter">
        {{ t('a5308d7cae4ce012') }}
      </n-button>
      <n-button v-if="!isTrash" size="tiny" :disabled="busy" @click="emit('scrape')">
        {{ t('a51118e60f8beba2') }}
      </n-button>
    </template>
    <template v-else>
      <span>{{ t('81843d070ec4195e') }} {{ selectedCount }}</span>
      <span class="tool-bar__batch-hint">{{ t('e750f171a1b6dd8e') }}</span>
      <template v-if="isTrash">
        <n-button size="tiny" :disabled="busy || total === 0" @click="selectAll">
          {{ t('f9f1ad9cee1733b2') }} {{ total }} 项
        </n-button>
        <n-popconfirm
          :positive-text="t('2a6e592e864c490e')"
          :negative-text="t('76882f60d46d99d1')"
          :disabled="selectedCount === 0"
          @positive-click="() => runBatch('restore')"
        >
          <template #trigger>
            <n-button size="tiny" :disabled="busy || selectedCount === 0">
              {{ t('2a6e592e864c490e') }}
            </n-button>
          </template>
          确定恢复所选资源？
        </n-popconfirm>
        <n-popconfirm
          :positive-text="t('ef4074bbb0804ee0')"
          :negative-text="t('76882f60d46d99d1')"
          :disabled="selectedCount === 0"
          @positive-click="() => runBatch('purge')"
        >
          <template #trigger>
            <n-button size="tiny" type="error" ghost :disabled="busy || selectedCount === 0">
              {{ t('ef4074bbb0804ee0') }}
            </n-button>
          </template>
          彻底删除后不可恢复。只删除库内副本，不删除你电脑上的原文件。
        </n-popconfirm>
      </template>
      <n-popconfirm
        v-else
        :positive-text="t('3063dad8559a5dea')"
        :negative-text="t('76882f60d46d99d1')"
        :disabled="selectedCount === 0"
        @positive-click="() => runBatch('trash')"
      >
        <template #trigger>
          <n-button size="tiny" type="error" ghost :disabled="busy || selectedCount === 0">
            {{ t('16296314d8530ec8') }}
          </n-button>
        </template>
        确定将所选资源移入回收站？可稍后恢复。
      </n-popconfirm>
      <n-dropdown
        v-if="!isTrash"
        trigger="click"
        :options="organizeOptions"
        @select="emit('organize', $event)"
      >
        <n-button size="tiny" :disabled="busy || selectedCount === 0">
          {{ t('ef54db7819d6f713') }}
        </n-button>
      </n-dropdown>
      <template v-if="!isTrash">
        <n-input
          class="tool-bar__tag-input"
          size="tiny"
          :placeholder="t('94d366503558eb37')"
          :value="tagDraft"
          :disabled="busy || selectedCount === 0"
          @update:value="(value: string) => (tagDraft = value)"
          @keydown.enter.prevent="addTagDraft"
        />
        <span v-if="tagNames.length > 0" class="tool-bar__tag-chips">{{
          tagNames.join(' / ')
        }}</span>
        <n-button
          size="tiny"
          :disabled="busy || selectedCount === 0 || tagNames.length === 0"
          @click="commitBatchTag"
        >
          {{ t('279cf899958af25b') }}
        </n-button>
      </template>
      <n-button size="tiny" :disabled="busy" @click="exit">
        {{ t('71151e2c952d78b6') }}
      </n-button>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NPopconfirm, type DropdownOption } from 'naive-ui'
import { storeToRefs } from 'pinia'
import { useShellBatchStore } from '@/application/stores/shellBatch'

const emit = defineEmits<{ scrape: []; organize: [string] }>()
defineProps<{ organizeOptions: DropdownOption[] }>()
const { t } = useI18n()
const shellBatch = useShellBatchStore()
const { batchMode, total, busy, selectedCount, context } = storeToRefs(shellBatch)
const { enter, exit, emptyTrash, selectAll, runBatch } = shellBatch
const isTrash = computed(() => context.value === 'trash')

const tagNames = ref<string[]>([])
const tagDraft = ref('')
function addTagDraft(): void {
  const name = tagDraft.value.trim()
  if (!name) return
  if (!tagNames.value.includes(name)) tagNames.value.push(name)
  tagDraft.value = ''
}
async function commitBatchTag(): Promise<void> {
  if (tagNames.value.length === 0) return
  const names = [...tagNames.value]
  const ok = await runBatch('add_tags', names)
  if (ok) tagNames.value = []
}
watch(
  () => batchMode.value,
  (value) => {
    if (!value) {
      tagNames.value = []
      tagDraft.value = ''
    }
  },
)
</script>

<style scoped lang="less">
.tool-bar__batch {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.tool-bar__batch-hint {
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
}
.tool-bar__tag-input {
  width: 160px;
}
.tool-bar__tag-chips {
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
}
</style>
