<template>
  <div class="map-detail">
    <header class="map-detail__head">
      <div>
        <h2>{{ title }}</h2>
        <p>{{ subtitle }}</p>
      </div>
      <div class="map-detail__actions">
        <n-button v-if="view" size="small" @click="editOpen = true">
          {{ t('editRule' /* i18n: 编辑规则 */) }}
        </n-button>
        <n-popconfirm
          v-if="view"
          :positive-text="t('delete' /* i18n: 删除 */)"
          :negative-text="t('cancel' /* i18n: 取消 */)"
          @positive-click="remove"
        >
          <template #trigger>
            <n-button size="small" type="error" ghost>
              {{ t('delete' /* i18n: 删除 */) }}
            </n-button>
          </template>
          {{ t('hardcodedBDeleteMapRuleKeepsResources' /* i18n: 删除地图规则不会删除资源。 */) }}
        </n-popconfirm>
        <n-button size="small" @click="router.push(backPath)">
          {{ t('back2' /* i18n: 返回 */) }}
        </n-button>
      </div>
    </header>
    <div class="map-detail__bar">
      <span>{{ scopeLabel }}</span>
    </div>
    <div class="map-detail__body">
      <PhotoMap
        v-if="!loading"
        :key="JSON.stringify([scope, rules])"
        :scope="scope"
        :rules="rules"
      />
    </div>
    <TimelineEditorModal
      v-if="view"
      v-model:show="editOpen"
      kind="map"
      :view="view"
      @saved="onSaved"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NPopconfirm } from 'naive-ui'
import PhotoMap from '@/components/PhotoMap/index.vue'
import TimelineEditorModal from '@/components/TimelineEditorModal/index.vue'
import { emptyFilters, useSavedViewDetail } from '@/hooks/useSavedViewDetail'
import type { SavedViewFilters } from '@/domain'
const route = useRoute()
const router = useRouter()
const { view, loading, load, onSaved, remove, subtitle, title, scopeLabel, scope, backPath } =
  useSavedViewDetail('map')
const editOpen = ref(false)
const rules = computed<SavedViewFilters>(() => view.value?.filters ?? emptyFilters(true))
function loadFromRoute(): void {
  const raw = String(route.params.id ?? 'all')
  const id = Number(raw)
  if (raw !== 'all' && (!Number.isSafeInteger(id) || id <= 0)) {
    void router.replace(backPath.value)
    return
  }
  void load(raw === 'all' ? null : id)
}
watch(() => [route.params.type, route.params.id], loadFromRoute, { immediate: true })
</script>

<style scoped lang="less">
.map-detail {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.map-detail__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 20px 8px;

  h2 {
    margin: 0;
    font-size: 18px;
  }

  p {
    margin: 6px 0 0;
    color: var(--sm-color-text-muted);
    font-size: 12px;
  }
}

.map-detail__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.map-detail__bar {
  padding: 0 20px 8px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.map-detail__body {
  flex: 1;
  min-height: 0;
}
</style>
