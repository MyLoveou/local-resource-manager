<template>
  <section class="info-panel-section">
    <img
      v-if="coverUrl"
      class="info-panel-cover"
      :class="{ 'info-panel-cover--open': isImage }"
      :src="coverUrl"
      :alt="t('58f9578337079e9e')"
      decoding="async"
      @click="emit('open-viewer')"
    />
    <div class="info-panel-title" :title="resource.title">
      {{ resource.title }}
    </div>
    <div class="info-panel-meta">{{ t('a455578786f455c7') }} {{ typeLabel }}</div>
    <div v-if="resource.storageKind === 'indexed'" class="info-panel-meta">
      {{ t('55bf4607f381860f') }} {{ launchPathLabel }}
    </div>
  </section>
  <section class="info-panel-section">
    <div class="info-panel-section-title">
      {{ isSeries ? t('c790184454829d06') : t('cc7d1c7baf1713f7') }}
    </div>
    <template v-if="isSeries">
      <SeasonPanel
        :resource-id="resource.id"
        :seasons="resource.seasons ?? []"
        :season="season"
        :fallback-title="resource.title"
        :resource-cover="resource.thumbnailPath ?? resource.coverUrl ?? null"
        :resource-catalog="resource.catalog ?? null"
        :resource-synopsis="resource.synopsis ?? null"
        :extras="resource.extras ?? []"
        @update:season="emit('update:season', $event)"
        @refresh="emit('refresh')"
      />
    </template>
    <template v-else>
      <div v-if="shown(formatLabel)" class="info-panel-meta">
        {{ t('843f2b26592f476c') }} {{ formatLabel }}
      </div>
      <div class="info-panel-meta">{{ t('8b0887169477422a') }} {{ sizeLabel }}</div>
    </template>
    <div class="info-panel-meta">{{ t('825c4c611ebeddda') }} {{ resource.createdAt || '—' }}</div>
    <div v-if="resource.status === 'trashed'" class="info-panel-meta">
      {{ t('2c3ce618b0eef584') }} {{ resource.deletedAt || '—' }}
    </div>
    <template v-if="isImage">
      <div v-if="shown(resolutionLabel)" class="info-panel-meta">
        {{ t('f203ca98d7172b9d') }} {{ resolutionLabel }}
      </div>
      <div v-if="shown(takenAtLabel)" class="info-panel-meta">
        {{ t('14bb1e0803f257d7') }} {{ takenAtLabel }}
      </div>
      <div v-if="shown(cameraLabel)" class="info-panel-meta">
        {{ t('306cd1178daf3672') }} {{ cameraLabel }}
      </div>
      <div v-if="shown(lensLabel)" class="info-panel-meta">
        {{ t('1ead264bdcc3e281') }} {{ lensLabel }}
      </div>
      <div v-if="shown(isoLabel)" class="info-panel-meta">ISO {{ isoLabel }}</div>
      <div v-if="shown(apertureLabel)" class="info-panel-meta">
        {{ t('e1ce7f3fffdeab3a') }} {{ apertureLabel }}
      </div>
      <div v-if="shown(shutterLabel)" class="info-panel-meta">
        {{ t('87f7eed553293497') }} {{ shutterLabel }}
      </div>
      <div class="info-panel-meta">
        <n-checkbox
          :checked="timelineEffective"
          :disabled="timelineBusy"
          @update:checked="(value: boolean) => emit('toggle-timeline', value)"
        >
          {{ t('f282cd199619351c') }}
        </n-checkbox>
      </div>
      <div v-if="hasGps || resource.mapVisible === true" class="info-panel-meta">
        <n-checkbox
          :checked="mapEffective"
          :disabled="mapBusy"
          @update:checked="(value: boolean) => emit('toggle-map', value)"
        >
          {{ t('ac7f32175b559e23') }}
        </n-checkbox>
      </div>
    </template>
    <template v-else-if="isVideo">
      <div v-if="shown(resolutionLabel)" class="info-panel-meta">
        {{ t('f203ca98d7172b9d') }} {{ resolutionLabel }}
      </div>
      <div v-if="shown(clarityText)" class="info-panel-meta">
        {{ t('7941a5af99b1d05d') }} {{ clarityText }}
      </div>
      <div v-if="shown(durationLabel)" class="info-panel-meta">
        {{ t('3ce9c6c7ce544f7b') }} {{ durationLabel }}
      </div>
      <div v-if="shown(fpsLabel)" class="info-panel-meta">
        {{ t('2545c79f0028ab52') }} {{ fpsLabel }}
      </div>
      <div v-if="shown(bitrateLabel)" class="info-panel-meta">
        {{ t('e2301e72d123544f') }} {{ bitrateLabel }}
      </div>
      <div v-if="audioTrackCount > 1" class="info-panel-meta">
        {{ t('a22f91db9172e016') }} {{ audioTrackCount }} 条
      </div>
      <div v-if="shown(qualityText)" class="info-panel-meta">
        {{ t('ba717b0a6c3911c6') }} {{ qualityText }}
      </div>
      <div v-if="shown(takenAtLabel)" class="info-panel-meta">
        {{ t('14bb1e0803f257d7') }} {{ takenAtLabel }}
      </div>
      <div class="info-panel-meta">
        <n-checkbox
          :checked="timelineEffective"
          :disabled="timelineBusy"
          @update:checked="(value: boolean) => emit('toggle-timeline', value)"
        >
          {{ t('f282cd199619351c') }}
        </n-checkbox>
      </div>
      <div v-if="hasGps || resource.mapVisible === true" class="info-panel-meta">
        <n-checkbox
          :checked="mapEffective"
          :disabled="mapBusy"
          @update:checked="(value: boolean) => emit('toggle-map', value)"
        >
          {{ t('ac7f32175b559e23') }}
        </n-checkbox>
      </div>
      <div v-if="subtitleNames.length" class="info-panel-meta">
        {{ t('398e2cc4c083d306') }} {{ subtitleNames.join('、') }}
      </div>
    </template>
  </section>
  <section v-if="(resource.synopsis || resource.catalog) && !isSeries" class="info-panel-section">
    <div class="info-panel-section-title">
      {{ t('45c759d21de8f0e3') }}
    </div>
    <div v-if="resource.synopsis" class="info-panel-synopsis">
      {{ resource.synopsis }}
    </div>
    <div v-if="resource.catalog?.nameCn" class="info-panel-meta">
      {{ t('bc5205c289ecfe01') }} {{ resource.catalog.nameCn }}
    </div>
    <div v-if="resource.catalog?.originalTitle" class="info-panel-meta">
      {{ t('f35fe79d6616c55e') }} {{ resource.catalog.originalTitle }}
    </div>
    <div v-if="resource.catalog?.date" class="info-panel-meta">
      {{ t('8f6282fcbb7374d3') }} {{ resource.catalog.date }}
    </div>
    <div v-if="resource.catalog?.platform" class="info-panel-meta">
      {{ t('10abfd9fbead6a91') }} {{ resource.catalog.platform }}
    </div>
    <div v-if="resource.catalog?.eps != null" class="info-panel-meta">
      {{ t('d6859adefd300689') }} {{ resource.catalog.eps }}
    </div>
    <div v-if="resource.catalog?.siteScore != null" class="info-panel-meta">
      {{ t('45b7f3d38b47028d') }} {{ resource.catalog.siteScore }}
    </div>
    <div v-for="row in catalogInfobox" :key="row.key" class="info-panel-meta">
      {{ row.key }} {{ row.text }}
    </div>
  </section>
  <section class="info-panel-section">
    <div class="info-panel-section-title">
      {{ t('2089471ff577b2ca') }}
    </div>
    <template v-if="shown(synopsis)">
      <div class="info-panel-label">
        {{ t('a4f09ea4f62f5a54') }}
      </div>
      <n-input
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 5 }"
        :value="synopsis"
        :placeholder="t('3b52432dcefcb798')"
        @update:value="emit('update:synopsis', $event)"
      />
    </template>
    <template v-if="shown(description)">
      <div class="info-panel-label">
        {{ t('816529efdb3e4800') }}
      </div>
      <n-input
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 5 }"
        :value="description"
        :placeholder="t('4a6e41b17ef6f2b9')"
        @update:value="emit('update:description', $event)"
      />
    </template>
    <template v-if="shown(author)">
      <div class="info-panel-label">
        {{ t('770721a5f6b9060a') }}
      </div>
      <n-input
        :value="author"
        :placeholder="t('a63e5fc489d51243')"
        @update:value="emit('update:author', $event)"
      />
    </template>
    <template v-if="isImage && shown(takenAtLocal)">
      <div class="info-panel-label">
        {{ t('14bb1e0803f257d7') }}
      </div>
      <input
        class="info-panel-taken"
        type="datetime-local"
        :value="takenAtLocal"
        @input="onTakenAtInput"
      />
    </template>
    <div class="info-panel-label">
      {{ t('8867880ddf4e34c7') }}
    </div>
    <div class="info-panel-todos">
      <div
        v-for="todo in resource.todos ?? []"
        :key="todo.id ?? todo.content"
        class="info-panel-todo"
      >
        <n-checkbox
          :checked="todo.done"
          :disabled="todo.id == null || todoBusy"
          @update:checked="(value: boolean) => emit('toggle-todo', todo, value)"
        />
        <n-input
          size="tiny"
          :value="todo.content"
          :disabled="todo.id == null || todoBusy"
          @keydown.enter.prevent="(e: KeyboardEvent) => emit('todo-rename-enter', e, todo)"
          @blur="(e: FocusEvent) => emit('todo-rename-blur', todo, e)"
        />
        <n-button
          size="tiny"
          quaternary
          :disabled="todo.id == null || todoBusy"
          @click="emit('remove-todo', todo)"
        >
          {{ t('98aead1e9c955074') }}
        </n-button>
      </div>
      <div class="info-panel-todo-add">
        <n-input
          :value="todoInput"
          size="small"
          :placeholder="t('6b3fc69bd4605b4d')"
          @update:value="emit('update:todo-input', $event)"
          @keydown.enter.prevent="(e: KeyboardEvent) => emit('todo-add-enter', e)"
        />
      </div>
    </div>
    <template v-if="isWork">
      <div class="info-panel-label">
        {{ t('ee52ffc8f0907a43') }}
      </div>
      <div class="info-panel-todos">
        <div v-for="note in workNotes" :key="note.id" class="info-panel-note">
          <div class="info-panel-note-title">
            {{ note.title || t('ee52ffc8f0907a43') }}
          </div>
          <div class="info-panel-note-body">
            {{ note.content }}
          </div>
          <n-button
            size="tiny"
            quaternary
            :disabled="noteBusy"
            @click="emit('remove-note', note.id)"
          >
            {{ t('98aead1e9c955074') }}
          </n-button>
        </div>
        <n-input
          size="small"
          :value="noteTitle"
          :placeholder="t('0befa149e78b620c')"
          :disabled="noteBusy"
          @update:value="emit('update:note-title', $event)"
        />
        <n-input
          type="textarea"
          size="small"
          :autosize="{ minRows: 2, maxRows: 4 }"
          :value="noteContent"
          :placeholder="t('df0b25f6d031d53d')"
          :disabled="noteBusy"
          @update:value="emit('update:note-content', $event)"
          @keydown.enter.exact.prevent="emit('add-note')"
        />
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed } from 'vue'
import { NButton, NCheckbox, NInput } from 'naive-ui'
import SeasonPanel from '@/components/SeasonPanel/index.vue'
import { resolveCardImageUrl } from '@/infrastructure/http'
import { revealablePath } from '@/infrastructure/shell/openLibraryFile'
import { formatBytes, infoboxText, shown } from '@/domain/infoPanelFormat'
import {
  FILE_ROLE,
  RESOURCE_TYPE_LABEL,
  clarityLabel,
  consumeKindOf,
  formatBitrate,
  formatDuration,
  formatFps,
  formatResolution,
  isSeriesResourceType,
  qualityLabel,
  takenAtToLocalInput,
} from '@/domain'
import type { Resource, ResourceFile, ResourceTodo } from '@/domain'

const props = defineProps<{
  resource: Resource
  season: number
  synopsis: string
  description: string
  author: string
  takenAtLocal: string
  todoInput: string
  todoBusy: boolean
  noteTitle: string
  noteContent: string
  noteBusy: boolean
  workNotes: { id: string; title: string; content: string }[]
  timelineBusy: boolean
  mapBusy: boolean
  audioTrackCount: number
}>()

const emit = defineEmits<{
  refresh: []
  'update:season': [value: number]
  'update:synopsis': [value: string]
  'update:description': [value: string]
  'update:author': [value: string]
  'update:taken-at-local': [value: string]
  'open-viewer': []
  'toggle-timeline': [value: boolean]
  'toggle-map': [value: boolean]
  'update:todo-input': [value: string]
  'todo-add-enter': [event: KeyboardEvent]
  'todo-rename-enter': [event: KeyboardEvent, todo: ResourceTodo]
  'todo-rename-blur': [todo: ResourceTodo, event: FocusEvent]
  'toggle-todo': [todo: ResourceTodo, value: boolean]
  'remove-todo': [todo: ResourceTodo]
  'update:note-title': [value: string]
  'update:note-content': [value: string]
  'add-note': []
  'remove-note': [id: string]
}>()

const primaryFile = computed<ResourceFile | undefined>(() => {
  const files = props.resource.files ?? []
  return files.find((f) => f.role === FILE_ROLE.PRIMARY) ?? files[0]
})
const typeLabel = computed(() => RESOURCE_TYPE_LABEL[props.resource.type])
const consume = computed(() => consumeKindOf(props.resource.type))
const isVideo = computed(() => consume.value === 'overlay-video')
const isImage = computed(() => consume.value === 'overlay-image')
const isSeries = computed(() => isSeriesResourceType(props.resource.type))
const isWork = computed(() => props.resource.type === 'work_directory')
const hasGps = computed(() => {
  const file = primaryFile.value
  return file?.exifLat != null && file?.exifLng != null
})
const timelineEffective = computed(() => {
  const row = props.resource
  if (row.type !== 'image' && row.type !== 'video') return false
  if (row.timelineVisible === true) return true
  if (row.timelineVisible === false) return false
  return Boolean(primaryFile.value?.exifTakenAt)
})
const mapEffective = computed(() => {
  const row = props.resource
  if (row.type !== 'image' && row.type !== 'video') return false
  if (row.mapVisible === true) return true
  if (row.mapVisible === false) return false
  return hasGps.value
})
const sizeLabel = computed(() => formatBytes(primaryFile.value?.size))
const formatLabel = computed(() => primaryFile.value?.format || '—')
const resolutionLabel = computed(() =>
  formatResolution(primaryFile.value?.width, primaryFile.value?.height),
)
const takenAtLabel = computed(() => {
  const local = takenAtToLocalInput(primaryFile.value?.exifTakenAt)
  return local ? local.replace('T', ' ') : '—'
})
const cameraLabel = computed(() => primaryFile.value?.exifCamera || '—')
const lensLabel = computed(() => primaryFile.value?.exifLens || '—')
const isoLabel = computed(() => {
  const iso = primaryFile.value?.exifIso
  return iso != null && iso > 0 ? String(iso) : '—'
})
const apertureLabel = computed(() => primaryFile.value?.exifAperture || '—')
const shutterLabel = computed(() => primaryFile.value?.exifShutter || '—')
const durationLabel = computed(() => formatDuration(primaryFile.value?.duration))
const fpsLabel = computed(() => formatFps(primaryFile.value?.fps))
const bitrateLabel = computed(() => formatBitrate(primaryFile.value?.bitrate))
const clarityText = computed(() =>
  clarityLabel(primaryFile.value?.width, primaryFile.value?.height),
)
const qualityText = computed(() =>
  qualityLabel(
    primaryFile.value?.width,
    primaryFile.value?.height,
    primaryFile.value?.fps,
    primaryFile.value?.bitrate,
    primaryFile.value?.codec,
  ),
)
const subtitleNames = computed(() =>
  (props.resource.files ?? [])
    .filter((f) => f.role === FILE_ROLE.SUBTITLE)
    .map((f) => f.path.replace(/\\/g, '/').split('/').pop() || f.path),
)
const coverUrl = computed(() => resolveCardImageUrl(props.resource))
const catalogInfobox = computed(() => {
  const rows = props.resource.catalog?.infobox ?? []
  const out: {
    key: string
    text: string
  }[] = []
  for (const row of rows) {
    const key = String(row.key ?? '')
    if (!key || key === t('bc5205c289ecfe01') || key === t('928be92df889adec')) continue
    const text = infoboxText(row.value)
    if (!text) continue
    out.push({
      key,
      text,
    })
    if (out.length >= 8) break
  }
  return out
})
const launchPathLabel = computed(() => revealablePath(props.resource) ?? '—')

function onTakenAtInput(event: Event): void {
  emit('update:taken-at-local', (event.target as HTMLInputElement).value)
}
</script>

<style scoped lang="less">
.info-panel-section-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--sm-color-text);
  margin-top: var(--sm-space-2);
}

.info-panel-cover {
  display: block;
  width: 100%;
  max-width: 100%;
  max-height: 180px;
  object-fit: contain;

  &--open {
    cursor: zoom-in;
  }
}

.info-panel-title {
  font-weight: 600;
  margin: 8px 0;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.info-panel-synopsis {
  font-size: 12px;
  white-space: pre-wrap;
  margin-top: 8px;
  max-height: 160px;
  overflow: auto;
}

.info-panel-meta,
.info-panel-label {
  font-size: 12px;
  color: var(--sm-color-text-muted);
  margin-top: 8px;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.info-panel-taken {
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  margin-top: 4px;
  padding: 6px 8px;
  font-size: 13px;
  color: var(--sm-color-text);
  background: var(--sm-color-bg-surface);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
}

.info-panel-todos {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 4px;
  min-width: 0;
}

.info-panel-todo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.info-panel-todo :deep(.n-input) {
  flex: 1;
  min-width: 0;
}

.info-panel-todo-add {
  margin-top: 4px;
  min-width: 0;
}

.info-panel-note {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 4px 8px;
  min-width: 0;
}

.info-panel-note-title,
.info-panel-note-body {
  overflow-wrap: anywhere;
  word-break: break-word;
}

.info-panel-note-body {
  grid-column: 1;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}
</style>
