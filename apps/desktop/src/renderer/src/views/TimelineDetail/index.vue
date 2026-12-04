<template>
  <div class="timeline-detail">
    <header class="timeline-detail__head">
      <div>
        <h2>{{ title }}</h2>
        <p>{{ subtitle }}</p>
        <div v-if="viewNote" class="timeline-detail__note">
          <strong v-if="viewNote.title">{{ viewNote.title }}</strong>
          <span v-if="viewNote.locationName">{{ viewNote.locationName }}</span>
          <p v-if="viewNote.body">
            {{ viewNote.body }}
          </p>
        </div>
      </div>
      <div class="timeline-detail__actions">
        <n-button v-if="view" size="small" @click="noteOpen = true">
          {{ t('note2' /* i18n: 备注 */) }}
        </n-button>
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
          {{ t('hardcodedBDeleteTimelineKeepsResources' /* i18n: 删除时间线不会删除资源。 */) }}
        </n-popconfirm>
        <n-button size="small" @click="router.push(backPath)">
          {{ t('back2' /* i18n: 返回 */) }}
        </n-button>
      </div>
    </header>
    <div class="timeline-detail__bar">
      <span class="timeline-detail__scope">{{ scopeLabel }}</span>
      <n-button-group size="small">
        <n-button :type="layout === 'stream' ? 'primary' : 'default'" @click="setLayout('stream')">
          {{ t('timeline' /* i18n: 时间线 */) }}
        </n-button>
        <n-button :type="layout === 'grid' ? 'primary' : 'default'" @click="setLayout('grid')">
          {{ t('grid' /* i18n: 网格 */) }}
        </n-button>
      </n-button-group>
    </div>
    <div class="timeline-detail__body">
      <PhotoTimeline v-if="!loading" :scope="scope" :rules="rules" :layout="layout" hide-filters />
    </div>
    <TimelineEditorModal v-if="view" v-model:show="editOpen" :view="view" @saved="onSaved" />
    <TimelineNoteModal
      v-if="view"
      v-model:show="noteOpen"
      :saved-view-id="view.id"
      :note="viewNote"
      @saved="viewNote = $event"
      @deleted="viewNote = null"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NButtonGroup, NPopconfirm } from 'naive-ui'
import PhotoTimeline from '@/components/PhotoTimeline/index.vue'
import TimelineEditorModal from '@/components/TimelineEditorModal/index.vue'
import TimelineNoteModal from '@/components/TimelineNoteModal/index.vue'
import { emptyFilters, useSavedViewDetail } from '@/hooks/useSavedViewDetail'
import { useSavedViewNote } from '@/hooks/useTimelineNotes'
import type { SavedViewFilters } from '@/domain'
const route = useRoute()
const router = useRouter()
const { view, loading, load, onSaved, remove, subtitle, title, scopeLabel, scope, backPath } =
  useSavedViewDetail('timeline')
const viewNote = useSavedViewNote(() => view.value?.id)
const editOpen = ref(false)
const noteOpen = ref(false)
const layout = ref<'stream' | 'grid'>('stream')
function setLayout(next: 'stream' | 'grid'): void {
  layout.value = next
  const query = { ...route.query }
  if (next === 'grid') query.view = 'grid'
  else delete query.view
  void router.replace({ query })
}
const rules = computed<SavedViewFilters>(() => view.value?.filters ?? emptyFilters(false))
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
watch(
  () => route.query.view,
  (raw) => {
    layout.value = raw === 'grid' ? 'grid' : 'stream'
  },
  { immediate: true },
)
</script>

<style scoped lang="less">
.timeline-detail {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.timeline-detail__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px 8px;

  h2 {
    margin: 0;
    font-size: 18px;
  }

  p {
    margin: 4px 0 0;
    color: var(--sm-color-text-muted);
    font-size: 12px;
  }
}

.timeline-detail__actions {
  display: flex;
  gap: 8px;
}

.timeline-detail__note {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 10px;
  margin-top: 8px;
  padding: 8px 10px;
  border-left: 3px solid var(--sm-color-primary, #6366f1);
  background: var(--sm-color-bg-muted);
  border-radius: 4px;
  font-size: 12px;
  line-height: 1.5;

  strong {
    font-size: 13px;
  }

  span {
    color: var(--sm-color-text-muted);
  }

  p {
    flex-basis: 100%;
    margin: 0;
    color: var(--sm-color-text-muted);
    white-space: pre-wrap;
  }
}

.timeline-detail__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 20px 8px;
}

.timeline-detail__scope {
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.timeline-detail__body {
  flex: 1;
  min-height: 0;
}
</style>
