<template>
  <div class="collection-detail">
    <div class="collection-detail__head">
      <h2 class="collection-detail__title">
        {{ collection?.title ?? t('collections' /* i18n: 合集 */) }}
      </h2>
      <n-button size="small" :disabled="!collection" @click="openRename">
        {{ t('rename' /* i18n: 重命名 */) }}
      </n-button>
      <n-button
        v-if="comicEntries.length"
        size="small"
        type="primary"
        secondary
        @click="readComicsSequentially"
      >
        {{
          t('comicCollectionRead' /* i18n: 连续阅读漫画（{count}） */, {
            count: comicEntries.length,
          })
        }}
      </n-button>
      <n-button
        v-if="!isSmart"
        size="small"
        :disabled="selectedId === null"
        @click="moveSelected('up')"
      >
        {{ t('moveUp' /* i18n: 上移 */) }}
      </n-button>
      <n-button
        v-if="!isSmart"
        size="small"
        :disabled="selectedId === null"
        @click="moveSelected('down')"
      >
        {{ t('moveDown' /* i18n: 下移 */) }}
      </n-button>
      <n-button
        v-if="!isSmart"
        size="small"
        type="error"
        ghost
        :disabled="selectedId === null"
        @click="removeSelected"
      >
        {{ t('remove' /* i18n: 移出 */) }}
      </n-button>
      <n-button
        size="small"
        :disabled="members.length === 0"
        :loading="exporting"
        @click="exportToFolder"
      >
        {{ t('export' /* i18n: 导出 */) }}
      </n-button>
      <template v-if="exporting && exportProgress">
        <n-progress
          type="line"
          class="collection-detail__export-progress"
          :percentage="exportProgress.percent"
          :processing="exportProgress.running"
          :status="exportProgress.state === 'cancelled' ? 'warning' : 'default'"
        />
        <span class="collection-detail__export-text">
          {{ exportProgress.done }} / {{ exportProgress.total }}
        </span>
        <n-button size="tiny" :disabled="!exportProgress.running" @click="cancelExport">
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
      </template>
      <n-popconfirm
        :positive-text="t('delete' /* i18n: 删除 */)"
        :negative-text="t('cancel' /* i18n: 取消 */)"
        @positive-click="removeCollection"
      >
        <template #trigger>
          <n-button size="small" type="error" ghost>
            {{ t('deleteCollection' /* i18n: 删除合集 */) }}
          </n-button>
        </template>
        {{
          t(
            'hardcodedBDeleteCollectionKeepsResourcesConfirm' /* i18n: 删除合集不会删除资源本身，确定？ */,
          )
        }}
      </n-popconfirm>
      <n-button size="small" @click="goBack">
        {{ t('back2' /* i18n: 返回 */) }}
      </n-button>
    </div>
    <DetailStats :items="stats" />
    <div v-if="types.length > 1" class="collection-detail__types">
      <button
        v-for="item in typeTabs"
        :key="item.value"
        type="button"
        class="collection-detail__type"
        :class="{ 'collection-detail__type--active': activeType === item.value }"
        @click="activeType = item.value"
      >
        {{ item.label }}
      </button>
    </div>
    <div class="collection-detail__filters">
      <n-select
        v-if="activeType !== 'all'"
        v-model:value="categoryId"
        size="small"
        clearable
        filterable
        :placeholder="t('filterByCategory' /* i18n: 按分类筛选 */)"
        :options="categoryOptions"
        class="collection-detail__filter"
      />
      <n-select
        v-model:value="tagIds"
        size="small"
        multiple
        clearable
        filterable
        :placeholder="t('filterByTagAnd' /* i18n: 按标签筛选（AND） */)"
        :options="tagOptions"
        class="collection-detail__filter-tags"
      />
      <span class="collection-detail__count">
        {{ filteredMembers.length }} / {{ members.length }}
      </span>
    </div>
    <DetailPlaceholder
      v-if="loading && !collection"
      :loading="true"
      class="collection-detail__placeholder"
    />
    <DetailPlaceholder
      v-else-if="loadError && !collection"
      :loading="false"
      :error="loadError"
      class="collection-detail__placeholder"
      @retry="load"
    />
    <div v-else-if="!members.length && !loading" class="collection-detail__empty">
      {{
        t(
          'thisCollectionHasNoMembersYet' /* i18n: 合集还没有成员。在资源的右侧信息栏里「加入合集」。 */,
        )
      }}
    </div>
    <div v-else-if="!filteredMembers.length && !loading" class="collection-detail__empty">
      {{ t('noMembersMatchTheCurrentCategory' /* i18n: 没有匹配当前分类/标签的成员。 */) }}
    </div>
    <VirtualGrid
      v-else
      class="collection-detail__grid"
      :items="gridItems"
      :selected-ids="selectedId !== null ? [selectedId] : []"
      @card-click="onCardClick"
      @card-open="onCardOpen"
    />
    <n-modal
      v-model:show="renameOpen"
      class="sm-dialog--sm"
      preset="card"
      :title="t('rename' /* i18n: 重命名 */)"
      :header-style="{ fontSize: 'var(--sm-font-md)' }"
      :content-style="{ fontSize: 'var(--sm-font-base)' }"
    >
      <n-input
        v-model:value="renameTitle"
        :placeholder="t('newCollectionName' /* i18n: 新合集名称 */)"
        @keydown.enter.prevent="submitRename"
      />
      <n-input
        v-model:value="renameDescription"
        type="textarea"
        :rows="3"
        :placeholder="t('description' /* i18n: 简介 */)"
        class="rename-description"
      />
      <template #footer>
        <div class="sm-actions rename-actions">
          <n-button size="small" :disabled="renaming" @click="renameOpen = false">
            {{ t('cancel' /* i18n: 取消 */) }}
          </n-button>
          <n-button
            size="small"
            type="primary"
            :loading="renaming"
            :disabled="!renameTitle.trim()"
            @click="submitRename"
          >
            {{ t('save' /* i18n: 保存 */) }}
          </n-button>
        </div>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed } from 'vue'
import { NButton, NInput, NModal, NPopconfirm, NProgress, NSelect } from 'naive-ui'
import VirtualGrid from '@/components/VirtualGrid/index.vue'
import DetailStats from '@/components/DetailStats/index.vue'
import DetailPlaceholder from '@/components/DetailPlaceholder/index.vue'
import { useCollectionDetail } from '@/hooks/useCollectionDetail'

const {
  collection,
  members,
  loading,
  loadError,
  load,
  renameOpen,
  renameTitle,
  renameDescription,
  renaming,
  selectedId,
  activeType,
  categoryId,
  tagIds,
  categoryOptions,
  tagOptions,
  types,
  comicEntries,
  typeTabs,
  filteredMembers,
  gridItems,
  exporting,
  exportProgress,
  openRename,
  moveSelected,
  removeSelected,
  removeCollection,
  exportToFolder,
  cancelExport,
  goBack,
  readComicsSequentially,
  onCardClick,
  onCardOpen,
  submitRename,
} = useCollectionDetail()

const isSmart = computed(() => !!collection.value?.rule)
const stats = computed(() => [
  { label: t('members' /* i18n: 成员 */), value: members.value.length },
  { label: t('types' /* i18n: 类型 */), value: types.value.length },
  { label: t('selected' /* i18n: · 已选 */), value: filteredMembers.value.length },
])
</script>

<style scoped lang="less">
.collection-detail {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: var(--sm-space-3);
}

.collection-detail__head {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  flex-shrink: 0;
  margin-bottom: var(--sm-space-2);
}

.collection-detail__title {
  font-size: 16px;
  margin: 0 var(--sm-space-2) 0 0;
}

.collection-detail__grid {
  flex: 1;
  min-height: 0;
}

.collection-detail__export-progress {
  width: 180px;
  flex-shrink: 0;
}

.collection-detail__export-text {
  font-size: 12px;
  color: var(--sm-color-text-muted);
  font-variant-numeric: tabular-nums;
}

.collection-detail__types {
  display: flex;
  gap: 4px;
  padding: 6px 0;
}

.collection-detail__type {
  border: 0;
  background: transparent;
  color: var(--sm-color-text-muted);
  padding: 4px 8px;
  font-size: 12px;
  cursor: pointer;

  &--active {
    color: var(--sm-color-text);
    font-weight: 600;
    border-bottom: 2px solid var(--sm-color-accent);
  }
}

.collection-detail__filters {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  flex-shrink: 0;
  margin-bottom: var(--sm-space-2);
}

.collection-detail__filter {
  width: 160px;
}

.collection-detail__filter-tags {
  width: 260px;
}

.collection-detail__count {
  font-size: 12px;
  color: var(--sm-color-text-muted);
}

.collection-detail__empty {
  color: var(--sm-color-text-muted);
  font-size: 13px;
  margin-top: var(--sm-space-3);
}

.rename-actions {
  justify-content: flex-end;
}

.rename-description {
  margin-top: var(--sm-space-2);
}
</style>
