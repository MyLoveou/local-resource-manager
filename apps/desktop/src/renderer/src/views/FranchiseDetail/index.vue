<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NInput, NSelect, NSpin, NTag } from 'naive-ui'
import { t } from '@/i18n'
import { profileFor } from '@/domain'
import type { ResourceType } from '@/domain'
import { useFranchiseDetail } from '@/hooks/useFranchiseDetail'
import type { FranchiseItem } from '@/hooks/useFranchiseDetail'
import type { Resource } from '@/domain'

const route = useRoute()
const router = useRouter()
const id = computed(() => Number(route.params.id))
const detail = useFranchiseDetail(id.value)
const search = ref('')
const nameDraft = ref('')
const searching = ref(false)
const options = ref<{ label: string; value: number }[]>([])
const pick = ref<number | null>(null)

function typeLabel(type: ResourceType): string {
  return profileFor(type)?.label ?? type
}

function openItem(item: FranchiseItem): void {
  if (item.type === 'anime' || item.type === 'av') {
    void router.push(`/library/${item.type}/series/${item.resourceId}`)
    return
  }
  void router.push({ path: `/library/${item.type}`, query: { focus: String(item.resourceId) } })
}

async function onSearch(query: string): Promise<void> {
  search.value = query
  if (!query.trim()) {
    options.value = []
    return
  }
  searching.value = true
  try {
    const rows = await detail.searchResources(query)
    options.value = rows
      .filter((row: Resource) => row.id != null)
      .map((row: Resource) => ({
        label: `${row.title || t('untitledResource' /* i18n: 未命名资源 */)} · ${typeLabel(row.type)}`,
        value: row.id as number,
      }))
  } finally {
    searching.value = false
  }
}

async function onPick(value: number | null): Promise<void> {
  if (value == null) return
  await detail.add(value)
  pick.value = null
  search.value = ''
  options.value = []
}

watch(
  () => detail.franchise.value?.name,
  (value) => {
    nameDraft.value = value ?? ''
  },
  { immediate: true },
)

function commitName(): void {
  if (nameDraft.value.trim()) void detail.rename(nameDraft.value)
}

function goBack(): void {
  void router.push('/franchises')
}
</script>

<template>
  <div class="sm-page franchise-detail">
    <div class="sm-page__head">
      <div>
        <n-input
          v-model:value="nameDraft"
          size="small"
          class="franchise-detail__name"
          @blur="commitName"
          @keydown.enter.prevent="commitName"
        />
        <p class="sm-page__desc">
          {{
            t('franchiseMembers' /* i18n: {count} 部作品 */, {
              count: detail.franchise.value?.memberCount ?? 0,
            })
          }}
        </p>
      </div>
      <n-button quaternary size="small" @click="goBack">{{
        t('back' /* i18n: 上一步 */)
      }}</n-button>
    </div>

    <div v-if="detail.franchise.value?.description" class="sm-panel franchise-detail__desc">
      {{ detail.franchise.value.description }}
    </div>

    <div class="franchise-detail__add">
      <n-select
        v-model:value="pick"
        filterable
        remote
        clearable
        size="small"
        :options="options"
        :loading="searching"
        :placeholder="t('searchToAddWork' /* i18n: 搜索作品并加入系列 */)"
        @search="onSearch"
        @update:value="onPick"
      />
    </div>

    <n-spin :show="detail.loading.value">
      <div v-if="!detail.items.value.length" class="sm-empty">
        {{ t('franchiseEmpty' /* i18n: 系列还是空的。搜索作品加入。 */) }}
      </div>
      <ol v-else class="franchise-items">
        <li
          v-for="(item, index) in detail.items.value"
          :key="item.resourceId"
          class="franchise-item"
        >
          <span class="franchise-item__index">{{ index + 1 }}</span>
          <n-tag size="small" :bordered="false">{{ typeLabel(item.type) }}</n-tag>
          <button type="button" class="franchise-item__title" @click="openItem(item)">
            {{ item.title || t('untitledResource' /* i18n: 未命名资源 */) }}
          </button>
          <span v-if="item.note" class="sm-hint">{{ item.note }}</span>
          <span class="franchise-item__spacer" />
          <n-button
            size="tiny"
            quaternary
            :disabled="detail.busy.value || index === 0"
            @click="detail.move(item, 'up')"
          >
            �?
          </n-button>
          <n-button
            size="tiny"
            quaternary
            :disabled="detail.busy.value || index === detail.items.value.length - 1"
            @click="detail.move(item, 'down')"
          >
            �?
          </n-button>
          <n-button
            size="tiny"
            quaternary
            type="error"
            :disabled="detail.busy.value"
            @click="detail.remove(item)"
          >
            {{ t('remove' /* i18n: 移出 */) }}
          </n-button>
        </li>
      </ol>
    </n-spin>

    <div class="franchise-detail__danger">
      <n-button size="small" quaternary type="error" @click="detail.removeFranchise()">
        {{ t('deleteFranchise' /* i18n: 删除系列 */) }}
      </n-button>
    </div>
  </div>
</template>

<style scoped lang="less">
.franchise-detail {
  height: 100%;
  overflow: auto;
  padding: var(--sm-space-3);
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}

.franchise-detail__name {
  width: 320px;
  font-size: var(--sm-font-lg);
}

.franchise-detail__add {
  max-width: 420px;
}

.franchise-items {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
}

.franchise-item {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  padding: var(--sm-space-2);
  border-bottom: 1px solid var(--sm-color-border);
}

.franchise-item__index {
  width: 24px;
  color: var(--sm-color-text-muted);
  font-variant-numeric: tabular-nums;
}

.franchise-item__title {
  border: none;
  background: none;
  padding: 0;
  color: var(--sm-color-text);
  cursor: pointer;
  font-size: var(--sm-font-base);
}

.franchise-item__title:hover {
  color: var(--sm-color-primary);
}

.franchise-item__spacer {
  flex: 1;
}

.franchise-detail__danger {
  margin-top: auto;
  padding-top: var(--sm-space-3);
}
</style>
