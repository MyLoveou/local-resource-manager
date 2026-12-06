<template>
  <section class="sm-panel import-rules">
    <div class="sm-panel__head">
      <div>
        <h4 class="sm-panel__title">{{ t('importIgnoreRules' /* i18n: 导入忽略规则 */) }}</h4>
        <p class="sm-hint">
          {{
            t(
              'importRulesHint' /* i18n: 匹配的文件会在预览和后台导入时自动跳过；保存后立即生效。 */,
            )
          }}
        </p>
      </div>
      <n-switch v-model:value="enabled" size="small" :disabled="busy || !ready" />
    </div>

    <div class="import-rules__rows">
      <div class="sm-form-row">
        <span class="sm-form-row__label">
          {{ t('ignoreFilePatterns' /* i18n: 文件名或目录名规则（逗号分隔，支持 *） */) }}
        </span>
        <n-input
          v-model:value="patterns"
          :disabled="busy || !ready || !enabled"
          placeholder="sample, *-sample.*, @eaDir"
        />
      </div>
      <div class="sm-form-row">
        <span class="sm-form-row__label">
          {{ t('ignoreExtensions' /* i18n: 忽略扩展名（逗号分隔） */) }}
        </span>
        <n-input
          v-model:value="extensions"
          :disabled="busy || !ready || !enabled"
          placeholder="mp4, mkv"
        />
      </div>
      <div class="sm-form-row">
        <span class="sm-form-row__label">
          {{ t('minimumSizeMb' /* i18n: 最小文件大小（MB） */) }}
        </span>
        <div class="import-rules__size">
          <n-input-number
            v-model:value="minMb"
            :min="0"
            :step="0.1"
            :precision="1"
            :disabled="busy || !ready || !enabled"
          />
          <span class="sm-hint">
            {{ t('zeroMeansNoLimit' /* i18n: 0 表示不限制 */) }}
          </span>
        </div>
      </div>
      <div class="sm-form-row">
        <span class="sm-form-row__label">
          {{ t('maxImportDepth' /* i18n: 最大目录深度 */) }}
        </span>
        <div class="import-rules__size">
          <n-input-number
            v-model:value="maxDepth"
            :min="0"
            :step="1"
            :precision="0"
            :disabled="busy || !ready || !enabled"
          />
          <span class="sm-hint">
            {{ t('zeroMeansNoLimit' /* i18n: 0 表示不限制 */) }}
          </span>
        </div>
      </div>
    </div>

    <p v-if="error" class="sm-error-text" role="alert">{{ error }}</p>

    <div class="sm-actions">
      <n-button size="small" :loading="busy" :disabled="!ready" @click="save">
        {{ t('save' /* i18n: 保存 */) }}
      </n-button>
      <span v-if="saved" class="sm-hint">{{ t('saved' /* i18n: 已保存 */) }}</span>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NInputNumber, NSwitch } from 'naive-ui'
import { useImportRules } from '@/hooks/useImportRules'

const { t } = useI18n()
const emit = defineEmits<{ saved: [] }>()
const { patterns, extensions, maxDepth, bytes, error, busy, ready, sync } = useImportRules()

const saved = ref(false)
const hasRules = computed(
  () =>
    patterns.value.trim().length > 0 ||
    extensions.value.trim().length > 0 ||
    bytes.value > 0 ||
    maxDepth.value > 0,
)
const enabled = ref(true)
const minMb = computed({
  get: () => Math.round((bytes.value / (1024 * 1024)) * 10) / 10,
  set: (value: number | null) => {
    bytes.value = Math.max(0, Math.round((value ?? 0) * 1024 * 1024))
  },
})

watch(
  [ready, hasRules],
  ([isReady, value]) => {
    if (isReady) enabled.value = value
  },
  { immediate: true },
)

if (!ready.value) void sync()

async function save(): Promise<void> {
  saved.value = false
  if (!enabled.value) {
    patterns.value = ''
    extensions.value = ''
    maxDepth.value = 0
    bytes.value = 0
  }
  await sync(true)
  if (!error.value) {
    saved.value = true
    emit('saved')
  }
}
</script>

<style scoped>
.import-rules {
  margin-top: 8px;
}

.import-rules__rows {
  display: grid;
  gap: 12px;
}

.import-rules__size {
  display: flex;
  align-items: center;
  gap: 12px;
}
</style>
