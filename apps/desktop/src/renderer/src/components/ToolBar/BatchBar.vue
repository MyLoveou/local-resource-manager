<template>
  <div class="tool-bar__batch">
    <template v-if="!batchMode">
      <span v-if="isTrash"
        >{{ t('trash' /* i18n: 回收站 */) }}
        {{ t('itemCount' /* i18n: {count} 项 */, { count: total }) }}</span
      >
      <n-popconfirm
        v-if="isTrash"
        :positive-text="t('clear' /* i18n: 清空 */)"
        :negative-text="t('cancel' /* i18n: 取消 */)"
        @positive-click="emptyTrash"
      >
        <template #trigger>
          <n-button size="tiny" type="error" ghost :disabled="busy">
            {{ t('emptyTrash' /* i18n: 清空回收站 */) }}
          </n-button>
        </template>
        {{
          t(
            'hardcodedAEmptyTrashConfirm' /* i18n: 彻底删除回收站内全部条目，不可恢复。只删除库内副本，不删除你电脑上的原文件。 */,
          )
        }}
      </n-popconfirm>
      <span v-if="isPrivate"
        >{{ t('privateVault' /* i18n: 隐私库 */) }}
        {{ t('itemCount' /* i18n: {count} 项 */, { count: total }) }}</span
      >
      <n-button size="tiny" :disabled="busy" @click="enter">
        {{ t('selectMultiple' /* i18n: 批量选择 */) }}
      </n-button>
      <n-button
        v-if="!isTrash && !isPrivate && selectedCount > 0"
        size="tiny"
        :disabled="busy"
        @click="emit('organize', 'categories')"
      >
        {{ t('setCategory' /* i18n: 设置分类 */) }}
      </n-button>
      <n-button
        v-if="!isTrash && !isPrivate && canUseScrape"
        size="tiny"
        :disabled="busy"
        @click="emit('scrape')"
      >
        {{ t('fetchMetadata' /* i18n: 获取元数据 */) }}
      </n-button>
    </template>
    <template v-else>
      <span>{{ t('selected2' /* i18n: 已选 */) }} {{ selectedCount }}</span>
      <span class="tool-bar__batch-hint">{{
        t('ctrlShiftToMultiSelectEsc' /* i18n: Ctrl/Shift 多选 · Esc 退出 */)
      }}</span>
      <n-button
        v-if="isTrash || isPrivate"
        size="tiny"
        :disabled="busy || total === 0"
        @click="selectAll"
      >
        {{ t('selectAll' /* i18n: 全选 */) }}
        {{ t('itemCount' /* i18n: {count} 项 */, { count: total }) }}
      </n-button>
      <template v-if="isTrash">
        <n-popconfirm
          :positive-text="t('restore' /* i18n: 恢复 */)"
          :negative-text="t('cancel' /* i18n: 取消 */)"
          :disabled="selectedCount === 0"
          @positive-click="() => runBatch('restore')"
        >
          <template #trigger>
            <n-button size="tiny" :disabled="busy || selectedCount === 0">
              {{ t('restore' /* i18n: 恢复 */) }}
            </n-button>
          </template>
          {{ t('hardcodedAConfirmRestoreSelected' /* i18n: 确定恢复所选资源？ */) }}
        </n-popconfirm>
        <n-popconfirm
          :positive-text="t('deletePermanently' /* i18n: 彻底删除 */)"
          :negative-text="t('cancel' /* i18n: 取消 */)"
          :disabled="selectedCount === 0"
          @positive-click="() => runBatch('purge')"
        >
          <template #trigger>
            <n-button size="tiny" type="error" ghost :disabled="busy || selectedCount === 0">
              {{ t('deletePermanently' /* i18n: 彻底删除 */) }}
            </n-button>
          </template>
          {{
            t(
              'hardcodedAPurgeSelectedConfirm' /* i18n: 彻底删除后不可恢复。只删除库内副本，不删除你电脑上的原文件。 */,
            )
          }}
        </n-popconfirm>
      </template>
      <n-popconfirm
        v-else-if="!isPrivate"
        :positive-text="t('move' /* i18n: 移入 */)"
        :negative-text="t('cancel' /* i18n: 取消 */)"
        :disabled="selectedCount === 0"
        @positive-click="() => runBatch('trash')"
      >
        <template #trigger>
          <n-button size="tiny" type="error" ghost :disabled="busy || selectedCount === 0">
            {{ t('moveToTrash2' /* i18n: 移入回收站 */) }}
          </n-button>
        </template>
        {{
          t(
            'hardcodedAConfirmMoveSelectedToTrash' /* i18n: 确定将所选资源移入回收站？可稍后恢复。 */,
          )
        }}
      </n-popconfirm>
      <n-popconfirm
        v-if="isPrivate"
        :positive-text="t('unhide' /* i18n: 取消隐藏 */)"
        :negative-text="t('cancel' /* i18n: 取消 */)"
        :disabled="selectedCount === 0"
        @positive-click="() => runBatch('unhide')"
      >
        <template #trigger>
          <n-button size="tiny" :disabled="busy || selectedCount === 0">
            {{ t('unhide' /* i18n: 取消隐藏 */) }}
          </n-button>
        </template>
        {{ t('privacyUnhideConfirm' /* i18n: 取消隐藏后，这些资源会回到原库并立即可见。 */) }}
      </n-popconfirm>
      <n-popconfirm
        v-else-if="!isTrash && canUsePrivacy"
        :positive-text="t('hide' /* i18n: 隐藏 */)"
        :negative-text="t('cancel' /* i18n: 取消 */)"
        :disabled="selectedCount === 0"
        @positive-click="requestHide"
      >
        <template #trigger>
          <n-button size="tiny" :disabled="busy || selectedCount === 0">
            {{ t('privacyHideAction' /* i18n: 移入隐私库 */) }}
          </n-button>
        </template>
        {{
          t(
            'privacyHideConfirm' /* i18n: 确定将所选资源移入隐私库？锁定后它们从其他库中消失，解锁后回到原库。 */,
          )
        }}
      </n-popconfirm>
      <n-dropdown
        v-if="!isTrash && !isPrivate"
        trigger="click"
        :options="organizeOptions"
        @select="emit('organize', $event)"
      >
        <n-button size="tiny" :disabled="busy || selectedCount === 0">
          {{ t('organize2' /* i18n: 整理 */) }}
        </n-button>
      </n-dropdown>
      <n-button
        v-if="!isTrash && !isPrivate"
        size="tiny"
        :disabled="busy || selectedCount === 0"
        @click="emit('organize', 'categories')"
      >
        {{ t('setCategory' /* i18n: 设置分类 */) }}
      </n-button>
      <n-button
        v-if="isAvLibrary && !isTrash && !isPrivate"
        size="tiny"
        :loading="avRunning"
        :disabled="busy || selectedCount === 0"
        @click="recognizeAv"
      >
        {{ t('recognizeAvBatch' /* i18n: 批量识别番号 */) }}
      </n-button>
      <template v-if="!isTrash && !isPrivate">
        <n-input
          class="tool-bar__tag-input"
          size="tiny"
          :placeholder="t('tagEnterATagAndPress' /* i18n: 打标：输入标签回车 */)"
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
          {{ t('tag' /* i18n: 打标 */) }}
        </n-button>
      </template>
      <n-button size="tiny" :disabled="busy" @click="exit">
        {{ t('exit' /* i18n: 退出 */) }}
      </n-button>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NInput, NPopconfirm, type DropdownOption } from 'naive-ui'
import { storeToRefs } from 'pinia'
import { usePrivacy } from '@/hooks/usePrivacy'
import { useAvBatchRecognition } from '@/hooks/useAvBatchRecognition'
import { useShellBatchStore } from '@/application/stores/shellBatch'
import { batchActionAvailability } from '@/domain/batchActions'

const emit = defineEmits<{ scrape: []; organize: [string] }>()
defineProps<{ organizeOptions: DropdownOption[] }>()
const { t } = useI18n()
const router = useRouter()
const route = useRoute()
const privacy = usePrivacy()
const shellBatch = useShellBatchStore()
const { batchMode, total, busy, selectedCount, context, batchTypes } = storeToRefs(shellBatch)
const { enter, exit, emptyTrash, selectAll, runBatch } = shellBatch
const isTrash = computed(() => context.value === 'trash')
const isPrivate = computed(() => context.value === 'private')
const availability = computed(() => batchActionAvailability(batchTypes.value))
const canUseScrape = computed(() => availability.value.scrape)
const canUsePrivacy = computed(() => availability.value.privacy)
const isAvLibrary = computed(() => route.params.type === 'av')
const { running: avRunning, recognizeSelected: recognizeAv } = useAvBatchRecognition()

/** 移入隐私库前先确认已设置密码；未设置则引导去隐私库页 */
async function requestHide(): Promise<void> {
  if (!privacy.configured) await privacy.refresh()
  if (!privacy.configured) {
    await router.push('/vault')
    return
  }
  await runBatch('hide')
}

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
