<template>
  <section class="inspector">
    <div class="actions">
      <n-button v-if="canFindSimilar" size="small" @click="emit('similar')">
        {{ t('findSimilar' /* i18n: 找相似 */) }}
      </n-button>
      <n-button size="small" @click="emit('open-ai')">
        {{ t('openAiCenter' /* i18n: 打开 AI 中心 */) }}
      </n-button>
      <n-button v-if="id" :loading="loading" size="small" @click="refresh">
        {{ t('refresh' /* i18n: 刷新 */) }}
      </n-button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <article v-for="result in results" :key="result.capability" class="result">
      <div class="result-heading">
        <strong>{{ labels[result.capability] }}</strong>
        <small>{{ statusLabels[result.status] }}</small>
        <n-button
          size="tiny"
          :loading="running === result.capability"
          :disabled="running !== null"
          @click="run(result.capability)"
        >
          {{
            result.status === 'pending'
              ? t('runImageAnalysis' /* i18n: 运行 */)
              : t('rerunImageAnalysis' /* i18n: 重新运行 */)
          }}
        </n-button>
      </div>
      <small v-if="result.model" class="provenance">
        {{ [result.model, result.promptVersion, result.updatedAt].filter(Boolean).join(' · ') }}
      </small>
      <p v-if="result.error" class="error" role="alert">{{ result.error }}</p>
      <p v-if="result.caption">{{ result.caption }}</p>

      <template v-if="result.capability === 'ocr'">
        <template v-if="result.lines.length">
          <div v-if="imageUrl" class="ocr-preview">
            <img :src="imageUrl" :alt="resource.title" @error="usePreview = true" />
            <span
              v-for="(line, index) in result.lines"
              :key="index"
              class="ocr-box"
              :class="{ active: focusedLine === index }"
              :style="boxStyle(line.box)"
              aria-hidden="true"
            />
          </div>
          <ol class="ocr-lines">
            <li v-for="(line, index) in result.lines" :key="index">
              <button
                type="button"
                :aria-pressed="focusedLine === index"
                @click="focusedLine = focusedLine === index ? null : index"
              >
                {{ line.text }} <small>{{ Math.round(line.confidence * 100) }}%</small>
              </button>
            </li>
          </ol>
        </template>
        <p v-else-if="result.status === 'ready'">
          {{ t('noImageTextDetected' /* i18n: 未识别到文字 */) }}
        </p>
        <p v-else-if="result.legacyOcr">
          {{ t('legacyImageText' /* i18n: 旧版识图文字 */) }}<br />{{ result.legacyOcr }}
        </p>
      </template>

      <template v-if="result.capability === 'tags' && result.tags.length">
        <div class="actions">
          <n-checkbox
            v-for="tag in result.tags"
            :key="tag"
            :checked="appliedTags.has(tag) || selectedTags.includes(tag)"
            :disabled="appliedTags.has(tag) || applying"
            @update:checked="toggleTag(tag, $event)"
            >{{ tag }}</n-checkbox
          >
        </div>
        <n-button
          size="tiny"
          :loading="applying"
          :disabled="!selectedTags.length"
          @click="applyTags"
        >
          {{ t('applySelected' /* i18n: 应用选中 */) }}
        </n-button>
      </template>
    </article>
  </section>
</template>

<script setup lang="ts">
import { computed, toRef } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NCheckbox } from 'naive-ui'
import type { Resource } from '@/domain'
import { useImageInspection } from '@/hooks/useImageInspection'

const props = defineProps<{ resource: Resource; canFindSimilar: boolean }>()
const emit = defineEmits<{ similar: []; 'open-ai': []; 'tags-applied': [] }>()
const { t } = useI18n()
const {
  id,
  results,
  error,
  loading,
  running,
  applying,
  selectedTags,
  focusedLine,
  usePreview,
  appliedTags,
  imageUrl,
  refresh,
  run,
  toggleTag,
  applyTags,
} = useImageInspection(toRef(props, 'resource'), () => emit('tags-applied'))
const labels = computed(() => ({
  ocr: t('imageTextRecognition' /* i18n: OCR 文字识别 */),
  vector: t('imageVisualIndex' /* i18n: 视觉索引 */),
  caption: t('imageContentDescription' /* i18n: 图片描述 */),
  tags: t('imageTagSuggestions' /* i18n: 标签建议 */),
}))
const statusLabels = computed(() => ({
  pending: t('imageAnalysisPending' /* i18n: 待处理 */),
  ready: t('imageAnalysisReady' /* i18n: 已完成 */),
  error: t('imageAnalysisError' /* i18n: 失败 */),
}))

function boxStyle(points: [number, number][]): Record<string, string> {
  const x = points.map((point) => point[0])
  const y = points.map((point) => point[1])
  const left = Math.min(...x)
  const top = Math.min(...y)
  return {
    left: `${left * 100}%`,
    top: `${top * 100}%`,
    width: `${(Math.max(...x) - left) * 100}%`,
    height: `${(Math.max(...y) - top) * 100}%`,
  }
}
</script>

<style scoped lang="less">
.inspector {
  display: grid;
  gap: 12px;
  padding: 12px 0;
}
.actions,
.result-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.result {
  display: grid;
  gap: 6px;
  padding-top: 10px;
  border-top: 1px solid var(--sm-color-border);
  overflow-wrap: anywhere;
}
.result-heading strong {
  margin-right: auto;
}
.provenance,
small {
  color: var(--sm-color-text-muted);
}
.result p,
.error {
  margin: 0;
  white-space: pre-line;
}
.error {
  color: var(--sm-color-danger, #c44);
}
.ocr-preview {
  position: relative;
}
.ocr-preview img {
  display: block;
  width: 100%;
}
.ocr-box {
  position: absolute;
  box-sizing: border-box;
  border: 1px solid #f3be4b;
  pointer-events: none;
}
.ocr-box.active {
  border: 2px solid #ffd46a;
  background: #ffcb402e;
}
.ocr-lines {
  margin: 0;
  padding-left: 20px;
  max-height: 170px;
  overflow: auto;
}
.ocr-lines button {
  padding: 2px 3px;
  background: transparent;
  border: 0;
  color: inherit;
  text-align: left;
  cursor: pointer;
}
.ocr-lines button[aria-pressed='true'] {
  text-decoration: underline;
}
</style>
