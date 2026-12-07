<template>
  <section class="info-panel-section">
    <img
      v-if="coverUrl"
      class="info-panel-cover"
      :class="{ 'info-panel-cover--open': isImage }"
      :src="coverUrl"
      :alt="t('cover' /* i18n: 封面 */)"
      decoding="async"
      @click="emit('open-viewer')"
    />
    <div class="info-panel-title" :title="resource.title">
      {{ resource.title }}
    </div>
    <div class="info-panel-meta">{{ t('type' /* i18n: 类型 */) }} {{ typeLabel }}</div>
    <div v-if="resource.type === 'novel'" class="info-panel-meta">
      <n-button size="tiny" @click="openReader">{{ t('readNovel' /* i18n: 开始阅读 */) }}</n-button>
    </div>
    <AvMetadataPanel
      v-if="resource.type === 'av'"
      :resource="resource"
      :busy="avBusy"
      @recognize="emit('recognize-av')"
    />
    <GameStats v-if="resource.type === 'game' && resource.id != null" :resource-id="resource.id" />
    <GameSavePanel
      v-if="resource.type === 'game' && resource.id != null"
      :resource-id="resource.id"
    />
    <div v-if="resource.storageKind === 'indexed'" class="info-panel-meta">
      {{ t('sourcePath' /* i18n: 源路径 */) }} {{ launchPathLabel }}
    </div>
  </section>
  <section class="info-panel-section">
    <div class="info-panel-section-title">
      {{ isSeries ? t('seasonInfo' /* i18n: 季资料 */) : t('technicalInfo' /* i18n: 技术信息 */) }}
    </div>
    <template v-if="isSeries">
      <SeasonPanel
        :resource-id="resource.id"
        :allow-scrape="canScrapeResourceType(resource.type)"
        :seasons="resource.seasons ?? []"
        :season="season"
        :fallback-title="resource.title"
        :resource-cover="resource.thumbnailPath ?? resource.coverUrl ?? null"
        :resource-catalog="resource.catalog ?? null"
        :resource-synopsis="resource.synopsis ?? null"
        :show-catalog-details="resource.type !== 'av'"
        :extras="resource.extras ?? []"
        @update:season="emit('update:season', $event)"
        @refresh="emit('refresh')"
      />
    </template>
    <template v-else>
      <div v-if="shown(formatLabel)" class="info-panel-meta">
        {{ t('format' /* i18n: 格式 */) }} {{ formatLabel }}
      </div>
      <div class="info-panel-meta">{{ t('size2' /* i18n: 大小 */) }} {{ sizeLabel }}</div>
    </template>
    <div class="info-panel-meta">
      {{ t('create' /* i18n: 创建 */) }} {{ resource.createdAt || '—' }}
    </div>
    <div v-if="resource.status === 'trashed'" class="info-panel-meta">
      {{ t('delete' /* i18n: 删除 */) }} {{ resource.deletedAt || '—' }}
    </div>
    <template v-if="isImage">
      <div v-if="shown(resolutionLabel)" class="info-panel-meta">
        {{ t('resolution' /* i18n: 分辨率 */) }} {{ resolutionLabel }}
      </div>
      <div v-if="shown(takenAtLabel)" class="info-panel-meta">
        {{ t('taken' /* i18n: 拍摄 */) }} {{ takenAtLabel }}
      </div>
      <div v-if="shown(cameraLabel)" class="info-panel-meta">
        {{ t('camera' /* i18n: 机身 */) }} {{ cameraLabel }}
      </div>
      <div v-if="shown(lensLabel)" class="info-panel-meta">
        {{ t('lens' /* i18n: 镜头 */) }} {{ lensLabel }}
      </div>
      <div v-if="shown(isoLabel)" class="info-panel-meta">ISO {{ isoLabel }}</div>
      <div v-if="shown(apertureLabel)" class="info-panel-meta">
        {{ t('aperture' /* i18n: 光圈 */) }} {{ apertureLabel }}
      </div>
      <div v-if="shown(shutterLabel)" class="info-panel-meta">
        {{ t('shutter' /* i18n: 快门 */) }} {{ shutterLabel }}
      </div>
    </template>
    <template v-else-if="isVideo">
      <div v-if="shown(resolutionLabel)" class="info-panel-meta">
        {{ t('resolution' /* i18n: 分辨率 */) }} {{ resolutionLabel }}
      </div>
      <div v-if="shown(clarityText)" class="info-panel-meta">
        {{ t('resolution2' /* i18n: 清晰度 */) }} {{ clarityText }}
      </div>
      <div v-if="shown(durationLabel)" class="info-panel-meta">
        {{ t('duration' /* i18n: 时长 */) }} {{ durationLabel }}
      </div>
      <div v-if="shown(fpsLabel)" class="info-panel-meta">
        {{ t('frameRate' /* i18n: 帧率 */) }} {{ fpsLabel }}
      </div>
      <div v-if="shown(bitrateLabel)" class="info-panel-meta">
        {{ t('bitrate' /* i18n: 码率 */) }} {{ bitrateLabel }}
      </div>
      <div v-if="shown(audioCodecLabel)" class="info-panel-meta">
        {{ t('audioCodec' /* i18n: 音频编码 */) }} {{ audioCodecLabel }}
      </div>
      <div v-if="shown(audioChannelsLabel)" class="info-panel-meta">
        {{ t('audioChannels' /* i18n: 声道 */) }} {{ audioChannelsLabel }}
      </div>
      <div v-if="shown(audioLanguageLabel)" class="info-panel-meta">
        {{ t('audioLanguage' /* i18n: 音轨语言 */) }} {{ audioLanguageLabel }}
      </div>
      <div v-if="audioTrackCount > 1" class="info-panel-meta">
        {{ t('hardcodedCAudioTrackCount' /* i18n: 音轨 {count} 条 */, { count: audioTrackCount }) }}
      </div>
      <div v-if="shown(qualityText)" class="info-panel-meta">
        {{ t('quality' /* i18n: 画质 */) }} {{ qualityText }}
      </div>
      <div v-if="shown(takenAtLabel)" class="info-panel-meta">
        {{ t('taken' /* i18n: 拍摄 */) }} {{ takenAtLabel }}
      </div>
    </template>
    <template v-if="supportsPhotoViews">
      <div class="info-panel-meta">
        <n-checkbox
          :checked="timelineEffective"
          :disabled="timelineBusy"
          @update:checked="(value: boolean) => emit('toggle-timeline', value)"
        >
          {{ t('includeInTimeline' /* i18n: 计入时间线 */) }}
        </n-checkbox>
      </div>
      <div v-if="hasGps || resource.mapVisible === true" class="info-panel-meta">
        <n-checkbox
          :checked="mapEffective"
          :disabled="mapBusy"
          @update:checked="(value: boolean) => emit('toggle-map', value)"
        >
          {{ t('addToMap' /* i18n: 加入地图 */) }}
        </n-checkbox>
      </div>
    </template>
    <div v-if="isVideo && subtitleNames.length" class="info-panel-meta">
      {{ t('subtitles' /* i18n: 字幕 */) }}
      {{ subtitleNames.join(t('hardcodedCListSeparator' /* i18n: 、 */)) }}
    </div>
  </section>
  <section v-if="(resource.synopsis || resource.catalog) && !isSeries" class="info-panel-section">
    <div class="info-panel-section-title">
      {{ t('workInfo' /* i18n: 作品资料 */) }}
    </div>
    <div v-if="resource.synopsis" class="info-panel-synopsis">
      {{ resource.synopsis }}
    </div>
    <div v-if="resource.catalog?.nameCn" class="info-panel-meta">
      {{ t('chineseTitle' /* i18n: 中文名 */) }} {{ resource.catalog.nameCn }}
    </div>
    <div v-if="resource.catalog?.originalTitle" class="info-panel-meta">
      {{ t('originalTitle' /* i18n: 原名 */) }} {{ resource.catalog.originalTitle }}
    </div>
    <div v-if="resource.catalog?.date" class="info-panel-meta">
      {{ t('aired' /* i18n: 放送 */) }} {{ resource.catalog.date }}
    </div>
    <div v-if="resource.catalog?.platform" class="info-panel-meta">
      {{ t('platform' /* i18n: 平台 */) }} {{ resource.catalog.platform }}
    </div>
    <div v-if="resource.catalog?.eps != null" class="info-panel-meta">
      {{ t('episodes' /* i18n: 集数 */) }} {{ resource.catalog.eps }}
    </div>
    <div v-if="resource.catalog?.siteScore != null" class="info-panel-meta">
      {{ t('siteRating' /* i18n: 站点评分 */) }} {{ resource.catalog.siteScore }}
    </div>
    <div v-for="row in catalogInfobox" :key="row.key" class="info-panel-meta">
      {{ row.key }} {{ row.text }}
    </div>
  </section>
  <section class="info-panel-section">
    <div class="info-panel-section-title">
      {{ t('edit' /* i18n: 编辑 */) }}
    </div>
    <template v-if="shown(synopsis)">
      <div class="info-panel-label">
        {{ t('workDescription' /* i18n: 作品简介 */) }}
      </div>
      <n-input
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 5 }"
        :value="synopsis"
        :placeholder="t('synopsisFromTheSiteOrWritten' /* i18n: 站点或自行填写的作品简介 */)"
        @update:value="emit('update:synopsis', $event)"
      />
    </template>
    <template v-if="shown(description)">
      <div class="info-panel-label">
        {{ t('myReview' /* i18n: 我的评价 */) }}
      </div>
      <n-input
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 5 }"
        :value="description"
        :placeholder="
          t('yourRatingOfThisWorkScraping' /* i18n: 你对这部作品的评价，刮削不会覆盖 */)
        "
        @update:value="emit('update:description', $event)"
      />
    </template>
    <template v-if="shown(author)">
      <div class="info-panel-label">
        {{ t('author' /* i18n: 作者 */) }}
      </div>
      <n-input
        :value="author"
        :placeholder="t('optional' /* i18n: 可选 */)"
        @update:value="emit('update:author', $event)"
      />
    </template>
    <template v-if="isImage && shown(takenAtLocal)">
      <div class="info-panel-label">
        {{ t('taken' /* i18n: 拍摄 */) }}
      </div>
      <input
        class="info-panel-taken"
        type="datetime-local"
        :value="takenAtLocal"
        @input="onTakenAtInput"
      />
    </template>
    <template
      v-if="
        isImage &&
        (primaryFile?.dominantColor || primaryFile?.iccProfile || primaryFile?.colorSpace)
      "
    >
      <div class="info-panel-label">
        {{ t('colorProfile' /* i18n: 色彩 */) }}
      </div>
      <div class="info-panel-color">
        <span
          v-if="primaryFile?.dominantColor"
          class="info-panel-color__swatch"
          :style="{ backgroundColor: primaryFile.dominantColor }"
        />
        <span class="info-panel-color__text">
          {{
            [primaryFile?.iccProfile, primaryFile?.colorSpace].filter(Boolean).join(' · ') || '—'
          }}
        </span>
      </div>
    </template>
    <div class="info-panel-label">
      {{ t('toDo' /* i18n: 待办 */) }}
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
          {{ t('del' /* i18n: 删 */) }}
        </n-button>
      </div>
      <div class="info-panel-todo-add">
        <n-input
          :value="todoInput"
          size="small"
          :placeholder="t('pressEnterToAdd' /* i18n: 回车添加 */)"
          @update:value="emit('update:todo-input', $event)"
          @keydown.enter.prevent="(e: KeyboardEvent) => emit('todo-add-enter', e)"
        />
      </div>
    </div>
    <template v-if="isWork">
      <div class="info-panel-label">
        {{ t('note2' /* i18n: 备注 */) }}
      </div>
      <div class="info-panel-todos">
        <div v-for="note in workNotes" :key="note.id" class="info-panel-note">
          <div class="info-panel-note-title">
            {{ note.title || t('note2' /* i18n: 备注 */) }}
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
            {{ t('del' /* i18n: 删 */) }}
          </n-button>
        </div>
        <n-input
          size="small"
          :value="noteTitle"
          :placeholder="t('title' /* i18n: 标题 */)"
          :disabled="noteBusy"
          @update:value="emit('update:note-title', $event)"
        />
        <n-input
          type="textarea"
          size="small"
          :autosize="{ minRows: 2, maxRows: 4 }"
          :value="noteContent"
          :placeholder="t('contentPressEnterToAdd' /* i18n: 内容，回车添加 */)"
          :disabled="noteBusy"
          @update:value="emit('update:note-content', $event)"
          @keydown.enter.exact.prevent="emit('add-note')"
        />
      </div>
      <WorkProjectPanel v-if="resource.id != null" :resource-id="resource.id" />
      <WorkDirectoryTree v-if="resource.id != null" :resource-id="resource.id" />
    </template>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NCheckbox, NInput } from 'naive-ui'
import SeasonPanel from '@/components/SeasonPanel/index.vue'
import AvMetadataPanel from '@/components/InfoPanel/AvMetadataPanel.vue'
import GameStats from '@/components/InfoPanel/GameStats.vue'
import GameSavePanel from '@/components/InfoPanel/GameSavePanel.vue'
import WorkDirectoryTree from '@/components/WorkDirectoryTree/index.vue'
import WorkProjectPanel from '@/components/InfoPanel/WorkProjectPanel.vue'
import { resolveCardImageUrl } from '@/infrastructure/http'
import { revealablePath } from '@/infrastructure/shell/openLibraryFile'
import { catalogInfoboxRows, formatBytes, shown } from '@/domain/infoPanelFormat'
import { photoViewScopeFor } from '@/domain/capabilities'
import {
  FILE_ROLE,
  canScrapeResourceType,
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
  avBusy: boolean
}>()

const emit = defineEmits<{
  refresh: []
  'recognize-av': []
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

const router = useRouter()

function openReader(): void {
  if (props.resource.id != null) void router.push(`/read/${props.resource.id}`)
}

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
const supportsPhotoViews = computed(() => photoViewScopeFor(props.resource.type) !== undefined)
const hasGps = computed(() => {
  const file = primaryFile.value
  return file?.exifLat != null && file?.exifLng != null
})
const timelineEffective = computed(() => {
  const row = props.resource
  if (row.timelineVisible === true) return true
  if (row.timelineVisible === false) return false
  return Boolean(primaryFile.value?.exifTakenAt)
})
const mapEffective = computed(() => {
  const row = props.resource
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
const audioCodecLabel = computed(() => primaryFile.value?.audioCodec || '—')
const audioChannelsLabel = computed(() => {
  const channels = primaryFile.value?.audioChannels
  return channels != null && channels > 0 ? String(channels) : '—'
})
const audioLanguageLabel = computed(() => primaryFile.value?.audioLanguage?.toUpperCase() || '—')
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
const catalogInfobox = computed(() => catalogInfoboxRows(props.resource.catalog?.infobox))
const launchPathLabel = computed(() => revealablePath(props.resource) ?? '—')

function onTakenAtInput(event: Event): void {
  emit('update:taken-at-local', (event.target as HTMLInputElement).value)
}
</script>

<style scoped lang="less">
.info-panel-section-title {
  margin-top: var(--sm-space-3);
  margin-bottom: var(--sm-space-1);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.info-panel-cover {
  display: block;
  width: 100%;
  max-width: 100%;
  max-height: 188px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  object-fit: contain;

  &--open {
    cursor: zoom-in;
  }
}

.info-panel-title {
  margin: 8px 0;
  color: var(--sm-color-text);
  font-size: var(--sm-font-md);
  font-weight: 600;
  line-height: var(--sm-line-tight);
  overflow-wrap: anywhere;
  word-break: break-word;
}

.info-panel-synopsis {
  margin-top: 8px;
  max-height: 160px;
  overflow: auto;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-base);
  white-space: pre-wrap;
}

.info-panel-meta,
.info-panel-label {
  margin-top: 6px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-tight);
  overflow-wrap: anywhere;
  word-break: break-word;
}

.info-panel-color {
  display: flex;
  gap: 8px;
  align-items: center;
  min-height: 24px;
}

.info-panel-color__swatch {
  width: 18px;
  height: 18px;
  flex: none;
  border-radius: var(--sm-radius-sm);
  border: 1px solid var(--sm-color-border);
}

.info-panel-color__text {
  overflow-wrap: anywhere;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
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
