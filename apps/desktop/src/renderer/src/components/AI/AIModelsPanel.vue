<template>
  <section class="ai-panel">
    <div class="ai-panel__row">
      <strong>{{ t('fe7008838b6085a3') }}</strong>
      <n-tag size="small" :bordered="false" :type="ai.modelInstalled ? 'success' : 'warning'">
        {{ ai.modelInstalled ? t('d6c4e2c10fa20961') : t('83611414169851ea') }}
      </n-tag>
    </div>
    <p class="ai-muted">{{ t('82df27fb0cf8cdbe') }}</p>
    <p class="ai-muted">
      {{ t('fba2cf74f61deb96') }} {{ ai.status?.indexed ?? 0 }} 张 · 人数特征
      {{ ai.status?.personCountIndexed ?? 0 }} 张
    </p>
    <p class="ai-muted">{{ t('b47957a78f5ceddd') }}</p>
    <div class="ai-panel__actions">
      <n-button
        v-if="!ai.modelInstalled"
        type="primary"
        :loading="installJobActive"
        :disabled="ai.jobActive"
        @click="install"
      >
        {{ t('6e8768bc18a55660') }}
      </n-button>
      <n-button
        v-else
        :loading="indexJobActive"
        :disabled="ai.jobActive"
        @click="buildIndex(false)"
      >
        {{ t('98dc20189abb92cb') }}
      </n-button>
      <n-button
        v-if="ai.modelInstalled"
        size="small"
        :disabled="ai.jobActive"
        @click="rebuildIndex"
      >
        {{ t('a989f69b151799b7') }}
      </n-button>
    </div>
    <p class="ai-muted">{{ t('0da23ea848b0e8d8') }}</p>
    <n-progress
      v-if="installJobActive || indexJobActive"
      class="ai-panel__progress"
      type="line"
      :percentage="jobPercent"
      :height="6"
    />
    <p v-if="installJobActive || indexJobActive" class="ai-muted">{{ jobProgressText }}</p>

    <div class="ai-panel__divider" />
    <div class="ai-panel__row">
      <strong>{{ t('6d4bb0d7b2a1e46d') }}</strong>
      <n-tag size="small" :bordered="false" :type="ai.status?.captionReady ? 'success' : 'warning'">
        {{ ai.status?.captionReady ? t('50cec89d58c7fec2') : t('9ee1f07e785f0916') }}
      </n-tag>
    </div>
    <p class="ai-muted">
      {{ t('fd3cf03dba008ec5') }} {{ ai.status?.captionIndexed ?? 0 }} 张
      <template v-if="ai.status?.captionReady"> · {{ ai.status?.captionModel }} </template>
    </p>
    <template v-if="ai.status?.captionReady">
      <div class="ai-panel__actions">
        <n-button
          size="small"
          :loading="captionJobActive"
          :disabled="ai.jobActive"
          @click="analyzeCaptions(true)"
        >
          {{ t('7be59a185745442d') }}
        </n-button>
        <n-button size="small" quaternary :disabled="ai.jobActive" @click="analyzeCaptions(false)">
          {{ t('d743fe7f5a8876a4') }}
        </n-button>
      </div>
      <p class="ai-muted">{{ t('769456e6c336985c') }}</p>
    </template>
    <p v-if="!ai.status?.vlmRuntimeReady" class="ai-muted">{{ t('33239994bc6b71bb') }}</p>
    <template v-if="!ai.status?.vlmRuntimeReady">
      <div class="ai-panel__actions">
        <n-button size="small" :loading="detectingOllama" @click="detectOllama">
          {{ t('64aa866e376d3dd2') }}
        </n-button>
        <n-button size="small" @click="chooseOllama">{{ t('066ddb28f45d1498') }}</n-button>
        <n-button size="small" type="primary" @click="installOllama">
          {{ t('7f794c7e43930561') }}
        </n-button>
        <n-button
          v-if="ai.vlmRuntime?.detected && !ai.vlmRuntime?.running"
          size="small"
          type="primary"
          :loading="startingOllama"
          @click="startOllama"
        >
          {{ t('433a76112ebe3d75') }}
        </n-button>
      </div>
      <p v-if="ai.vlmRuntime?.binaryPath" class="ai-muted">
        {{ t('d1c40cca43998f39') }}{{ ai.vlmRuntime.binaryPath }}
      </p>
      <p v-if="ai.vlmRuntime?.error" class="ai-center__error">
        {{ ai.vlmRuntime.error }}
      </p>
    </template>
    <template v-else>
      <p class="ai-muted">
        {{ t('a084729b4d93831d') }} <code>qwen2.5vl:3b</code>（中文、视觉、约 3.2GB）； 也可输入其他
        Ollama 视觉模型，例如 <code>qwen2.5vl:7b</code>、<code>llava:7b</code>。
      </p>
      <div class="ai-fusionbar">
        <n-input
          v-model:value="vlmModel"
          size="small"
          placeholder="qwen2.5vl:3b"
          :disabled="vlmPullActive"
        />
        <n-button
          type="primary"
          size="small"
          :loading="vlmPullActive"
          :disabled="!vlmModel.trim() || ai.jobActive"
          @click="pullVLM"
        >
          {{ t('87adfd728271c9ba') }}
        </n-button>
      </div>
    </template>
    <div v-if="ai.vlmModelDetails.length" class="ai-model-list">
      <p class="ai-muted">{{ t('83678d3feca93ecd') }}</p>
      <div v-for="model in ai.vlmModelDetails" :key="model.name" class="ai-model-row">
        <div class="ai-model-row__main">
          <strong>{{ model.name }}</strong>
          <p class="ai-muted">
            {{ formatBytes(model.sizeBytes) }} ·
            {{ model.supportsVision ? t('af95b1fa5ea06891') : t('f56b9e072a5f68e8') }}
          </p>
        </div>
        <n-tag v-if="model.selected" size="small" type="success" :bordered="false">
          {{ t('02bf197b6d78f62a') }}
        </n-tag>
        <n-button
          v-else-if="model.supportsVision"
          size="tiny"
          :loading="selectingModel === model.name"
          :disabled="ai.jobActive"
          @click="switchVLMModel(model.name)"
        >
          {{ t('ee9a1530c3cbda5a') }}
        </n-button>
        <n-tag v-else size="small" type="warning" :bordered="false">
          {{ t('8e1d5322b48e576c') }}
        </n-tag>
      </div>
    </div>
    <p v-else-if="ai.status?.vlmRuntimeReady" class="ai-muted">{{ t('5f5570c7a3f638f5') }}</p>
    <n-progress
      v-if="captionJobActive || vlmPullActive"
      class="ai-panel__progress"
      type="line"
      :percentage="jobPercent"
      :height="6"
    />
    <p v-if="captionJobActive || vlmPullActive" class="ai-muted">{{ jobProgressText }}</p>
    <div class="ai-panel__divider" />
    <div class="ai-panel__row">
      <strong>{{ t('0864081b2b80fd2c') }}</strong>
      <n-tag
        size="small"
        :bordered="false"
        :type="ai.status?.animeTaggerReady ? 'success' : 'default'"
      >
        {{ ai.status?.animeTaggerReady ? t('d6c4e2c10fa20961') : t('83611414169851ea') }}
      </n-tag>
    </div>
    <p class="ai-muted">
      {{ t('7adf9ddc3a2bc002') }}
      {{
        ai.status?.animeTaggerReady ? formatBytes(ai.status?.animeTaggerSize ?? 0) : '326 MB'
      }}，不随安装包提供。
    </p>
    <div class="ai-panel__actions">
      <n-button
        v-if="!ai.status?.animeTaggerReady"
        size="small"
        type="primary"
        :loading="animeJobActive"
        :disabled="ai.jobActive"
        @click="installAnime"
      >
        {{ t('aa0f3f9ce34de53f') }}
      </n-button>
      <span v-else class="ai-muted">{{ t('3404bd717e776387') }}</span>
    </div>
    <n-progress
      v-if="animeJobActive"
      class="ai-panel__progress"
      type="line"
      :percentage="jobPercent"
      :height="6"
    />
    <p v-if="animeJobActive" class="ai-muted">{{ jobProgressText }}</p>
    <div class="ai-panel__divider" />
    <div class="ai-panel__row">
      <strong>{{ t('29113f685ba19f0a') }}</strong>
      <n-tag size="small" :bordered="false">
        {{ t('02bf197b6d78f62a') }} {{ ai.performance?.effective ?? 1 }} 路
      </n-tag>
    </div>
    <template v-if="ai.performance">
      <p class="ai-muted">
        CPU {{ ai.performance.device.cpuCount }} 核 · 内存
        {{ formatBytes(ai.performance.device.memoryAvailableBytes) }} {{ t('b5f0ec0ece741aa7') }}
        {{ formatBytes(ai.performance.device.memoryTotalBytes) }}
      </p>
      <p class="ai-muted">
        <template v-if="ai.performance.device.gpuName">
          GPU {{ ai.performance.device.gpuName }} ·
          {{ formatBytes(ai.performance.device.vramFreeBytes) }} {{ t('37f8d7a54ac04d7b') }}
          {{ formatBytes(ai.performance.device.vramTotalBytes) }}
        </template>
        <template v-else>{{ t('df430fdb8cd1bcfc') }}</template>
      </p>
      <p class="ai-muted">
        {{ t('76a844f1c72281f5') }} {{ ai.performance.safe }} 路、微加速
        {{ ai.performance.balanced }} 路、全力 {{ ai.performance.max }} 路。
      </p>
      <div class="ai-performance-modes">
        <n-button
          v-for="mode in performanceModes"
          :key="mode.key"
          size="small"
          :type="ai.performance.mode === mode.key ? 'primary' : 'default'"
          :disabled="ai.performanceSaving || ai.jobActive"
          @click="ai.savePerformance({ mode: mode.key })"
        >
          {{ mode.label }}
        </n-button>
        <n-input-number
          v-if="ai.performance.mode === 'manual'"
          size="small"
          :min="1"
          :max="4"
          :value="ai.performance.manual"
          :disabled="ai.performanceSaving || ai.jobActive"
          style="width: 100px"
          @update:value="(value: number | null) => value && ai.savePerformance({ manual: value })"
        />
      </div>
      <p class="ai-muted">{{ t('ae9455b155eb343f') }}</p>
    </template>
  </section>
</template>

<script setup lang="ts">
/** AI 中心的模型 tab：CLIP、VLM/Ollama、WD14 与并发档位。 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NInputNumber, NProgress, NTag } from 'naive-ui'
import { notify } from '@/application/notify'
import { useAIStore } from '@/application/stores/ai'

const { t } = useI18n()
const ai = useAIStore()

const performanceModes = [
  { key: 'safe', label: t('36dadfbbfc44054a') },
  { key: 'balanced', label: t('a46092baa80104b1') },
  { key: 'max', label: t('da48293228358516') },
  { key: 'manual', label: t('b93694cbeea47ff5') },
] as const

const jobPercent = computed(() => ai.job?.percent ?? 0)
const installJobActive = computed(() => ai.job?.kind === 'install' && ai.jobActive)
const indexJobActive = computed(() => ai.job?.kind === 'index' && ai.jobActive)
const captionJobActive = computed(() => ai.job?.kind === 'caption' && ai.jobActive)
const vlmPullActive = computed(() => ai.job?.kind === 'vlm-pull' && ai.jobActive)
const animeJobActive = computed(() => ai.job?.kind === 'anime-install' && ai.jobActive)
const vlmModel = ref('qwen2.5vl:3b')
const selectingModel = ref('')
const detectingOllama = ref(false)
const startingOllama = ref(false)
watch(
  () => ai.status?.captionModel,
  (value) => {
    if (value) vlmModel.value = value
  },
  { immediate: true },
)
watch(
  () => ai.vlmModelDetails,
  (models) => {
    const selected = models.find((model) => model.selected)?.name
    if (selected) vlmModel.value = selected
  },
  { immediate: true },
)
const jobProgressText = computed(() => {
  const job = ai.job
  if (!job) return ''
  if (job.total > 0) return `${job.done}/${job.total}`
  return job.message || ''
})

function formatBytes(value: number): string {
  if (!value) return '0 B'
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(0)} KB`
  return `${(value / 1024 / 1024).toFixed(1)} MB`
}

async function install(): Promise<void> {
  if (ai.jobActive) return
  await ai.installModel()
}
async function buildIndex(full = false): Promise<void> {
  if (ai.jobActive) return
  await ai.buildIndex(full)
}
async function rebuildIndex(): Promise<void> {
  if (ai.jobActive) return
  if (!(await notify.confirm({ title: t('c9ddaadc0bcc653d'), content: t('a2c9234adc419862') })))
    return
  await ai.buildIndex(true)
}
async function analyzeCaptions(onlyPending = true): Promise<void> {
  if (ai.jobActive) return
  await ai.analyze(undefined, onlyPending)
}
async function switchVLMModel(model: string): Promise<void> {
  if (ai.jobActive || selectingModel.value) return
  selectingModel.value = model
  try {
    await ai.selectVLM(model)
    vlmModel.value = model
  } finally {
    selectingModel.value = ''
  }
}
async function installAnime(): Promise<void> {
  if (ai.jobActive) return
  await ai.installAnime()
}
async function pullVLM(): Promise<void> {
  if (ai.jobActive || !vlmModel.value.trim()) return
  await ai.pullVLM(vlmModel.value.trim())
}
async function detectOllama(): Promise<void> {
  detectingOllama.value = true
  try {
    await ai.refreshVLMRuntime()
    await ai.refresh()
  } finally {
    detectingOllama.value = false
  }
}
async function chooseOllama(): Promise<void> {
  const files = await window.electron?.selectFiles([{ name: 'Ollama', extensions: ['exe'] }])
  if (files?.[0]) await ai.selectOllama(files[0])
}
async function installOllama(): Promise<void> {
  await window.electron?.openExternal('https://ollama.com/download/windows')
}
async function startOllama(): Promise<void> {
  startingOllama.value = true
  try {
    await ai.startOllama()
  } finally {
    startingOllama.value = false
  }
}
</script>
