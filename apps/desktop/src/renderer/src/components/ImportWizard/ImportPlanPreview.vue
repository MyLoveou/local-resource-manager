<template>
  <section class="import-plan">
    <strong v-if="plan.title">{{ plan.title }}</strong>
    <p class="source">{{ path }}</p>
    <p :role="plan.ok ? undefined : 'alert'">{{ plan.message }}</p>
    <ul v-if="plan.details.length">
      <li v-for="(line, index) in plan.details" :key="index">{{ line }}</li>
    </ul>
    <ul v-if="plan.duplicates.length">
      <li v-for="file in plan.duplicates" :key="file">{{ file }}</li>
    </ul>
    <details v-if="excluded.length">
      <summary>{{ t('excludeFromImport' /* i18n: 本次排除 */) }} · {{ excluded.length }}</summary>
      <ul>
        <li v-for="file in excluded" :key="file">{{ file }}</li>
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
const excluded = computed(() => {
  const plan = props.plan
  if (!plan.ok && plan.code !== 'plan_duplicate') return []
  const included = new Set([
    ...plan.extras.map((item) => item.file),
    ...plan.seasons.flatMap((season) => season.episodes.map((ep) => ep.file)),
  ])
  return (plan.sourceFiles ?? []).filter((file) => !included.has(file))
})
const { t } = useI18n()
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
.source,
.import-plan small {
  color: var(--sm-color-text-muted);
}
</style>
