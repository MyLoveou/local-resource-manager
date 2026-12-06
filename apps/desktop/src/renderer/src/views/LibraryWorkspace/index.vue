<template>
  <div class="library-workspace">
    <div class="library-workspace__bar">
      <BrowseControls
        :type="type"
        :placeholder="t('searchTitlesTagsFileNames' /* i18n: 搜索标题、标签、文件名 */)"
      />
      <GameHistory v-if="type === 'game'" />
      <div v-if="featureNav.length" class="library-workspace__views">
        <n-button
          v-for="item in featureNav"
          :key="item.key"
          quaternary
          size="tiny"
          @click="router.push({ name: item.route, params: { type } })"
        >
          {{ item.label }}
        </n-button>
      </div>
    </div>

    <div class="library-workspace__body">
      <CategoryTreePanel
        :nodes="tree"
        :selected-id="session.categoryIds[0] ?? null"
        :uncategorized="session.uncategorized"
        @select="selectCategory"
        @manage="openManage"
        @create-child="openCreateChild"
      />
      <section class="library-workspace__content">
        <ResourceBrowser :key="`${type}-grid`" :type="type" :empty-hint="emptyHint" hide-controls />
      </section>
    </div>
    <CategoryManageModal
      v-model:show="manageOpen"
      :type="type"
      :nodes="tree"
      :initial-parent-id="manageParentId"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { useRouter } from 'vue-router'
import { NButton } from 'naive-ui'
import CategoryTreePanel from '@/components/CategoryTreePanel/index.vue'
import CategoryManageModal from '@/components/CategoryManageModal/index.vue'
import BrowseControls from '@/components/BrowseControls/index.vue'
import ResourceBrowser from '@/components/ResourceBrowser/index.vue'
import GameHistory from '@/components/GameHistory.vue'
import { useLibraryWorkspace } from '@/hooks/useLibraryWorkspace'

const router = useRouter()
const {
  type,
  session,
  tree,
  emptyHint,
  featureNav,
  manageOpen,
  manageParentId,
  openManage,
  openCreateChild,
  selectCategory,
} = useLibraryWorkspace()
</script>

<style scoped lang="less">
.library-workspace {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.library-workspace__bar {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: 12px;
  min-width: 0;
  padding: 6px 20px;
  border-bottom: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
}

.library-workspace__bar :deep(.browse-controls) {
  flex: 1 1 auto;
  min-width: 0;
}

.library-workspace__views {
  display: flex;
  flex-shrink: 0;
  gap: 2px;
}

.library-workspace__body {
  flex: 1;
  min-height: 0;
  display: flex;
}

.library-workspace__content {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
</style>
