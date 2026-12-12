<template>
  <main class="workspace-page shelf">
    <header class="shelf__head">
      <div>
        <h1>{{ t('myPromptShelf' /* i18n: 我的提示词 */) }}</h1>
        <p class="sm-hint shelf__hint">
          {{ t('savedPromptSearch' /* i18n: 搜索标题、正文或模型 */) }}
        </p>
      </div>
      <n-button type="primary" @click="edit()">
        {{ t('promptCreate' /* i18n: 新建提示词 */) }}
      </n-button>
    </header>

    <div class="shelf__bar">
      <n-input
        v-model:value="query"
        clearable
        class="shelf__search"
        :placeholder="t('savedPromptSearch' /* i18n: 搜索标题、正文或模型 */)"
      />
      <n-select v-model:value="sort" size="small" class="shelf__sort" :options="sortOptions" />
      <n-checkbox v-model:checked="onlyFavorites">
        {{ t('favoriteFilter' /* i18n: 仅收藏 */) }}
      </n-checkbox>
      <span class="shelf__count">{{ rows.length }}</span>
      <n-button size="small" quaternary :loading="loading" @click="refresh()">
        {{ t('refresh' /* i18n: 刷新 */) }}
      </n-button>
    </div>

    <div v-if="rows.length" class="shelf__grid">
      <article v-for="item in sortedRows" :key="item.id" class="shelf__card">
        <header class="shelf__card-head">
          <strong class="shelf__title" :title="item.title">{{ item.title }}</strong>
          <button
            type="button"
            class="shelf__star"
            :class="{ 'is-on': item.favorite }"
            :title="
              item.favorite
                ? t('promptUnfavorite' /* i18n: 取消收藏 */)
                : t('promptFavorite' /* i18n: 收藏提示词 */)
            "
            @click="toggleFavorite(item)"
          >
            ★
          </button>
        </header>
        <div class="shelf__meta">
          <span v-if="item.model" class="shelf__tag">{{ item.model }}</span>
          <span class="shelf__date">{{ formatDate(item.updated_at) }}</span>
        </div>
        <p class="shelf__excerpt">{{ item.positive }}</p>
        <p class="shelf__stats">
          {{
            t('promptStatLine' /* i18n: {positive} 正向 · {negative} 负向 */, {
              positive: countTags(item.positive),
              negative: countTags(item.negative),
            })
          }}
        </p>
        <footer class="shelf__actions">
          <n-button size="tiny" :disabled="!item.positive" @click="copy(item.positive, true)">
            {{ t('copyPositive' /* i18n: 复制正面 */) }}
          </n-button>
          <n-button size="tiny" :disabled="!item.negative" @click="copy(item.negative, false)">
            {{ t('copyNegative' /* i18n: 复制负面 */) }}
          </n-button>
          <n-button size="tiny" type="primary" ghost @click="emit('use', item)">
            {{ t('useInComposer' /* i18n: 在编排中使用 */) }}
          </n-button>
          <span class="shelf__spacer" />
          <n-button size="tiny" quaternary @click="edit(item)">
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
              <n-button size="tiny" quaternary>{{ t('delete' /* i18n: 删除 */) }}</n-button>
            </template>
            {{ t('promptRemove' /* i18n: 删除此提示词？ */) }}
          </n-popconfirm>
        </footer>
      </article>
    </div>

    <n-empty
      v-else-if="!loading"
      :description="
        query.trim() || onlyFavorites
          ? t('promptSearchEmpty' /* i18n: 没有匹配的提示词 */)
          : t('promptCreate' /* i18n: 新建提示词 */)
      "
    />

    <n-button v-if="more" :loading="loading" @click="refresh(true)">
      {{ t('loadMore' /* i18n: 加载更多 */) }}
    </n-button>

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
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { formatLocaleDate } from '@/domain/datetime'
import {
  NButton,
  NCheckbox,
  NEmpty,
  NInput,
  NModal,
  NPopconfirm,
  NSelect,
  useMessage,
} from 'naive-ui'
import {
  loadPromptSaves,
  createPromptSave,
  patchPromptSave,
  deletePromptSave,
  type PromptSave,
} from '@/hooks/usePromptLibraryData'

const emit = defineEmits<{
  use: [item: PromptSave]
}>()

const { t } = useI18n()
const message = useMessage()
const rows = ref<PromptSave[]>([])
const query = ref('')
const appliedQuery = ref('')
const onlyFavorites = ref(false)
const sort = ref<'updated' | 'created' | 'title'>('updated')
const busy = ref(false)
const show = ref(false)
const id = ref<number | null>(null)
const loading = ref(false)
const more = ref(false)
const pageSize = 40
const empty = () => ({ title: '', positive: '', negative: '', model: '', favorite: false })
const form = ref(empty())
let generation = 0
let searchTimer: ReturnType<typeof setTimeout> | null = null

const sortOptions = computed(() => [
  { label: t('promptSortUpdated' /* i18n: 最近更新 */), value: 'updated' },
  { label: t('promptSortCreated' /* i18n: 最近创建 */), value: 'created' },
  { label: t('promptSortTitle' /* i18n: 标题顺序 */), value: 'title' },
])
const sortedRows = computed(() => {
  const list = [...rows.value]
  if (sort.value === 'title') return list.sort((a, b) => a.title.localeCompare(b.title))
  const field = sort.value === 'created' ? 'created_at' : 'updated_at'
  return list.sort((a, b) => String(b[field] ?? '').localeCompare(String(a[field] ?? '')))
})

function countTags(text: string): number {
  return text.split(',').filter((part) => part.trim()).length
}
function formatDate(value: string): string {
  if (!value) return ''
  const date = new Date(value.replace(' ', 'T'))
  if (Number.isNaN(date.getTime())) return value
  return formatLocaleDate(date)
}
async function refresh(append = false): Promise<void> {
  const current = ++generation
  loading.value = true
  if (!append) {
    rows.value = []
    more.value = false
  }
  try {
    const items = await loadPromptSaves({
      q: appliedQuery.value.trim(),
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
async function run(action: () => Promise<void>): Promise<void> {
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
function edit(item?: PromptSave): void {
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
async function save(): Promise<void> {
  const body = { ...form.value, title: form.value.title.trim() }
  if (id.value === null) await createPromptSave(body)
  else await patchPromptSave(id.value, body)
  show.value = false
  await refresh()
}
async function copy(text: string, positive: boolean): Promise<void> {
  await run(async () => {
    await navigator.clipboard.writeText(text)
    message.success(
      positive
        ? t('promptCopied' /* i18n: 已复制正文 */)
        : t('promptCopiedNegative' /* i18n: 已复制负向提示词 */),
    )
  })
}
async function toggleFavorite(item: PromptSave): Promise<void> {
  const next = !item.favorite
  item.favorite = next
  try {
    await patchPromptSave(item.id, { favorite: next })
    if (onlyFavorites.value && !next) rows.value = rows.value.filter((row) => row.id !== item.id)
  } catch (e) {
    item.favorite = !next
    message.error(e instanceof Error ? e.message : t('operationFailed' /* i18n: 操作失败 */))
  }
}

watch(query, (value) => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    appliedQuery.value = value
    void refresh()
  }, 250)
})
watch(onlyFavorites, () => void refresh())
onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer)
})
void refresh()
</script>

<style scoped>
.shelf {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
  min-height: 0;
  overflow: auto;
}
.shelf__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sm-space-3);
}
.shelf__head h1 {
  margin: 0;
}
.shelf__hint {
  margin: var(--sm-space-1) 0 0;
}
.shelf__bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
  padding: var(--sm-space-2);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-surface);
}
.shelf__search {
  width: min(340px, 100%);
}
.shelf__sort {
  width: 128px;
}
.shelf__count {
  margin-left: auto;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  font-variant-numeric: tabular-nums;
}
.shelf__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: var(--sm-space-3);
}
.shelf__card {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
  min-width: 0;
  padding: var(--sm-space-3);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-surface);
}
.shelf__card-head {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
}
.shelf__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--sm-font-md);
}
.shelf__star {
  border: none;
  background: transparent;
  color: var(--sm-color-border);
  font-size: var(--sm-font-md);
  cursor: pointer;
}
.shelf__star.is-on {
  color: var(--sm-color-warning);
}
.shelf__meta {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
.shelf__tag {
  border: 1px solid var(--sm-color-border);
  border-radius: 999px;
  padding: 0 6px;
}
.shelf__date {
  margin-left: auto;
}
.shelf__excerpt {
  margin: 0;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 48px;
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-base);
  color: var(--sm-color-text);
  overflow-wrap: anywhere;
}
.shelf__stats {
  margin: 0;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
.shelf__actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--sm-space-1);
  margin-top: auto;
  padding-top: var(--sm-space-2);
  border-top: 1px solid var(--sm-color-border);
}
.shelf__spacer {
  flex: 1;
}
</style>
