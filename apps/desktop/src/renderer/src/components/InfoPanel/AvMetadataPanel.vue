<template>
  <section class="av-meta">
    <div class="av-meta__head">
      <span class="av-meta__eyebrow">{{ t('avMetadata' /* i18n: AV 元数据 */) }}</span>
      <n-button size="tiny" :loading="busy" @click="emit('recognize')">
        {{ t('recognizeAvMetadata' /* i18n: 识别番号 */) }}
      </n-button>
    </div>
    <dl class="av-meta__list">
      <div v-for="row in rows" :key="row.label" class="av-meta__row">
        <dt>{{ row.label }}</dt>
        <dd :title="row.value">{{ row.value }}</dd>
      </div>
    </dl>
    <p v-if="!rows.length" class="av-meta__empty">
      {{ t('avMetadataEmpty' /* i18n: 尚未识别；先点击“识别番号”，或在选集面板中使用刮削。 */) }}
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'
import { infoboxText } from '@/domain/infoPanelFormat'
import type { Resource } from '@/domain'

const props = defineProps<{
  resource: Resource
  busy: boolean
}>()

const emit = defineEmits<{
  recognize: []
}>()

const { t } = useI18n()

function infoValue(...keys: string[]): string {
  const rows = props.resource.catalog?.infobox ?? []
  for (const row of rows) {
    const key = String(row.key ?? '')
    if (keys.includes(key)) {
      const text = infoboxText(row.value)
      if (text) return text
    }
  }
  return ''
}

const avNumber = computed(() => infoValue('AV号') || props.resource.catalog?.sourceId || '')
const code = computed(() => infoValue('番号') || props.resource.catalog?.sourceId || avNumber.value)
const title = computed(
  () =>
    props.resource.catalog?.originalTitle || infoValue('番剧名称') || props.resource.title || '',
)

const rows = computed(() => {
  const values: Array<{ label: string; value: string }> = [
    { label: t('avNumber' /* i18n: AV 号 */), value: avNumber.value },
    { label: t('avCode' /* i18n: 番号 */), value: code.value },
    { label: t('avTitle' /* i18n: 番剧名称 */), value: title.value },
    {
      label: t('aired' /* i18n: 放送 */),
      value: props.resource.catalog?.date ?? infoValue('发行日期'),
    },
    { label: t('studio' /* i18n: 片商 */), value: infoValue('片商', '制作商', '製作商') },
    { label: t('publisher' /* i18n: 发行商 */), value: infoValue('发行商', '發行商') },
    { label: t('director' /* i18n: 导演 */), value: infoValue('导演', '導演') },
    { label: t('avActors' /* i18n: 演员 */), value: infoValue('演员', '演員') },
    { label: t('genres' /* i18n: 类别 */), value: infoValue('类别', '類別') },
    { label: t('duration' /* i18n: 时长 */), value: infoValue('时长', '時長', '長度') },
  ]
  return values.filter((row) => Boolean(row.value))
})
</script>

<style scoped>
.av-meta {
  padding: 12px 0;
  border-top: 1px solid var(--sm-color-border);
}

.av-meta__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.av-meta__eyebrow {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  letter-spacing: 0.08em;
}

.av-meta__list {
  display: grid;
  gap: 6px;
  margin: 0;
}

.av-meta__row {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr);
  gap: 8px;
  align-items: start;
}

.av-meta__row dt {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.av-meta__row dd {
  margin: 0;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.av-meta__empty {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  line-height: 1.6;
}
</style>
