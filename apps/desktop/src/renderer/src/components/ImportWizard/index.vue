<template>
  <n-modal
    :show="visible"
    preset="card"
    :title="t('937222df3c4b7aa5')"
    style="width: 520px"
    :mask-closable="!busy"
    :closable="!busy"
    @update:show="onShow"
  >
    <div v-if="step === 'type'" class="wizard-step">
      <p class="hint">
        {{ t('27a4e0976e106d2a') }}
      </p>
      <n-radio-group v-model:value="resourceType">
        <n-space>
          <n-radio v-for="item in ENABLED_IMPORT_TYPES" :key="item.value" :value="item.value">
            {{ item.label }}
          </n-radio>
        </n-space>
      </n-radio-group>
      <div v-if="preview" class="wizard-preview">
        <p class="hint">
          {{ preview.message }}
        </p>
        <p class="muted">
          {{ t('5bc5377c51ccc5f6') }}
        </p>
        <div v-if="preview.seasons.length" class="wizard-preview__body">
          <div
            v-for="season in preview.seasons"
            :key="season.season"
            class="wizard-preview__season"
          >
            <strong
              >{{ t('d1021b4e1b82c0c6') }} {{ season.season }} 季 ·
              {{ season.episodes.length }} 集</strong
            >
            <ul>
              <li v-for="ep in season.episodes" :key="ep.episode">
                {{ String(ep.episode).padStart(2, '0') }}
                <span v-if="ep.title"> · {{ ep.title }}</span>
              </li>
            </ul>
          </div>
        </div>
        <p v-if="preview.extras.length" class="muted">
          {{ t('aa9f3194aea5872f') }} {{ preview.extras.length }} 个：{{
            preview.extras
              .slice(0, 5)
              .map((item: PreviewExtra) => item.title)
              .join('、')
          }}
        </p>
        <ul v-if="preview.details.length" class="details">
          <li v-for="(line, index) in preview.details" :key="index">
            {{ line }}
          </li>
        </ul>
      </div>
      <div class="actions">
        <n-button type="primary" @click="goSource">
          {{ t('4554f4f75da64394') }}
        </n-button>
      </div>
    </div>

    <div v-else-if="step === 'source'" class="wizard-step">
      <p class="hint">
        {{ t('a2f3f9d9d392f2d1') }}
      </p>
      <n-radio-group v-model:value="sourceKind">
        <n-space>
          <n-radio v-if="allowsFileSource(resourceType)" :value="SourceKind.FILE">
            {{ t('67f435fbbfd50d0a') }}
          </n-radio>
          <n-radio :value="SourceKind.DIRECTORY">
            {{ t('4452fe3ae0f6cfc8') }}
          </n-radio>
        </n-space>
      </n-radio-group>
      <template v-if="allowsMultipleStorage">
        <p class="hint">
          {{ t('e40f1076131b030a') }}
        </p>
        <n-radio-group v-model:value="storageKind">
          <n-space vertical>
            <n-radio value="indexed">
              {{ t('1bdb9ec1b89a3a4a') }}
            </n-radio>
            <n-radio value="owned">
              {{ t('3b6d743182d58dc8') }}
            </n-radio>
          </n-space>
        </n-radio-group>
      </template>
      <div v-if="isTimelineMedia" class="timeline-toggle">
        <n-checkbox
          :checked="timelineVisible"
          :disabled="busy"
          @update:checked="(checked: boolean) => (timelineVisible = checked)"
        >
          {{ t('441b3b3d2563bdd1') }}
        </n-checkbox>
      </div>
      <div v-if="isMapMedia" class="timeline-toggle">
        <n-checkbox
          :checked="mapVisible"
          :disabled="busy"
          @update:checked="(checked: boolean) => (mapVisible = checked)"
        >
          {{ t('c2d77e10d4b0886b') }}
        </n-checkbox>
      </div>
      <div class="timeline-toggle">
        <n-checkbox :checked="aiTitle" :disabled="busy" @update:checked="onAiTitleChange">
          {{ t('c3d146db9001eb5b') }}
        </n-checkbox>
      </div>
      <p class="hint">
        {{ t('5710e18ed922abde') }}
      </p>
      <n-select
        v-model:value="categoryIds"
        multiple
        filterable
        clearable
        :placeholder="t('d1fc20c378da6761')"
        :options="categoryOptions"
        :disabled="busy"
      />
      <n-select
        v-model:value="tagIds"
        multiple
        filterable
        clearable
        :placeholder="t('726d7973877d1f09')"
        :options="tagOptions"
        :disabled="busy"
      />
      <div class="actions">
        <n-button :disabled="busy" @click="step = 'type'">
          {{ t('09a7c7c35152e427') }}
        </n-button>
        <n-button :disabled="busy || sourceKind !== 'directory'" @click="previewStructure">
          {{ t('dcf7e0610b5bf2c8') }}
        </n-button>
        <n-button type="primary" :disabled="busy" @click="pickAndImport">
          {{ t('37f67750a9adb763') }}
        </n-button>
      </div>
    </div>

    <div v-else class="wizard-step">
      <p class="hint">
        {{ phaseLabel }}
      </p>
      <n-progress type="line" :percentage="percent" :processing="busy" />
      <p v-if="speedLabel" class="muted">
        {{ speedLabel }}
      </p>
      <p v-if="job" class="muted">
        {{ t('22d58ceed36079bf') }} {{ job.imported }} · 跳过重复 {{ job.skippedDuplicate }} · 错误
        {{ job.skippedError }}
      </p>
      <p v-if="job?.message" :class="job.code ? 'error' : 'muted'">
        {{ job.message }}
      </p>
      <ul
        v-if="job?.details?.length"
        class="details"
        tabindex="0"
        :aria-label="t('7d5c465c0ed38d62')"
      >
        <li v-for="(line, index) in job.details" :key="index">
          {{ line }}
        </li>
      </ul>
      <p v-if="errorMessage" class="error">
        {{ errorMessage }}
      </p>
      <div class="actions">
        <n-button v-if="job?.status === 'done'" :disabled="busy" @click="reviewOpen = true">
          {{ t('0dd57b04d280822e') }}
        </n-button>
        <n-button :disabled="busy" @click="close">
          {{ t('cb8e5f254d1dac91') }}
        </n-button>
      </div>
    </div>
    <SuggestionReview v-model:show="reviewOpen" :job-id="job?.jobId ?? null" />
  </n-modal>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, onMounted, ref } from 'vue'
import {
  NModal,
  NButton,
  NCheckbox,
  NRadio,
  NRadioGroup,
  NSelect,
  NSpace,
  NProgress,
} from 'naive-ui'
import { notify } from '@/application/notify'
import SuggestionReview from '@/components/SuggestionReview/index.vue'
import { getImportSettings, saveImportSettings } from '@/infrastructure/http/suggestions'
import { ENABLED_IMPORT_TYPES, useLibraryImport } from '@/hooks/useLibraryImport'
import type { PreviewExtra } from '@/infrastructure/http'
import { SourceKind } from '@/domain'
const {
  visible,
  step,
  resourceType,
  sourceKind,
  storageKind,
  timelineVisible,
  mapVisible,
  categoryIds,
  tagIds,
  categoryOptions,
  tagOptions,
  job,
  busy,
  errorMessage,
  allowsFileSource,
  allowsMultipleStorage,
  open,
  close,
  goSource,
  pickAndImport,
  preview,
  previewStructure,
} = useLibraryImport()
const isTimelineMedia = computed(
  () => resourceType.value === 'image' || resourceType.value === 'video',
)
const reviewOpen = ref(false)
const aiTitle = ref(false)
async function onAiTitleChange(checked: boolean): Promise<void> {
  aiTitle.value = checked
  try {
    await saveImportSettings(checked)
  } catch {
    aiTitle.value = !checked
    notify.toast.error(t('ebc5a38cde36cea3'))
  }
}
onMounted(async () => {
  try {
    aiTitle.value = (await getImportSettings()).aiTitle
  } catch {
    aiTitle.value = false
  }
})
const isMapMedia = computed(() => resourceType.value === 'image' || resourceType.value === 'video')
const percent = computed(() => {
  if (!job.value) return busy.value ? 10 : 0
  // 后端按阶段折算（校验 30% / 复制 60% / 封面 10%），复制阶段按字节推进
  if (typeof job.value.percent === 'number' && job.value.percent > 0) {
    return Math.min(100, Math.round(job.value.percent))
  }
  if (job.value.total <= 0) return busy.value ? 10 : 0
  return Math.min(100, Math.round((job.value.done / job.value.total) * 100))
})

/** 复制阶段的速率与剩余时间；没有就返回空串 */
const speedLabel = computed(() => {
  const current = job.value
  if (!current || current.phase !== 'copy') return ''
  const parts: string[] = []
  if (current.speedMbps && current.speedMbps > 0) {
    parts.push(`${current.speedMbps.toFixed(0)} MB/s`)
  }
  if (current.etaSeconds && current.etaSeconds > 0) {
    parts.push(
      t('a1124255380d3806', {
        name1: formatEta(current.etaSeconds),
      }),
    )
  }
  return parts.join(' · ')
})
function formatEta(seconds: number): string {
  const minutes = Math.floor(seconds / 60)
  const rest = Math.round(seconds % 60)
  if (minutes <= 0)
    return t('a612b00ad5916e6e', {
      name1: rest,
    })
  if (minutes < 60)
    return t('bf961ce10ff89c08', {
      name1: minutes,
      name2: rest,
    })
  return t('beb9fb54c967e6d1', {
    name1: Math.floor(minutes / 60),
    name2: minutes % 60,
  })
}
const phaseLabel = computed(() => {
  if (errorMessage.value) return t('5f063c7ceefe33a9')
  if (!job.value) return busy.value ? t('69fdece7fcace8a1') : t('5e23ebd2b9666a70')
  if (job.value.status === 'done' && job.value.skippedError) return t('5f063c7ceefe33a9')
  if (job.value.status === 'done') return t('a7fe6e11556ad073')
  if (job.value.phase === 'copy') return t('c7b3675bc14fe0ab')
  if (job.value.phase === 'probe') return t('8935c7333172958b')
  if (job.value.phase === 'hash') return t('b5be3b40ca4d8b2b')
  if (job.value.phase === 'cover') return t('f601a2de699af950')
  if (job.value.phase === 'thumb') return t('89848da52a0293ec')
  if (job.value.phase === 'index') return t('77873bb30fb60ac4')
  return t('5390d1dd9f0be3c0')
})
function onShow(show: boolean): void {
  if (!show) close()
}
defineExpose({
  open,
})
</script>

<style scoped lang="less">
.wizard-preview {
  margin: 12px 0;
  padding: 10px 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: 8px;
  max-height: 260px;
  overflow: auto;
}
.wizard-preview__season {
  margin-bottom: 8px;
  font-size: 12px;
}
.wizard-preview__season ul {
  margin: 4px 0 0;
  padding-left: 18px;
  columns: 3;
}

.wizard-step {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.hint {
  font-size: 14px;
}

.muted {
  color: #6b7280;
  font-size: 12px;
}

.error {
  color: #d03050;
  font-size: 13px;
}

.details {
  margin: 0;
  padding-left: 1.2em;
  max-height: 180px;
  overflow: auto;
  font-size: 12px;
  color: var(--sm-color-text-muted, #6b7280);
  overflow-wrap: anywhere;
  word-break: break-word;
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}
</style>
