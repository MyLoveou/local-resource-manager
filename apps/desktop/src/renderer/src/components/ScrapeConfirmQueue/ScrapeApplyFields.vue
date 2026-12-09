<template>
  <div class="scrape-fields">
    <label class="scrape-fields__row">
      <n-checkbox :checked="applyTitle" @update:checked="$emit('update:applyTitle', $event)">{{
        t('title' /* i18n: 标题 */)
      }}</n-checkbox>
      <span class="scrape-fields__cmp">
        <span class="scrape-fields__old">{{ current.title || '—' }}</span>
        <span class="scrape-fields__new">{{ preview.title || '—' }}</span>
      </span>
    </label>
    <label class="scrape-fields__row">
      <n-checkbox
        :checked="applySynopsis"
        @update:checked="$emit('update:applySynopsis', $event)"
        >{{ t('description' /* i18n: 简介 */) }}</n-checkbox
      >
      <span class="scrape-fields__cmp">
        <span class="scrape-fields__old">{{ current.synopsis || '—' }}</span>
        <span class="scrape-fields__new scrape-fields__new--wrap">{{
          preview.synopsis || '—'
        }}</span>
      </span>
    </label>
    <label v-if="!seasonMode && !isAv" class="scrape-fields__row">
      <n-checkbox :checked="applyAuthor" @update:checked="$emit('update:applyAuthor', $event)">{{
        t('author' /* i18n: 作者 */)
      }}</n-checkbox>
      <span class="scrape-fields__cmp">
        <span class="scrape-fields__old">{{ current.author || '—' }}</span>
        <span class="scrape-fields__new">{{ preview.author || '—' }}</span>
      </span>
    </label>
    <label v-if="!seasonMode" class="scrape-fields__row">
      <n-checkbox :checked="applyTags" @update:checked="$emit('update:applyTags', $event)">{{
        t('tagsAppendOnly' /* i18n: 标签（只追加） */)
      }}</n-checkbox>
      <span class="scrape-fields__cmp">
        <span class="scrape-fields__old">{{ tagText(current.tags) }}</span>
        <span class="scrape-fields__new">{{ tagText(preview.tags) }}</span>
      </span>
    </label>
    <label class="scrape-fields__row">
      <n-checkbox :checked="applyCatalog" @update:checked="$emit('update:applyCatalog', $event)">{{
        t('workProfile' /* i18n: 作品档案 */)
      }}</n-checkbox>
      <span class="scrape-fields__cmp">
        <span class="scrape-fields__old">{{ current.catalogSummary || '—' }}</span>
        <span class="scrape-fields__new scrape-fields__new--wrap">{{ catalogPreviewText }}</span>
      </span>
    </label>
    <div class="scrape-fields__cover-block">
      <n-checkbox :checked="applyCover" @update:checked="$emit('update:applyCover', $event)">
        {{ t('cover' /* i18n: 封面 */) }}
      </n-checkbox>
      <div v-if="applyCover" class="scrape-fields__covers">
        <button
          v-for="url in preview.coverUrls"
          :key="url"
          type="button"
          class="scrape-fields__cover"
          :class="{ 'scrape-fields__cover--picked': pickedCover === url }"
          @click="$emit('update:pickedCover', url)"
        >
          <span class="scrape-fields__cover-media">
            <n-skeleton
              v-if="!loadedCovers[url] && !failedCovers[url]"
              width="72px"
              height="108px"
            />
            <img
              v-if="!failedCovers[url]"
              :class="{ 'scrape-fields__cover-img--ready': loadedCovers[url] }"
              :src="scrapeImageSrc(url)"
              :alt="t('coverCandidates' /* i18n: 封面候选 */)"
              referrerpolicy="no-referrer"
              @load="loadedCovers[url] = true"
              @error="failedCovers[url] = true"
            />
            <span v-else class="scrape-fields__cover-failed">{{
              t('noCover' /* i18n: 无封面 */)
            }}</span>
          </span>
        </button>
        <p v-if="preview.coverUrls.length === 0" class="scrape-fields__hint">
          {{ t('noCoverImageForThisItem' /* i18n: 此条无封面图 */) }}
        </p>
      </div>
      <n-checkbox
        v-if="preview.userCoverLocked && applyCover"
        :checked="replaceUserCover"
        @update:checked="$emit('update:replaceUserCover', $event)"
      >
        {{ t('overwriteMyManuallySetCover' /* i18n: 覆盖我手动指定的封面 */) }}
      </n-checkbox>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, reactive, watch } from 'vue'
import { NCheckbox, NSkeleton } from 'naive-ui'
import { scrapeImageSrc } from '@/infrastructure/http/scrape'
import { catalogInfoboxRows } from '@/domain/infoPanelFormat'
import type { ScrapeCurrent, ScrapePreview } from '@/domain'

const props = defineProps<{
  preview: ScrapePreview
  pickedCover: string | null
  /** 季目标：季没有作者/标签列，隐藏对应勾选 */
  seasonMode?: boolean
  applyTitle: boolean
  applySynopsis: boolean
  applyAuthor: boolean
  applyTags: boolean
  applyCatalog: boolean
  applyCover: boolean
  replaceUserCover: boolean
}>()

defineEmits<{
  'update:pickedCover': [string | null]
  'update:applyTitle': [boolean]
  'update:applySynopsis': [boolean]
  'update:applyAuthor': [boolean]
  'update:applyTags': [boolean]
  'update:applyCatalog': [boolean]
  'update:applyCover': [boolean]
  'update:replaceUserCover': [boolean]
}>()

const current = computed((): ScrapeCurrent => ({
  title: props.preview.current?.title ?? '',
  synopsis: props.preview.current?.synopsis,
  author: props.preview.current?.author,
  tags: props.preview.current?.tags ?? [],
  catalogSummary: props.preview.current?.catalogSummary,
}))

const loadedCovers = reactive<Record<string, boolean>>({})
const failedCovers = reactive<Record<string, boolean>>({})
watch(
  () => `${props.preview.sourceRef ?? ''}|${props.preview.coverUrls.join(',')}`,
  () => {
    for (const key of Object.keys(loadedCovers)) delete loadedCovers[key]
    for (const key of Object.keys(failedCovers)) delete failedCovers[key]
  },
)

const isAv = computed(() => {
  const ref = props.preview.sourceRef ?? ''
  const source = props.preview.catalog?.source ?? ''
  return (
    ref.startsWith('avcode:') || ref.startsWith('javbus:') || ['avcode', 'javbus'].includes(source)
  )
})

const catalogPreviewText = computed(() => {
  const catalog = props.preview.catalog
  if (!catalog) return props.preview.catalogSummary || '—'
  const parts: string[] = []
  if (catalog.nameCn) parts.push(catalog.nameCn)
  if (catalog.date) parts.push(catalog.date)
  if (catalog.platform) parts.push(catalog.platform)
  for (const row of catalogInfoboxRows(catalog.infobox).slice(0, 6)) {
    parts.push(`${row.key} ${row.text}`)
  }
  return parts.join(' · ') || props.preview.catalogSummary || '—'
})

function tagText(tags: string[] | undefined): string {
  if (!tags?.length) return '—'
  return tags.join('、')
}
</script>

<style scoped lang="less">
.scrape-fields {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
  min-width: 0;
  min-height: 0;
  flex: 1;
  overflow: auto;
}

.scrape-fields__row {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
}

.scrape-fields__cmp {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-left: 2px;
}

.scrape-fields__old {
  color: var(--sm-color-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.scrape-fields__new {
  color: var(--sm-color-text);
  font-size: 13px;
  overflow-wrap: anywhere;
}

.scrape-fields__new--wrap {
  max-height: 5.2em;
  overflow: auto;
  white-space: pre-wrap;
}

.scrape-fields__cover-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 12px;
}

.scrape-fields__covers {
  display: flex;
  flex-wrap: nowrap;
  gap: 8px;
  overflow-x: auto;
}

.scrape-fields__cover {
  padding: 0;
  border: 1px solid var(--sm-color-border);
  background: transparent;
  cursor: pointer;
  border-radius: var(--sm-radius-control);
  flex-shrink: 0;
}

.scrape-fields__cover-media {
  position: relative;
  display: block;
  width: 72px;
  height: 108px;
  overflow: hidden;
  border-radius: var(--sm-radius-control);
}

.scrape-fields__cover img {
  position: absolute;
  inset: 0;
  width: 72px;
  height: 108px;
  object-fit: cover;
  display: block;
  background: var(--sm-color-bg-muted);
  opacity: 0;
  transition: opacity 120ms ease;
}

.scrape-fields__cover img.scrape-fields__cover-img--ready {
  opacity: 1;
}

.scrape-fields__cover-failed {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 108px;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
  background: var(--sm-color-bg-muted);
  text-align: center;
}

.scrape-fields__cover--picked {
  outline: 2px solid var(--sm-color-primary);
  outline-offset: -2px;
}

.scrape-fields__hint {
  margin: 0;
  font-size: 12px;
  color: var(--sm-color-text-muted);
}
</style>
