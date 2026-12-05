<template>
  <main class="workspace-page">
    <h1>{{ t('myPromptShelf' /* i18n: 我的提示词 */) }}</h1>
    <n-space align="center">
      <n-input
        v-model:value="query"
        clearable
        :placeholder="t('savedPromptSearch' /* i18n: 搜索标题、正文或模型 */)"
      />
      <n-checkbox v-model:checked="onlyFavorites">
        {{ t('favoriteFilter' /* i18n: 仅收藏 */) }}
      </n-checkbox>
      <n-button type="primary" @click="edit()">
        {{ t('promptCreate' /* i18n: 新建提示词 */) }}
      </n-button>
    </n-space>
    <n-list v-if="rows.length" bordered>
      <n-list-item v-for="item in rows" :key="item.id">
        <strong>{{ item.title }}</strong>
        <span v-if="item.model"> · {{ item.model }}</span>
        <span v-if="item.favorite">★</span>
        <p class="workspace-excerpt">{{ item.positive }}</p>
        <template #suffix>
          <n-space>
            <n-button size="small" @click="copy(item)">
              {{ t('workspaceCopy' /* i18n: 复制 */) }}
            </n-button>
            <n-button size="small" @click="edit(item)">
              {{ t('edit' /* i18n: 编辑 */) }}
            </n-button>
            <n-popconfirm
              @positive-click="
                run(async () => {
                  await deletePromptSave(item.id)
                  await refresh()
                })
              "
            >
              <template #trigger>
                <n-button size="small">{{ t('delete' /* i18n: 删除 */) }}</n-button>
              </template>
              {{ t('promptRemove' /* i18n: 删除此提示词？ */) }}
            </n-popconfirm>
          </n-space>
        </template>
      </n-list-item>
    </n-list>
    <n-empty
      v-else-if="!busy && !loading"
      :description="t('promptSearchEmpty' /* i18n: 没有匹配的提示词 */)"
    />
    <n-button v-if="more" :loading="loading" @click="refresh(true)">{{
      t('loadMore' /* i18n: 加载更多 */)
    }}</n-button>
    <n-modal
      v-model:show="show"
      preset="card"
      style="width: min(640px, 90vw)"
      :title="id === null ? t('promptCreate' /* i18n: 新建提示词 */) : t('edit' /* i18n: 编辑 */)"
    >
      <form class="workspace-form" @submit.prevent="run(save)">
        <n-input v-model:value="form.title" :placeholder="t('title' /* i18n: 标题 */)" />
        <n-input
          v-model:value="form.model"
          :placeholder="t('promptModelName' /* i18n: 模型或用途 */)"
        />
        <n-input
          v-model:value="form.positive"
          type="textarea"
          :rows="5"
          :placeholder="t('promptBody' /* i18n: 提示词正文 */)"
        />
        <n-input
          v-model:value="form.negative"
          type="textarea"
          :rows="2"
          :placeholder="t('promptNegativeOptional' /* i18n: 负向提示词（可选） */)"
        />
        <n-checkbox v-model:checked="form.favorite">
          {{ t('promptFavorite' /* i18n: 收藏提示词 */) }}
        </n-checkbox>
        <n-button
          type="primary"
          attr-type="submit"
          :loading="busy"
          :disabled="!form.title.trim() || !form.positive.trim()"
        >
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </form>
    </n-modal>
  </main>
</template>
<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  NButton,
  NCheckbox,
  NEmpty,
  NInput,
  NList,
  NListItem,
  NModal,
  NPopconfirm,
  NSpace,
  useMessage,
} from 'naive-ui'
import {
  loadPromptSaves,
  createPromptSave,
  patchPromptSave,
  deletePromptSave,
  type PromptSave,
} from '@/hooks/usePromptLibraryData'
const { t } = useI18n(),
  message = useMessage()
const rows = ref<PromptSave[]>([]),
  query = ref(''),
  onlyFavorites = ref(false),
  busy = ref(false),
  show = ref(false),
  id = ref<number | null>(null)
const empty = () => ({ title: '', positive: '', negative: '', model: '', favorite: false })
const form = ref(empty())
const pageSize = 40
const more = ref(false)
const loading = ref(false)
let generation = 0
async function refresh(append = false) {
  const current = ++generation
  loading.value = true
  if (!append) {
    rows.value = []
    more.value = false
  }
  try {
    const items = await loadPromptSaves({
      q: query.value.trim(),
      favorite: onlyFavorites.value,
      summary: true,
      limit: pageSize + 1,
      offset: append ? rows.value.length : 0,
    })
    if (current !== generation) return
    const page = items.slice(0, pageSize)
    rows.value = append ? [...rows.value, ...page] : page
    more.value = items.length > pageSize
  } catch (e) {
    if (current === generation)
      message.error(e instanceof Error ? e.message : t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    if (current === generation) loading.value = false
  }
}
async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  try {
    await action()
  } catch (e) {
    message.error(e instanceof Error ? e.message : t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
function edit(item?: PromptSave) {
  id.value = item?.id ?? null
  form.value = item
    ? {
        title: item.title,
        model: item.model,
        positive: item.positive,
        negative: item.negative,
        favorite: item.favorite,
      }
    : empty()
  show.value = true
}
async function save() {
  const body = { ...form.value, title: form.value.title.trim() }
  if (id.value === null) await createPromptSave(body)
  else await patchPromptSave(id.value, body)
  show.value = false
  await refresh()
}
function copy(item: PromptSave) {
  void run(async () => {
    await navigator.clipboard.writeText(item.positive)
    message.success(t('promptCopied' /* i18n: 已复制正文 */))
  })
}
watch([query, onlyFavorites], () => void refresh(), { immediate: true })
</script>
<style src="../../assets/workspace-page.css"></style>
