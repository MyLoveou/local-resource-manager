<template>
  <div class="scrape-cands" role="listbox">
    <template v-for="group in groups" :key="group.source">
      <div class="scrape-cands__group">{{ group.label }} · {{ group.items.length }}</div>
      <button
        v-for="(item, index) in group.items"
        :key="item.id ?? `${item.jobId}-${item.url}-${index}`"
        type="button"
        class="scrape-cands__item"
        :class="{ 'scrape-cands__item--picked': pickedId === item.id }"
        role="option"
        :aria-selected="pickedId === item.id"
        @click="$emit('pick', item.id ?? null)"
      >
        <span v-if="thumbSrc(item.thumbnailUrl)" class="scrape-cands__thumb-wrap">
          <n-skeleton
            v-if="!loadedThumbs[item.thumbnailUrl!] && !failedThumbs[item.thumbnailUrl!]"
            width="48px"
            height="72px"
          />
          <img
            v-if="!failedThumbs[item.thumbnailUrl!]"
            class="scrape-cands__thumb"
            :class="{ 'scrape-cands__thumb--ready': loadedThumbs[item.thumbnailUrl!] }"
            :src="thumbSrc(item.thumbnailUrl)"
            alt=""
            referrerpolicy="no-referrer"
            @load="loadedThumbs[item.thumbnailUrl!] = true"
            @error="failedThumbs[item.thumbnailUrl!] = true"
          />
          <span v-else class="scrape-cands__thumb scrape-cands__thumb--failed">{{
            t('noCover' /* i18n: 无封面 */)
          }}</span>
        </span>
        <div>
          <div class="scrape-cands__title">
            {{ item.title }}
          </div>
          <div class="scrape-cands__src">
            {{ item.source }}
          </div>
        </div>
      </button>
    </template>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, reactive } from 'vue'
import { NSkeleton } from 'naive-ui'
import { scrapeImageSrc } from '@/infrastructure/http/scrape'
import type { Candidate } from '@/domain'
const props = defineProps<{
  candidates: Candidate[]
  pickedId: number | null
}>()
const loadedThumbs = reactive<Record<string, boolean>>({})
const failedThumbs = reactive<Record<string, boolean>>({})
defineEmits<{
  pick: [number | null]
}>()

/** 渠道显示名；每渠道的结果单独成组，互不混合。 */
const SOURCE_LABEL: Record<string, string> = {
  bangumi: 'Bangumi',
  mikan: t('mikan' /* i18n: 蜜柑 */),
  bilibili: t('bilibili' /* i18n: B 站 */),
  tmdb: 'TMDB',
  mangadex: 'MangaDex',
  infracomic: t('infraComicSource' /* i18n: infra 漫画 */),
  avcode: t('avcodeSource' /* i18n: 本地番号 */),
  javbus: 'JavBus',
  og: t('web' /* i18n: 网页 */),
}
const groups = computed(() => {
  const order: string[] = []
  const buckets = new Map<string, Candidate[]>()
  for (const item of props.candidates) {
    const source = item.source || 'other'
    if (!buckets.has(source)) {
      buckets.set(source, [])
      order.push(source)
    }
    buckets.get(source)!.push(item)
  }
  return order.map((source) => ({
    source,
    label: SOURCE_LABEL[source] ?? source,
    items: buckets.get(source)!,
  }))
})
function thumbSrc(url: string | null | undefined): string | undefined {
  if (!url) return undefined
  try {
    const parsed = new URL(url)
    if (parsed.protocol === 'https:' || parsed.protocol === 'http:') return scrapeImageSrc(url)
  } catch {
    return undefined
  }
  return undefined
}
</script>

<style scoped lang="less">
.scrape-cands {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 240px;
  flex-shrink: 0;
  max-height: 100%;
  min-height: 0;
  overflow: auto;
  padding: 2px;
}

.scrape-cands__group {
  margin-top: 4px;
  font-size: var(--sm-font-xs);
  font-weight: 600;
  color: var(--sm-color-text-muted);
}

.scrape-cands__item {
  display: flex;
  gap: 8px;
  text-align: left;
  border: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  border-radius: var(--sm-radius-control);
  padding: 6px;
  cursor: pointer;
}

.scrape-cands__item--picked {
  outline: 2px solid var(--sm-color-primary);
  outline-offset: -2px;
}

.scrape-cands__thumb-wrap {
  position: relative;
  display: block;
  width: 48px;
  height: 72px;
  flex-shrink: 0;
  overflow: hidden;
}

.scrape-cands__thumb {
  position: absolute;
  inset: 0;
  width: 48px;
  height: 72px;
  object-fit: cover;
  background: var(--sm-color-bg-muted);
  opacity: 0;
  transition: opacity 120ms ease;
}

.scrape-cands__thumb--ready {
  opacity: 1;
}

.scrape-cands__thumb--failed {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
  opacity: 1;
}

.scrape-cands__title {
  font-size: var(--sm-font-base);
}

.scrape-cands__src {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
</style>
