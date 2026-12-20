<template>
  <section class="import-plan">
    <strong v-if="plan.title">{{ plan.title }}</strong>
    <p class="source">{{ path }}</p>
    <p :role="plan.ok ? undefined : 'alert'">{{ plan.message }}</p>
    <ul v-if="detailLines.length">
      <li v-for="(line, index) in detailLines" :key="index">{{ line }}</li>
    </ul>
    <ul v-if="plan.duplicates.length">
      <li v-for="file in plan.duplicates" :key="file">{{ file }}</li>
    </ul>
    <details v-if="excluded.length">
      <summary>{{ t('excludeFromImport' /* i18n: 本次排除 */) }} · {{ excluded.length }}</summary>
      <ul>
        <li v-for="file in excluded" :key="file">
          {{ file }}
          <span v-if="reasonFor(file)" class="import-plan__reason">{{ reasonFor(file) }}</span>
        </li>
      </ul>
    </details>
    <details v-for="season in plan.seasons" :key="season.season" open>
      <summary>
        {{ t('hardcodedCSeasonNumber' /* i18n: 第 {season} 季 */, { season: season.season }) }}
        ·
        {{ t('hardcodedCEpisodeCount' /* i18n: {count} 集 */, { count: season.episodes.length }) }}
      </summary>
      <ul>
        <li v-for="ep in season.episodes" :key="ep.episode">
          {{ String(ep.episode).padStart(2, '0') }} · {{ ep.title || ep.file }}
          <small v-if="ep.title && ep.title !== ep.file">{{ ep.file }}</small>
        </li>
      </ul>
    </details>
    <details v-if="plan.extras.length" open>
      <summary>{{ t('specials' /* i18n: 特典 */) }} · {{ plan.extras.length }}</summary>
      <ul>
        <li v-for="extra in plan.extras" :key="extra.file">
          {{ extra.title }}
          <small v-if="extra.title !== extra.file">{{ extra.file }}</small>
        </li>
      </ul>
    </details>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { computed } from 'vue'
import type { ImportPreview } from '@/hooks/useLibraryImport'

const props = defineProps<{ path: string; plan: ImportPreview }>()
const { t } = useI18n()
const ignoredByFile = computed(
  () => new Map((props.plan.ignored ?? []).map((item) => [item.file, item.reason])),
)
/** 被忽略项已在「本次排除」里带原因展示，details 里不再重复（也避免暴露绝对路径）。 */
const detailLines = computed(() =>
  props.plan.details.filter((line) => {
    const file = line.split(' · ')[0].replace(/\\/g, '/')
    return !ignoredByFile.value.has(file)
  }),
)
const excluded = computed(() => {
  const plan = props.plan
  if (!plan.ok && plan.code !== 'plan_duplicate') return []
  const included = new Set([
    ...plan.extras.map((item) => item.file),
    ...plan.seasons.flatMap((season) => season.episodes.map((ep) => ep.file)),
  ])
  return (plan.sourceFiles ?? []).filter((file) => !included.has(file))
})
function reasonLabel(reason: string): string {
  const index = reason.indexOf(':')
  const kind = index === -1 ? reason : reason.slice(0, index)
  const value = index === -1 ? '' : reason.slice(index + 1)
  switch (kind) {
    case 'pattern':
      return t('ignoredByPattern' /* i18n: 规则 {pattern} */, { pattern: value })
    case 'extension':
      return t('ignoredByExtension' /* i18n: 扩展名 {extension} */, { extension: value })
    case 'depth':
      return t('ignoredByDepth' /* i18n: 目录层级过深 */)
    default:
      return t('ignoredBySize' /* i18n: 文件过小 */)
  }
}
function reasonFor(file: string): string {
  const reason = ignoredByFile.value.get(file)
  return reason ? reasonLabel(reason) : ''
}
</script>

<style scoped lang="less">
.import-plan {
  padding: 10px 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: 6px;
  max-height: 285px;
  overflow: auto;
  overflow-wrap: anywhere;
}
.import-plan p {
  margin: 2px 0 8px;
}
.import-plan ul {
  margin: 4px 0 8px;
  padding-left: 20px;
}
.import-plan small {
  display: block;
}
.import-plan__reason {
  margin-left: 6px;
  padding: 0 4px;
  border-radius: 4px;
  font-size: 11px;
  color: var(--sm-color-text-muted);
  background: var(--sm-color-border);
}
.source,
.import-plan small {
  color: var(--sm-color-text-muted);
}
</style>
