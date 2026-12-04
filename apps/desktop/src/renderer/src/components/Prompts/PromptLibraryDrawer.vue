<template>
  <n-drawer :show="show" :width="520" placement="right" @update:show="emit('update:show', $event)">
    <n-drawer-content :title="t('promptLibrary' /* i18n: 提示词库 */)" closable>
      <n-tabs v-model:value="tab" type="line" animated>
        <n-tab-pane name="history" :tab="t('promptHistory' /* i18n: 历史记录 */)">
          <p v-if="!history.length" class="pl__empty">
            {{ t('noEntriesYet' /* i18n: 暂无记录 */) }}
          </p>
          <ul v-else class="pl__list">
            <li v-for="item in history" :key="item.id" class="pl__item">
              <div class="pl__head">
                <span class="pl__model">{{ item.model }}</span>
                <span class="pl__meta">{{ item.created_at }}</span>
                <span v-if="item.pinned" class="pl__star">★</span>
              </div>
              <p class="pl__text" :title="item.positive">{{ item.positive || '—' }}</p>
              <p v-if="item.negative" class="pl__text pl__text--muted" :title="item.negative">
                {{ item.negative }}
              </p>
              <div class="pl__actions">
                <n-button size="tiny" @click="emit('load-history', item)">
                  {{ t('loadPrompt' /* i18n: 载入 */) }}
                </n-button>
                <n-button
                  size="tiny"
                  quaternary
                  :loading="pinning === item.id"
                  @click="togglePin(item)"
                >
                  {{
                    item.pinned ? t('unpin' /* i18n: 取消置顶 */) : t('pinToTop' /* i18n: 置顶 */)
                  }}
                </n-button>
              </div>
            </li>
          </ul>
        </n-tab-pane>

        <n-tab-pane name="tags" :tab="t('customPromptTags' /* i18n: 自定义标签 */)">
          <div class="pl__form">
            <n-input
              v-model:value="tagEn"
              size="small"
              :placeholder="t('englishTag' /* i18n: 英文标签 */)"
            />
            <n-input
              v-model:value="tagZh"
              size="small"
              :placeholder="t('chineseTag' /* i18n: 中文标签 */)"
            />
            <n-input
              v-model:value="tagCategory"
              size="small"
              :placeholder="t('category' /* i18n: 分类 */)"
            />
            <n-button
              size="small"
              type="primary"
              :loading="addingTag"
              :disabled="!tagEn.trim()"
              @click="addTag"
            >
              {{ t('add' /* i18n: 添加 */) }}
            </n-button>
          </div>
          <p v-if="!tags.length" class="pl__empty">{{ t('noEntriesYet' /* i18n: 暂无记录 */) }}</p>
          <ul v-else class="pl__list">
            <li v-for="item in tags" :key="item.id" class="pl__item pl__item--inline">
              <span class="pl__name" :title="item.en">{{ item.en }}</span>
              <span class="pl__meta">{{ item.zh || '—' }}</span>
              <span class="pl__cat">{{ item.category }}</span>
              <n-button size="tiny" quaternary @click="removeTag(item.id)">
                {{ t('delete' /* i18n: 删除 */) }}
              </n-button>
            </li>
          </ul>
        </n-tab-pane>

        <n-tab-pane name="presets" :tab="t('customPromptPresets' /* i18n: 自定义预设 */)">
          <div class="pl__form">
            <n-input
              v-model:value="presetName"
              size="small"
              :placeholder="t('presetName' /* i18n: 预设名称 */)"
            />
            <n-input
              v-model:value="presetTags"
              size="small"
              :placeholder="t('presetTags' /* i18n: 预设标签 */)"
            />
            <n-input
              v-model:value="presetCategory"
              size="small"
              :placeholder="t('category' /* i18n: 分类 */)"
            />
            <n-button
              size="small"
              type="primary"
              :loading="addingPreset"
              :disabled="!presetName.trim() || !presetTags.trim()"
              @click="addPreset"
            >
              {{ t('add' /* i18n: 添加 */) }}
            </n-button>
          </div>
          <p v-if="!presets.length" class="pl__empty">
            {{ t('noEntriesYet' /* i18n: 暂无记录 */) }}
          </p>
          <ul v-else class="pl__list">
            <li v-for="item in presets" :key="item.id" class="pl__item">
              <div class="pl__head">
                <span class="pl__model">{{ item.name }}</span>
                <span v-if="item.category" class="pl__meta">{{ item.category }}</span>
              </div>
              <p class="pl__text" :title="item.tags_text">{{ item.tags_text }}</p>
              <div class="pl__actions">
                <n-button size="tiny" @click="emit('apply-preset', item.tags_text)">
                  {{ t('applyPreset' /* i18n: 应用预设 */) }}
                </n-button>
                <n-button size="tiny" quaternary @click="removePreset(item.id)">
                  {{ t('delete' /* i18n: 删除 */) }}
                </n-button>
              </div>
            </li>
          </ul>
        </n-tab-pane>
      </n-tabs>
    </n-drawer-content>
  </n-drawer>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { ref, watch } from 'vue'
import { NButton, NDrawer, NDrawerContent, NInput, NTabPane, NTabs } from 'naive-ui'
import {
  addCustomPreset,
  addCustomTag,
  deleteCustomPreset,
  deleteCustomTag,
  listCustomPresets,
  listCustomTags,
  listPromptHistory,
  pinPromptHistory,
  type PromptCustomPreset,
  type PromptCustomTag,
  type PromptHistoryItem,
} from '@/infrastructure/http/prompts'
import { notify } from '@/application/notify'

const props = defineProps<{ show: boolean }>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  'load-history': [item: PromptHistoryItem]
  'apply-preset': [text: string]
}>()

const tab = ref<'history' | 'tags' | 'presets'>('history')
const history = ref<PromptHistoryItem[]>([])
const tags = ref<PromptCustomTag[]>([])
const presets = ref<PromptCustomPreset[]>([])
const pinning = ref(0)
const tagEn = ref('')
const tagZh = ref('')
const tagCategory = ref('')
const addingTag = ref(false)
const presetName = ref('')
const presetTags = ref('')
const presetCategory = ref('')
const addingPreset = ref(false)

/** 打开抽屉时一次性拉全三份，切页签不再请求。 */
async function refresh(): Promise<void> {
  try {
    const [historyItems, tagItems, presetItems] = await Promise.all([
      listPromptHistory(),
      listCustomTags(),
      listCustomPresets(),
    ])
    history.value = historyItems
    tags.value = tagItems
    presets.value = presetItems
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  }
}

watch(
  () => props.show,
  (visible) => {
    if (visible) void refresh()
  },
)

async function togglePin(item: PromptHistoryItem): Promise<void> {
  pinning.value = item.id
  try {
    await pinPromptHistory(item.id, !item.pinned)
    history.value = await listPromptHistory()
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    pinning.value = 0
  }
}

async function addTag(): Promise<void> {
  const en = tagEn.value.trim()
  if (!en) return
  addingTag.value = true
  try {
    await addCustomTag({
      en,
      zh: tagZh.value.trim() || undefined,
      category: tagCategory.value.trim() || undefined,
    })
    tagEn.value = ''
    tagZh.value = ''
    tagCategory.value = ''
    tags.value = await listCustomTags()
    notify.toast.success(t('added' /* i18n: 已添加 */))
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    addingTag.value = false
  }
}

async function removeTag(id: number): Promise<void> {
  try {
    await deleteCustomTag(id)
    tags.value = await listCustomTags()
    notify.toast.success(t('deleted' /* i18n: 已删除 */))
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  }
}

async function addPreset(): Promise<void> {
  const name = presetName.value.trim()
  const tagText = presetTags.value.trim()
  if (!name || !tagText) return
  addingPreset.value = true
  try {
    await addCustomPreset({
      name,
      category: presetCategory.value.trim() || undefined,
      tags: tagText,
    })
    presetName.value = ''
    presetTags.value = ''
    presetCategory.value = ''
    presets.value = await listCustomPresets()
    notify.toast.success(t('added' /* i18n: 已添加 */))
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    addingPreset.value = false
  }
}

async function removePreset(id: number): Promise<void> {
  try {
    await deleteCustomPreset(id)
    presets.value = await listCustomPresets()
    notify.toast.success(t('deleted' /* i18n: 已删除 */))
  } catch {
    notify.toast.error(t('operationFailed' /* i18n: 操作失败 */))
  }
}
</script>

<style scoped lang="less">
.pl__list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pl__item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  border: 1px solid var(--sm-color-border, #e5e7eb);
  border-radius: 8px;
  padding: 8px;
}

.pl__item--inline {
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.pl__head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
  color: var(--sm-color-text-muted, #6b7280);
}

.pl__model {
  font-weight: 600;
  color: inherit;
}

.pl__star {
  margin-left: auto;
  color: var(--sm-color-warning, #f0a020);
}

.pl__meta {
  font-size: 11px;
  color: var(--sm-color-text-muted, #9ca3af);
  white-space: nowrap;
}

.pl__name {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pl__cat {
  font-size: 11px;
  color: var(--sm-color-text-muted, #6b7280);
  white-space: nowrap;
}

.pl__text {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  word-break: break-all;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.pl__text--muted {
  color: var(--sm-color-text-muted, #9ca3af);
}

.pl__actions {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
}

.pl__form {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 10px;
}

.pl__empty {
  margin: 12px 0;
  font-size: 12px;
  text-align: center;
  color: var(--sm-color-text-muted, #9ca3af);
}
</style>
