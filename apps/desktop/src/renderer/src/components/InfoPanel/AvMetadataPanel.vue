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
    <div class="av-meta__magnets">
      <div class="av-meta__magnets-head">
        <span class="av-meta__eyebrow">{{ t('avMagnets' /* i18n: 磁力链接 */) }}</span>
        <n-button size="tiny" quaternary @click="editing = !editing">
          {{ editing ? t('done' /* i18n: 完成 */) : t('editMagnets' /* i18n: 编辑磁力 */) }}
        </n-button>
      </div>
      <n-input
        v-if="editing"
        type="textarea"
        size="small"
        :value="magnetsText"
        :autosize="{ minRows: 3, maxRows: 8 }"
        :placeholder="
          t('avMagnetsPlaceholder' /* i18n: 每行一个磁力链接，例如 magnet:?xt=urn:btih:… */)
        "
        @update:value="(value: string) => emit('update:magnetsText', value)"
      />
      <ul v-else-if="magnets.length" class="av-meta__magnet-list">
        <li v-for="(magnet, index) in magnets" :key="index" class="av-meta__magnet">
          <span class="av-meta__magnet-text" :title="magnet">{{ magnet }}</span>
          <n-button size="tiny" quaternary @click="copyMagnet(magnet)">
            {{ t('copyMagnet' /* i18n: 复制磁力 */) }}
          </n-button>
        </li>
      </ul>
      <p v-else class="av-meta__empty">{{ t('avMagnetsEmpty' /* i18n: 暂无磁力链接 */) }}</p>
      <p v-if="editing" class="av-meta__magnet-hint">
        {{ t('avMagnetsHint' /* i18n: 每行一条，可保存多条；点底部“保存”后生效。 */) }}
      </p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, useMessage } from 'naive-ui'
import { infoboxText } from '@/domain/infoPanelFormat'
import { normalizeMagnetLines } from '@/domain'
import type { Resource } from '@/domain'

const props = defineProps<{
  resource: Resource
  busy: boolean
  magnetsText: string
}>()

const emit = defineEmits<{
  recognize: []
  'update:magnetsText': [value: string]
}>()

const { t } = useI18n()
const message = useMessage()
const editing = ref(false)
const magnets = computed(() => normalizeMagnetLines(props.magnetsText))

async function copyMagnet(magnet: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(magnet)
    message.success(t('copied' /* i18n: 已复制 */))
  } catch (error) {
    console.error(error)
    message.error(t('copyFailed' /* i18n: 复制失败 */))
  }
}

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

.av-meta__magnets {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--sm-color-border);
}

.av-meta__magnets-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.av-meta__magnet-list {
  display: grid;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.av-meta__magnet {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  min-width: 0;
}

.av-meta__magnet-text {
  flex: 1;
  min-width: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  line-height: 1.5;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.av-meta__magnet-hint {
  margin: 6px 0 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}
</style>
