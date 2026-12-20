<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NInput, NSelect, NSpin } from 'naive-ui'
import { t } from '@/i18n'
import { TYPE_PROFILES } from '@/domain'
import { useAuthors } from '@/hooks/useAuthors'

const router = useRouter()
const { authors, loading, error, query, typeFilter, load, search } = useAuthors()

const typeOptions = [
  { label: t('all' /* i18n: 全部 */), value: '' },
  // 类型筛选由各类型声明的署名角色组生成，不再在页面里写死排除某个类型。
  ...TYPE_PROFILES.filter((profile) => profile.creditGroups.includes('authorship')).map(
    (profile) => ({ label: profile.label, value: profile.type }),
  ),
]

const total = computed(() => authors.value.reduce((sum, item) => sum + item.count, 0))

onMounted(load)

function openAuthor(name: string): void {
  void router.push(`/authors/${encodeURIComponent(name)}`)
}
</script>

<template>
  <section class="sm-page authors">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('authors' /* i18n: 作者 */) }}</h2>
        <p class="sm-page__desc">
          {{ t('authorHint' /* i18n: 按作品作者聚合，点击查看该作者的全部资源。 */) }}
        </p>
      </div>
      <div class="sm-actions">
        <n-input
          v-model:value="query"
          size="small"
          clearable
          :placeholder="t('search' /* i18n: 搜索 */)"
          class="authors__query"
          @keyup.enter="search"
        />
        <n-select
          v-model:value="typeFilter"
          :options="typeOptions"
          size="small"
          class="authors__type"
          @update:value="load"
        />
        <n-button size="small" :loading="loading" @click="search">
          {{ t('search' /* i18n: 搜索 */) }}
        </n-button>
      </div>
    </header>

    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <n-spin v-else-if="loading && authors.length === 0" size="small" />

    <template v-else>
      <p class="authors__total">
        {{
          t('authorTotal' /* i18n: {authors} 位作者 · {resources} 条资源 */, {
            authors: authors.length,
            resources: total,
          })
        }}
      </p>
      <div v-if="authors.length" class="authors__list">
        <button
          v-for="author in authors"
          :key="author.name"
          type="button"
          class="sm-panel authors__row"
          @click="openAuthor(author.name)"
        >
          <span class="authors__name" :title="author.name">{{ author.name }}</span>
          <span class="authors__meta">
            {{ t('authorCount' /* i18n: {count} 条 */, { count: author.count }) }}
            <span v-if="author.typeCount > 1" class="authors__types"
              >·
              {{ t('authorTypeCount' /* i18n: {count} 类 */, { count: author.typeCount }) }}</span
            >
          </span>
        </button>
      </div>
      <p v-else class="sm-empty">{{ t('authorEmpty' /* i18n: 没有匹配的作者 */) }}</p>
    </template>
  </section>
</template>

<style scoped>
.authors {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.authors__query {
  width: 200px;
}
.authors__type {
  width: 130px;
}
.authors__total {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.authors__list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: var(--sm-space-2);
}
.authors__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-3);
  padding: var(--sm-space-2) var(--sm-space-3);
  cursor: pointer;
  text-align: left;
}
.authors__row:hover {
  border-color: var(--sm-color-primary);
}
.authors__name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.authors__meta {
  flex: none;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
</style>
