<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()

import { useRouter } from 'vue-router'
import { NButton, NPopconfirm, NSpin } from 'naive-ui'
import { useTagStats } from '@/hooks/useTagVocabulary'

const router = useRouter()
const { tags, loading, error, deletingId, removeTag } = useTagStats()

function openTag(id: number): void {
  void router.push({ name: 'TagDetail', params: { id } })
}
</script>

<template>
  <section class="sm-page tags-page">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('tags' /* i18n: 标签 */) }}</h2>
        <p class="sm-page__desc">
          {{
            t(
              'tagManagementHint' /* i18n: 标签为全库共享。引用数统计全部资源（含回收站）；仅未被任何资源引用的标签可以删除。 */,
            )
          }}
        </p>
      </div>
    </header>

    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <n-spin v-else-if="loading && tags.length === 0" size="small" />

    <template v-else>
      <p class="tags-page__total">
        {{ t('tagTotal' /* i18n: 共 {count} 个标签 */, { count: tags.length }) }}
      </p>
      <p v-if="tags.length === 0" class="sm-empty">
        {{ t('tagEmpty' /* i18n: 暂无标签。给资源打标后会出现在这里。 */) }}
      </p>
      <div v-else class="tags-page__list">
        <div v-for="tag in tags" :key="tag.id" class="sm-panel tags-page__row">
          <button type="button" class="tags-page__open" @click="openTag(tag.id)">
            <span class="tags-page__name">{{ tag.name }}</span>
            <span class="tags-page__count">
              {{ t('tagUsageCount' /* i18n: {count} 项引用 */, { count: tag.usageCount }) }}
            </span>
          </button>
          <n-popconfirm
            v-if="tag.usageCount === 0"
            :positive-text="t('delete' /* i18n: 删除 */)"
            :negative-text="t('cancel' /* i18n: 取消 */)"
            @positive-click="removeTag(tag.id)"
          >
            <template #trigger>
              <n-button
                size="small"
                type="error"
                ghost
                :loading="deletingId === tag.id"
                :disabled="deletingId !== null"
              >
                {{ t('delete' /* i18n: 删除 */) }}
              </n-button>
            </template>
            {{
              t(
                'tagDeleteConfirm' /* i18n: 删除标签「{name}」？它未被任何资源引用，删除后不可恢复。 */,
                { name: tag.name },
              )
            }}
          </n-popconfirm>
          <n-button
            v-else
            size="small"
            type="error"
            ghost
            disabled
            :title="t('tagInUseCannotDelete' /* i18n: 仍有资源引用，不能删除 */)"
          >
            {{ t('delete' /* i18n: 删除 */) }}
          </n-button>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped lang="less">
.tags-page {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}

.tags-page__total {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}

.tags-page__list {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}

.tags-page__row {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  padding: var(--sm-space-2) var(--sm-space-3);
}

.tags-page__open {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-3);
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--sm-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.tags-page__open:hover .tags-page__name,
.tags-page__open:focus-visible .tags-page__name {
  color: var(--sm-color-primary);
}

.tags-page__open:focus-visible {
  outline: 2px solid var(--sm-color-primary);
  outline-offset: 2px;
  border-radius: var(--sm-radius-sm);
}

.tags-page__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tags-page__count {
  flex: none;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
</style>
