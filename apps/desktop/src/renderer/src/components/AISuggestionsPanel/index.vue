<template>
  <section class="ai-panel">
    <div class="ai-panel__row">
      <strong>{{ t('776fe697941e69f6') }}</strong>
      <n-tag size="small" :bordered="false">
        {{ ai.suggestions.length }} {{ t('db3f56a157195c06') }}
      </n-tag>
      <n-button size="tiny" :loading="ai.suggestionsLoading" @click="ai.refreshSuggestions()">
        {{ t('e710e991514b6009') }}
      </n-button>
    </div>
    <p class="ai-muted">
      {{ t('999514651cbc641f') }}
    </p>
    <div v-if="ai.suggestionsLoading" class="ai-empty">
      <n-spin size="small" /> {{ t('f182670a2358a908') }}
    </div>
    <div v-else-if="!ai.suggestions.length" class="ai-empty">
      {{ t('59f6b530bdb53cf7') }}
    </div>
    <div v-else class="ai-suggestion-list">
      <article v-for="item in ai.suggestions" :key="item.resourceId" class="ai-suggestion">
        <button
          type="button"
          class="ai-suggestion__cover"
          :title="`打开 ${item.title || `资源 #${item.resourceId}`}`"
          @click="emit('open', item)"
        >
          <img
            v-if="item.thumbnailPath"
            :src="resolveCardImageUrl({ thumbnailPath: item.thumbnailPath })"
            :alt="item.title"
            loading="lazy"
          />
          <span v-else>{{ t('39e883fe9ca9653b') }}</span>
        </button>
        <div class="ai-suggestion__main">
          <div class="ai-panel__row">
            <strong>{{ t('ed617d7f568d9365', { name1: item.resourceId }) }}</strong>
            <n-tag size="tiny" :bordered="false"> #{{ item.resourceId }} </n-tag>
          </div>
          <div v-if="item.tags.length" class="ai-suggestion__group">
            <span>{{ t('a1c67842bd0a78f3') }}</span>
            <button
              v-for="tag in item.tags"
              :key="`tag-${item.resourceId}-${tag}`"
              type="button"
              class="ai-suggestion__tag"
              :class="{ active: isTagSelected(item, tag) }"
              :disabled="suggestionBusy === item.resourceId"
              @click="toggleTag(item, tag)"
            >
              {{ tag }}
            </button>
            <button type="button" class="ai-suggestion__select" @click="selectAllTags(item)">
              {{ t('f9f1ad9cee1733b2') }}
            </button>
            <button
              v-if="selectedTagCount(item)"
              type="button"
              class="ai-suggestion__select"
              @click="clearSelectedTags(item)"
            >
              {{ t('e545eddc51d2184d') }}
            </button>
          </div>
          <div v-if="item.newTags.length" class="ai-suggestion__group">
            <span>{{ t('21831ea74469a601') }}</span>
            <button
              v-for="cand in item.newTags"
              :key="`newtag-${item.resourceId}-${cand.name}`"
              type="button"
              class="ai-suggestion__apply"
              :disabled="suggestionBusy === item.resourceId"
              :title="
                cand.similarTo
                  ? `将添加你词表里的「${cand.similarTo}」（相似度 ${Math.round((cand.similarity ?? 0) * 100)}%）`
                  : t('797f67a1b26ac89f')
              "
              @click="applyNewTag(item, cand)"
            >
              <template v-if="cand.similarTo"> ≈ {{ cand.similarTo }} </template>
              <template v-else> + {{ cand.name }} </template>
            </button>
          </div>
          <div v-if="item.categories.length" class="ai-suggestion__group">
            <span>{{ t('f7bbdb0b25f2f1f2') }}</span>
            <button
              v-for="entity in item.categories"
              :key="`category-${item.resourceId}-${entity.id}`"
              type="button"
              class="ai-suggestion__apply"
              :disabled="suggestionBusy === item.resourceId"
              :title="
                entity.confidence
                  ? `置信度 ${Math.round(entity.confidence * 100)}%（同标签资源的分类）`
                  : undefined
              "
              @click="applyEntity(item, 'categories', entity)"
            >
              + {{ entity.name }}
            </button>
          </div>
          <div v-if="item.characters.length" class="ai-suggestion__group">
            <span>{{ t('f20d0caa37bfee65') }}</span>
            <button
              v-for="entity in item.characters"
              :key="`character-${item.resourceId}-${entity.id}`"
              type="button"
              class="ai-suggestion__apply"
              :disabled="suggestionBusy === item.resourceId"
              @click="applyEntity(item, 'characters', entity)"
            >
              + {{ entity.name }}
            </button>
          </div>
          <div v-if="item.persons.length" class="ai-suggestion__group">
            <span>{{ t('3d32d1a3e6899e5a') }}</span>
            <button
              v-for="entity in item.persons"
              :key="`person-${item.resourceId}-${entity.id}`"
              type="button"
              class="ai-suggestion__apply"
              :disabled="suggestionBusy === item.resourceId"
              @click="applyEntity(item, 'persons', entity)"
            >
              + {{ entity.name }}
            </button>
          </div>
          <div v-if="item.collections.length" class="ai-suggestion__group">
            <span>{{ t('83fa08fa680ad053') }}</span>
            <button
              v-for="entity in item.collections"
              :key="`collection-${item.resourceId}-${entity.id}`"
              type="button"
              class="ai-suggestion__apply"
              :disabled="suggestionBusy === item.resourceId"
              @click="applyEntity(item, 'collections', entity)"
            >
              + {{ entity.name }}
            </button>
          </div>
        </div>
        <n-button
          v-if="item.tags.length"
          size="tiny"
          :loading="suggestionBusy === item.resourceId"
          :disabled="selectedTagCount(item) === 0"
          @click="applyTags(item)"
        >
          {{ t('3010cb225fd06b80') }} {{ selectedTagCount(item) }}
        </n-button>
      </article>
    </div>
    <div v-if="ai.suggestionsHasMore" class="ai-panel__actions">
      <n-button size="small" :loading="ai.suggestionsLoadingMore" @click="ai.loadMoreSuggestions()">
        {{ t('d4257475a139055c') }}
      </n-button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { ref } from 'vue'
import { NButton, NSpin, NTag } from 'naive-ui'
import { useAIStore } from '@/application/stores/ai'
import { notify } from '@/application/notify'
import { addCollectionItems } from '@/infrastructure/http/collections'
import { batchResources, resolveCardImageUrl } from '@/infrastructure/http'
import type { AIEntitySuggestion, AISuggestionItem } from '@/infrastructure/http'
const emit = defineEmits<{
  open: [item: AISuggestionItem]
}>()
const ai = useAIStore()
const suggestionBusy = ref(0)
const selectedSuggestionTags = ref<Record<number, string[]>>({})
function selectedTagsFor(item: AISuggestionItem): string[] {
  return selectedSuggestionTags.value[item.resourceId] ?? []
}
function selectedTagCount(item: AISuggestionItem): number {
  return selectedTagsFor(item).length
}
function isTagSelected(item: AISuggestionItem, tag: string): boolean {
  return selectedTagsFor(item).includes(tag)
}
function toggleTag(item: AISuggestionItem, tag: string): void {
  const current = selectedTagsFor(item)
  selectedSuggestionTags.value = {
    ...selectedSuggestionTags.value,
    [item.resourceId]: current.includes(tag)
      ? current.filter((value) => value !== tag)
      : [...current, tag],
  }
}
function selectAllTags(item: AISuggestionItem): void {
  selectedSuggestionTags.value = {
    ...selectedSuggestionTags.value,
    [item.resourceId]: [...item.tags],
  }
}
function clearSelectedTags(item: AISuggestionItem): void {
  selectedSuggestionTags.value = {
    ...selectedSuggestionTags.value,
    [item.resourceId]: [],
  }
}
async function applyNewTag(
  item: AISuggestionItem,
  cand: {
    name: string
    similarTo?: string | null
    similarity?: number | null
  },
): Promise<void> {
  if (item.resourceId == null) return
  const tag = cand.similarTo || cand.name
  suggestionBusy.value = item.resourceId
  try {
    const result = await batchResources('add_tags', [item.resourceId], [tag])
    if (result.failed.length) {
      notify.toast.error(result.failed[0]?.message || t('e1bad4c99094eeab'))
      return
    }
    await ai.refreshSuggestions()
  } finally {
    suggestionBusy.value = 0
  }
}
async function applyTags(item: AISuggestionItem): Promise<void> {
  const tags = selectedTagsFor(item)
  if (!tags.length || item.resourceId == null) return
  suggestionBusy.value = item.resourceId
  try {
    const result = await batchResources('add_tags', [item.resourceId], tags)
    if (result.failed.length) {
      notify.toast.error(result.failed[0]?.message || t('e1bad4c99094eeab'))
      return
    }
    clearSelectedTags(item)
    await ai.refreshSuggestions()
  } finally {
    suggestionBusy.value = 0
  }
}
async function applyEntity(
  item: AISuggestionItem,
  kind: 'categories' | 'characters' | 'persons' | 'collections',
  entity: AIEntitySuggestion,
): Promise<void> {
  if (item.resourceId == null) return
  suggestionBusy.value = item.resourceId
  try {
    if (kind === 'collections') {
      await addCollectionItems(entity.id, [item.resourceId])
    } else if (kind === 'categories') {
      const result = await batchResources('add_categories', [item.resourceId], undefined, [
        entity.id,
      ])
      if (result.failed.length)
        notify.toast.error(result.failed[0]?.message || t('1fd4c155ea43d75d'))
    } else if (kind === 'characters') {
      const result = await batchResources(
        'add_characters',
        [item.resourceId],
        undefined,
        undefined,
        [entity.id],
      )
      if (result.failed.length)
        notify.toast.error(result.failed[0]?.message || t('032fe73bce499be9'))
    } else {
      const result = await batchResources(
        'add_persons',
        [item.resourceId],
        undefined,
        undefined,
        undefined,
        [entity.id],
      )
      if (result.failed.length)
        notify.toast.error(result.failed[0]?.message || t('1ed0c4b908e790a2'))
    }
    await ai.refreshSuggestions()
  } catch (error) {
    notify.fromError(error, {
      context: t('0747bd169cd0e681'),
    })
  } finally {
    suggestionBusy.value = 0
  }
}
</script>

<style scoped lang="less">
.ai-panel {
  margin-top: 14px;
  padding: 18px;
  border: 1px solid var(--sm-color-border);
  border-radius: 12px;
  background: var(--sm-color-bg-surface);
}

.ai-panel__row {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;

  > strong {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.ai-panel__actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
}

.ai-muted {
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.ai-empty {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  color: var(--sm-color-text-muted);
  font-size: 13px;
}

.ai-suggestion-list {
  margin-top: 8px;
}

.ai-suggestion {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--sm-color-border);
}

.ai-suggestion__cover {
  display: flex;
  flex: 0 0 96px;
  align-items: center;
  justify-content: center;
  width: 96px;
  height: 72px;
  overflow: hidden;
  padding: 0;
  border: 1px solid var(--sm-color-border);
  border-radius: 6px;
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text-muted);
  font-size: 11px;
  cursor: pointer;

  img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
}

.ai-suggestion__tag {
  padding: 1px 6px;
  border: 1px solid var(--sm-color-border);
  border-radius: 999px;
  background: transparent;
  color: var(--sm-color-text-muted);
  font-size: 11px;
  cursor: pointer;
}

.ai-suggestion__tag.active {
  border-color: var(--sm-color-accent);
  background: color-mix(in srgb, var(--sm-color-accent) 12%, transparent);
  color: var(--sm-color-text);
}

.ai-suggestion__select {
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--sm-color-accent);
  font-size: 11px;
  cursor: pointer;
}

.ai-suggestion:last-child {
  border-bottom: 0;
}

.ai-suggestion__main {
  flex: 1;
  min-width: 0;
}

.ai-suggestion__group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;

  > span {
    color: var(--sm-color-text-muted);
    font-size: 11px;
  }
}

.ai-suggestion__apply {
  padding: 1px 6px;
  border: 1px solid var(--sm-color-border);
  border-radius: 4px;
  background: transparent;
  color: var(--sm-color-text);
  font-size: 11px;
  cursor: pointer;
}

.ai-suggestion__apply:hover {
  border-color: var(--sm-color-accent);
}
</style>
