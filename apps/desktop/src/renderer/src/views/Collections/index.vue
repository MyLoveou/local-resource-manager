<template>
  <div class="collections">
    <div class="collections__head">
      <h2 class="collections__title">
        {{ t('collections' /* i18n: 合集 */) }}
      </h2>
      <n-input
        v-model:value="newTitle"
        size="small"
        :placeholder="t('newCollectionName' /* i18n: 新合集名称 */)"
        class="collections__input"
        @keydown.enter.prevent="submit"
      />
      <n-button size="small" type="primary" :disabled="!newTitle.trim() || busy" @click="submit">
        {{ t('new2' /* i18n: 新建 */) }}
      </n-button>
      <n-button size="small" quaternary @click="smartOpen = true">
        {{ t('smartCollection' /* i18n: 智能合集 */) }}
      </n-button>
      <span class="collections__spacer" />
      <n-checkbox
        size="small"
        :checked="viewOptions.includeCollected"
        @update:checked="(checked: boolean) => viewOptions.setIncludeCollected(checked)"
      >
        {{ t('showCollectionResourcesInMainLibrary' /* i18n: 主库显示合集内资源 */) }}
      </n-checkbox>
    </div>
    <div v-if="!collections.length && !loading" class="collections__empty">
      {{
        t(
          'noCollectionsYetEnterAName' /* i18n: 还没有合集。输入名称新建一个，把已有资源收成一组。 */,
        )
      }}
    </div>
    <div class="collections__grid">
      <CollectionCard
        v-for="collection in collections"
        :key="collection.id"
        :title="collection.title"
        :member-count="collection.memberCount"
        :previews="collection.previewThumbnails ?? []"
        :smart="!!collection.rule"
        @open="open(collection.id)"
      />
    </div>

    <n-modal
      v-model:show="smartOpen"
      preset="card"
      :title="t('smartCollection' /* i18n: 智能合集 */)"
      class="collections__modal"
    >
      <div class="collections__smart-form">
        <n-input
          v-model:value="smartTitle"
          size="small"
          :placeholder="t('smartCollectionName' /* i18n: 合集名称 */)"
        />
        <n-input
          v-model:value="smartQuery"
          size="small"
          :placeholder="t('smartCollectionQuery' /* i18n: 关键词：作者、标签或文件名 */)"
        />
        <n-select
          v-model:value="smartType"
          size="small"
          clearable
          :options="typeOptions"
          :placeholder="t('smartCollectionType' /* i18n: 全部类型 */)"
        />
        <n-select v-model:value="smartSort" size="small" :options="sortOptions" />
        <p class="collections__smart-hint">
          {{ t('smartCollectionHint' /* i18n: 合集成员随资源库自动更新，不能手动增删。 */) }}
        </p>
      </div>
      <template #footer>
        <div class="collections__modal-actions">
          <n-button size="small" @click="smartOpen = false">
            {{ t('cancel' /* i18n: 取消 */) }}
          </n-button>
          <n-button size="small" type="primary" :disabled="!canCreateSmart" @click="submitSmart">
            {{ t('createSmartCollection' /* i18n: 创建智能合集 */) }}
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
import { NButton, NCheckbox, NInput, NModal, NSelect } from 'naive-ui'
import CollectionCard from '@/components/CollectionCard/index.vue'
import { TYPE_PROFILES } from '@/domain'
import { useCollectionList } from '@/hooks/useCollectionList'

const {
  collections,
  newTitle,
  loading,
  busy,
  viewOptions,
  submit,
  open,
  smartOpen,
  smartTitle,
  smartQuery,
  smartType,
  smartSort,
  submitSmart,
} = useCollectionList()

const typeOptions = TYPE_PROFILES.filter((profile) => profile.type !== 'work_directory').map(
  (profile) => ({ label: profile.label, value: profile.type }),
)
const sortOptions = computed(() => [
  { label: t('smartSortCreated' /* i18n: 最近添加 */), value: 'createdAt' },
  { label: t('smartSortTitle' /* i18n: 标题 */), value: 'title' },
  { label: t('smartSortUpdated' /* i18n: 最近更新 */), value: 'updatedAt' },
])
const canCreateSmart = computed(
  () => !!smartTitle.value.trim() && (!!smartQuery.value.trim() || !!smartType.value),
)
</script>

<style scoped lang="less">
.collections {
  height: 100%;
  overflow: auto;
  padding: var(--sm-space-3);
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}

.collections__head {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
}

.collections__title {
  font-size: 16px;
  margin: 0;
}

.collections__input {
  width: 240px;
}

.collections__spacer {
  flex: 1;
}

.collections__empty {
  color: var(--sm-color-text-muted);
  font-size: 13px;
  margin-top: var(--sm-space-3);
}

.collections__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: var(--sm-space-2);
}

.collections__modal {
  width: min(460px, 92vw);
}

.collections__smart-form {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}

.collections__smart-hint {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.collections__modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sm-space-2);
}
</style>
