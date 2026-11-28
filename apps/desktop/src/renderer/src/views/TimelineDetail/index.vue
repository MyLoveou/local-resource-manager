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
        <n-button v-if="savedView" size="small" @click="noteOpen = true">
          {{ t('ee52ffc8f0907a43') }}
        </n-button>
        <n-button v-if="savedView" size="small" @click="editOpen = true">
          {{ t('2058a4d2874aeb56') }}
        </n-button>
        <n-popconfirm
          v-if="savedView"
          :positive-text="t('2c3ce618b0eef584')"
          :negative-text="t('76882f60d46d99d1')"
          @positive-click="remove"
        >
          <template #trigger>
            <n-button size="small" type="error" ghost>
              {{ t('2c3ce618b0eef584') }}
            </n-button>
          </template>
          删除时间线不会删除资源。
        </n-popconfirm>
        <n-button size="small" @click="router.push('/timelines')">
          {{ t('10dad0f15fc9874e') }}
        </n-button>
      </div>
    </header>
    <div class="timeline-detail__bar">
      <span class="timeline-detail__scope">{{ scopeLabel }}</span>
      <n-button-group size="small">
        <n-button :type="layout === 'stream' ? 'primary' : 'default'" @click="setLayout('stream')">
          {{ t('8f7cfd14630b68e7') }}
        </n-button>
        <n-button :type="layout === 'grid' ? 'primary' : 'default'" @click="setLayout('grid')">
          {{ t('344540b4ac1b703c') }}
        </n-button>
      </n-button-group>
    </div>
    <div class="timeline-detail__body">
      <PhotoTimeline :scope="scope" :rules="rules" :layout="layout" hide-filters />
    </div>
    <TimelineEditorModal
      v-if="savedView"
      v-model:show="editOpen"
      :view="savedView"
      @saved="onSaved"
    />
    <TimelineNoteModal
      v-if="savedView"
      v-model:show="noteOpen"
      :saved-view-id="savedView.id"
      :note="viewNote"
      @saved="onNoteSaved"
      @deleted="viewNote = null"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NButtonGroup, NPopconfirm } from 'naive-ui'
import PhotoTimeline from '@/components/PhotoTimeline/index.vue'
import TimelineEditorModal from '@/components/TimelineEditorModal/index.vue'
import TimelineNoteModal from '@/components/TimelineNoteModal/index.vue'
import { notify } from '@/application/notify'
import {
  deleteSavedView,
  getSavedView,
  getSavedViewNote,
  type TimelineNote,
} from '@/infrastructure/http'
import { useLibraryStore } from '@/application/stores/library'
import type { SavedView, SavedViewFilters, TimelineScope } from '@/domain'
const route = useRoute()
const router = useRouter()
const library = useLibraryStore()
const savedView = ref<SavedView | null>(null)
const viewNote = ref<TimelineNote | null>(null)
const editOpen = ref(false)
const noteOpen = ref(false)
const layout = ref<'stream' | 'grid'>('stream')
function setLayout(next: 'stream' | 'grid'): void {
  layout.value = next
  const query = {
    ...route.query,
  }
  if (next === 'grid') query.view = 'grid'
  else delete query.view
  void router.replace({
    query,
  })
}
const scope = computed<TimelineScope>(() => savedView.value?.scope ?? 'media')
const rules = computed<SavedViewFilters>(
  () =>
    savedView.value?.filters ?? {
      image: {
        include: [],
        exclude: [],
      },
      video: {
        include: [],
        exclude: [],
      },
      tagIds: [],
      characterIds: [],
      personIds: [],
      includeUntimed: false,
    },
)
const title = computed(() => savedView.value?.name ?? t('9192c6bc565ab0ad'))
const scopeLabel = computed(() =>
  scope.value === 'media'
    ? t('0269734a3ad510b7')
    : scope.value === 'image'
      ? t('4b495f516f31bf40')
      : t('83b0495158a7f9ec'),
)
const subtitle = computed(() => {
  const filter = savedView.value?.filters
  if (!filter) return t('4579bd7181374e6b')
  const dates =
    filter.dateFrom || filter.dateTo
      ? `${filter.dateFrom ?? '…'} ~ ${filter.dateTo ?? '…'}`
      : t('edf37fd59ae0f260')
  return `${scopeLabel.value} · ${dates}`
})
async function load(): Promise<void> {
  const raw = String(route.params.id ?? 'all')
  if (raw === 'all') {
    savedView.value = null
    viewNote.value = null
    return
  }
  try {
    const view = await getSavedView(Number(raw))
    savedView.value = view
    viewNote.value = null
    if (view.id != null) {
      try {
        viewNote.value = await getSavedViewNote(view.id)
      } catch (error) {
        notify.fromError(error, {
          context: t('4935ab9050b72674'),
        })
      }
    }
  } catch (error) {
    notify.fromError(error, {
      context: t('a5463073fdbd1cd5'),
    })
    void router.replace('/timelines')
  }
}
function onSaved(next: SavedView): void {
  savedView.value = next
}
function onNoteSaved(note: TimelineNote): void {
  viewNote.value = note
}
async function remove(): Promise<void> {
  if (!savedView.value) return
  try {
    await deleteSavedView(savedView.value.id)
    library.invalidate({
      savedViews: true,
      home: true,
    })
    notify.toast.success(t('daa08d51b30de4c1'))
    void router.push('/timelines')
  } catch (error) {
    notify.fromError(error, {
      context: t('82a2c6f7565055d6'),
    })
  }
}
watch(
  () => route.params.id,
  () => {
    void load()
  },
)
watch(
  () => route.query.view,
  (raw) => {
    layout.value = raw === 'grid' ? 'grid' : 'stream'
  },
  {
    immediate: true,
  },
)
onMounted(() => {
  void load()
})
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
  background: var(--sm-color-bg-muted, #f5f5f5);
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
