<template>
  <ScrapeConfirmQueue
    :show="show"
    :resource-ids="[resourceId]"
    :season="season"
    :allow-query="true"
    :initial-query="defaultQuery"
    :title="t('hardcodedCScrapeSeasonTitle' /* i18n: 刮削第 {season} 季 */, { season })"
    :query-placeholder="t('seasonNameWorkNameOrBangumi' /* i18n: 季名、作品名或 Bangumi 链接/ID */)"
    :query-empty-hint="
      t('enterASeasonNameWorkName' /* i18n: 请填写季名、作品名或 Bangumi 链接/ID */)
    "
    @update:show="emit('update:show', $event)"
    @applied="emit('applied')"
  />
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
/**
 * 季刮削只是「目标为某一季」的确认面板。
 *
 * 候选列表、预览、字段勾选、封面选择、轮询与错误处理都复用 ScrapeConfirmQueue，
 * 避免季路径再长出一套只读列表 + 裸「使用」按钮的旧界面。
 */
import { computed } from 'vue'
import ScrapeConfirmQueue from '@/components/ScrapeConfirmQueue/index.vue'
const props = defineProps<{
  show: boolean
  resourceId: number
  season: number
  seasonTitle?: string | null
  fallbackTitle?: string | null
}>()
const emit = defineEmits<{
  'update:show': [boolean]
  applied: []
}>()

/** 默认搜索词：季自己的名字优先；没有就用作品名 + 第 N 季 */
const defaultQuery = computed(() => {
  const base = (props.seasonTitle || props.fallbackTitle || '').trim()
  return base && !props.seasonTitle && props.season > 1
    ? t('name1SeasonName2' /* i18n: {name1} 第{name2}季 */, {
        name1: base,
        name2: props.season,
      })
    : base
})
</script>
