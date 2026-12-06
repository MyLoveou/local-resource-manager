<template>
  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('chineseClip' /* i18n: 中文 CLIP */) }}</h3>
      <n-tag size="small" :bordered="false" :type="ai.modelInstalled ? 'success' : 'warning'">
        {{
          ai.modelInstalled
            ? t('installed' /* i18n: 已安装 */)
            : t('notInstalled' /* i18n: 未安装 */)
        }}
      </n-tag>
    </div>
    <p class="sm-hint">
      {{
        t(
          'chineseClipVitB16Yolov8n' /* i18n: Chinese-CLIP ViT-B/16 + YOLOv8n 人物检测 · 512 维 · 约 195 MB · 本地 CPU 推理 */,
        )
      }}
    </p>
    <p class="sm-hint">
      {{ t('indexed' /* i18n: 已索引 */) }}
      {{ t('hardcodedAImageCount' /* i18n: {count} 张 */, { count: ai.status?.indexed ?? 0 }) }} ·
      {{
        t('hardcodedAPersonFeatureCount' /* i18n: 人数特征 {count} 张 */, {
          count: ai.status?.personCountIndexed ?? 0,
        })
      }}
    </p>
    <p class="sm-hint">
      {{
        t(
          'theModelDownloadsToTheLocal' /* i18n: 模型会下载到本机数据目录；不会把图片或描述发到外部服务。 */,
        )
      }}
    </p>
    <div class="sm-actions">
      <n-button
        v-if="!ai.modelInstalled"
        type="primary"
        :loading="installJobActive"
        :disabled="ai.jobActive"
        @click="install"
      >
        {{ t('installModel' /* i18n: 安装模型 */) }}
      </n-button>
      <n-button
        v-else
        :loading="indexJobActive"
        :disabled="indexJobActive"
        @click="buildIndex(false)"
      >
        {{ t('incrementalIndex' /* i18n: 增量索引 */) }}
      </n-button>
      <n-button
        v-if="ai.modelInstalled"
        size="small"
        :disabled="indexJobActive"
        @click="rebuildIndex"
      >
        {{ t('rebuildAll' /* i18n: 重建全部 */) }}
      </n-button>
    </div>
    <p class="sm-hint">
      {{
        t(
          'buildingTheIndexOnlyComputesClip' /* i18n: 建立索引只计算 CLIP/人数/hash，不会自动分析文案。 */,
        )
      }}
    </p>
    <TaskProgress
      v-if="installJobActive || indexJobActive"
      type="line"
      :percentage="jobPercent"
      processing
      :height="6"
    />
    <p v-if="installJobActive || indexJobActive" class="sm-hint">{{ jobProgressText }}</p>
  </section>

  <IndexVersionsPanel />

  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('captionTags' /* i18n: 文案 / 标签 */) }}</h3>
      <n-tag size="small" :bordered="false" :type="ai.status?.captionReady ? 'success' : 'warning'">
        {{
          ai.status?.captionReady
            ? t('vlmAvailable' /* i18n: VLM 可用 */)
            : t('vlmNotConfigured' /* i18n: 未配置 VLM */)
        }}
      </n-tag>
    </div>
    <p class="sm-hint">
      {{ t('analyzed' /* i18n: 已分析 */) }}
      {{
        t('hardcodedAImageCount' /* i18n: {count} 张 */, { count: ai.status?.captionIndexed ?? 0 })
      }}
      <template v-if="ai.status?.captionReady"> · {{ ai.status?.captionModel }} </template>
    </p>
    <template v-if="ai.status?.captionReady">
      <div class="sm-actions">
        <n-button
          size="small"
          :loading="captionJobActive"
          :disabled="ai.jobActive"
          @click="analyzeCaptions(true)"
        >
          {{ t('analyzeUnanalyzedImages' /* i18n: 分析未分析图片 */) }}
        </n-button>
        <n-button size="small" tertiary :disabled="ai.jobActive" @click="analyzeCaptions(false)">
          {{ t('reanalyzeAll' /* i18n: 重新分析全部 */) }}
        </n-button>
      </div>
      <p class="sm-hint">
        {{
          t(
            'captionAnalysisDoesNotRebuildThe' /* i18n: 分析文案不会重建中文 CLIP 索引；可单独重跑全部或只补未分析的图片。 */,
          )
        }}
      </p>
    </template>
    <p v-if="!ai.status?.vlmRuntimeReady" class="sm-hint">
      {{
        t(
          'ollamaNotDetectedInstallItChoose' /* i18n: 未检测到 Ollama。请先安装、选择本地 ollama.exe，或手动启动本地服务。 */,
        )
      }}
    </p>
    <template v-if="!ai.status?.vlmRuntimeReady">
      <div class="sm-actions">
        <n-button size="small" :loading="detectingOllama" @click="detectOllama">
          {{ t('detectOllama' /* i18n: 检测 Ollama */) }}
        </n-button>
        <n-button size="small" @click="chooseOllama">{{
          t('chooseProgram' /* i18n: 选择程序 */)
        }}</n-button>
        <n-button size="small" type="primary" @click="installOllama">
          {{ t('downloadAndInstall' /* i18n: 下载安装 */) }}
        </n-button>
        <n-button
          v-if="ai.vlmRuntime?.detected && !ai.vlmRuntime?.running"
          size="small"
          type="primary"
          :loading="startingOllama"
          @click="startOllama"
        >
          {{ t('startOllama' /* i18n: 启动 Ollama */) }}
        </n-button>
      </div>
      <p v-if="ai.vlmRuntime?.binaryPath" class="sm-hint">
        {{ t('found' /* i18n: 已找到： */) }}{{ ai.vlmRuntime.binaryPath }}
      </p>
      <p v-if="ai.vlmRuntime?.error" class="sm-error-text" role="alert">
        {{ ai.vlmRuntime.error }}
      </p>
    </template>
    <template v-else>
      <p class="sm-hint">
        {{ t('downloadAVisionModelRecommended' /* i18n: 下载视觉模型。推荐 */) }}
        <code>qwen2.5vl:3b</code
        >{{
          t(
            'hardcodedAVisionModelHint' /* i18n: （中文、视觉、约 3.2GB）；也可输入其他 Ollama 视觉模型，例如 */,
          )
        }}
        <code>qwen2.5vl:7b</code>{{ t('hardcodedAListSeparator' /* i18n: 、 */)
        }}<code>llava:7b</code>{{ t('hardcodedASentencePeriod' /* i18n: 。 */) }}
      </p>
      <div class="sm-form-row">
        <span class="sm-form-row__label">{{ t('downloadModel' /* i18n: 下载模型 */) }}</span>
        <div class="sm-actions">
          <n-input
            v-model:value="vlmModel"
            class="ai-model-input"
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
            {{ t('downloadModel' /* i18n: 下载模型 */) }}
          </n-button>
        </div>
      </div>
    </template>
    <div v-if="ai.vlmModelDetails.length" class="ai-model-list">
      <p class="sm-hint">{{ t('downloadedModels' /* i18n: 已下载模型 */) }}</p>
      <div v-for="model in ai.vlmModelDetails" :key="model.name" class="ai-model-row">
        <div class="ai-model-row__main">
          <strong class="ai-model-row__title">{{ model.name }}</strong>
          <p class="sm-hint">
            {{ formatBytes(model.sizeBytes) }} ·
            {{
              model.supportsVision
                ? t('supportsVisionAnalysis' /* i18n: 支持视觉分析 */)
                : t('doesNotSupportVisionAnalysis' /* i18n: 不支持视觉分析 */)
            }}
          </p>
        </div>
        <n-tag v-if="model.selected" size="small" type="success" :bordered="false">
          {{ t('current2' /* i18n: 当前 */) }}
        </n-tag>
        <n-button
          v-else-if="model.supportsVision"
          size="tiny"
          :loading="selectingModel === model.name"
          :disabled="ai.jobActive"
          @click="switchVLMModel(model.name)"
        >
          {{ t('switch' /* i18n: 切换 */) }}
        </n-button>
        <n-tag v-else size="small" type="warning" :bordered="false">
          {{ t('notUsableForCaptions' /* i18n: 不可用于文案 */) }}
        </n-tag>
      </div>
    </div>
    <div v-else-if="ai.status?.vlmRuntimeReady" class="sm-empty">
      {{ t('noVisionModelDownloadedYet' /* i18n: 尚未下载视觉模型。 */) }}
    </div>
    <TaskProgress
      v-if="captionJobActive || vlmPullActive"
      type="line"
      :percentage="jobPercent"
      processing
      :height="6"
    />
    <p v-if="captionJobActive || vlmPullActive" class="sm-hint">{{ jobProgressText }}</p>
  </section>

  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('animeTagFallback' /* i18n: 动漫标签兜底 */) }}</h3>
      <n-tag
        size="small"
        :bordered="false"
        :type="ai.status?.animeTaggerReady ? 'success' : 'default'"
      >
        {{
          ai.status?.animeTaggerReady
            ? t('installed' /* i18n: 已安装 */)
            : t('notInstalled' /* i18n: 未安装 */)
        }}
      </n-tag>
    </div>
    <p class="sm-hint">
      {{
        t(
          'wd14IsForAnimeImagesIt' /* i18n: WD14 用于动漫图片；当 VLM 触发 token repeat 时自动生成标签。约 */,
        )
      }}
      {{
        t('hardcodedAAnimeTaggerSizeNote' /* i18n: {size}，不随安装包提供。 */, {
          size: ai.status?.animeTaggerReady
            ? formatBytes(ai.status?.animeTaggerSize ?? 0)
            : '326 MB',
        })
      }}
    </p>
    <div class="sm-actions">
      <n-button
        v-if="!ai.status?.animeTaggerReady"
        size="small"
        type="primary"
        :loading="animeJobActive"
        :disabled="ai.jobActive"
        @click="installAnime"
      >
        {{ t('installWd14326Mb' /* i18n: 安装 WD14（约 326 MB） */) }}
      </n-button>
      <span v-else class="sm-hint">{{
        t('wd14IsUsedAutomaticallyWhenThe' /* i18n: VLM 连续失败时会自动使用 WD14。 */)
      }}</span>
    </div>
    <TaskProgress
      v-if="animeJobActive"
      type="line"
      :percentage="jobPercent"
      processing
      :height="6"
    />
    <p v-if="animeJobActive" class="sm-hint">{{ jobProgressText }}</p>
  </section>

  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('aiConcurrency' /* i18n: AI 并发 */) }}</h3>
      <n-tag size="small" :bordered="false">
        {{ t('current2' /* i18n: 当前 */) }}
        {{
          t('hardcodedAConcurrencyLane' /* i18n: {count} 路 */, {
            count: ai.performance?.effective ?? 1,
          })
        }}
      </n-tag>
    </div>
    <template v-if="ai.performance">
      <p class="sm-hint">
        CPU
        {{
          t('hardcodedACpuCores' /* i18n: {count} 核 */, { count: ai.performance.device.cpuCount })
        }}
        ·
        {{ t('hardcodedAMemory' /* i18n: 内存 */) }}
        {{ formatBytes(ai.performance.device.memoryAvailableBytes) }}
        {{ t('available' /* i18n: 可用 / */) }}
        {{ formatBytes(ai.performance.device.memoryTotalBytes) }}
      </p>
      <p class="sm-hint">
        <template v-if="ai.performance.device.gpuName">
          GPU {{ ai.performance.device.gpuName }} ·
          {{ formatBytes(ai.performance.device.vramFreeBytes) }}
          {{ t('vramAvailable' /* i18n: 显存可用 / */) }}
          {{ formatBytes(ai.performance.device.vramTotalBytes) }}
        </template>
        <template v-else>{{
          t('noNvidiaGpuDetectedUsingConservative' /* i18n: 未检测到 NVIDIA GPU，按 CPU 保守设置 */)
        }}</template>
      </p>
      <p class="sm-hint">
        {{ t('recommendedDoesNotAffectOtherApps' /* i18n: 推荐：不影响其他应用 */) }}
        {{
          t(
            'hardcodedAPerformanceLanes' /* i18n: {safe} 路、微加速 {balanced} 路、全力 {max} 路。 */,
            {
              safe: ai.performance.safe,
              balanced: ai.performance.balanced,
              max: ai.performance.max,
            },
          )
        }}
      </p>
      <div class="sm-actions">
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
          class="ai-model-number"
          size="small"
          :min="1"
          :max="4"
          :value="ai.performance.manual"
          :disabled="ai.performanceSaving || ai.jobActive"
          @update:value="(value: number | null) => value && ai.savePerformance({ manual: value })"
        />
      </div>
      <p class="sm-hint">
        {{
          t(
            'tooMuchConcurrencyMayQueueOllama' /* i18n: 并发过高可能让 Ollama 排队、显存不足或影响其他应用；建议先按推荐值测试。 */,
          )
        }}
      </p>
    </template>
  </section>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
import IndexVersionsPanel from './IndexVersionsPanel.vue'
/** AI 中心的模型 tab：CLIP、VLM/Ollama、WD14 与并发档位。 */
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NInputNumber, NTag } from 'naive-ui'
import { notify } from '@/application/notify'
import { useAIStore } from '@/application/stores/ai'
import { formatBytes } from '@/domain/format'

const { t } = useI18n()
const ai = useAIStore()

const performanceModes = [
  { key: 'safe', label: t('doesNotAffectOtherApps' /* i18n: 不影响其他应用 */) },
  { key: 'balanced', label: t('slightBoost' /* i18n: 微加速 */) },
  { key: 'max', label: t('fullPower' /* i18n: 全力 */) },
  { key: 'manual', label: t('manual' /* i18n: 手动 */) },
] as const

const jobPercent = computed(() => ai.job?.percent ?? null)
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

async function install(): Promise<void> {
  if (ai.jobActive) return
  await ai.installModel()
}
async function buildIndex(full = false): Promise<void> {
  if (indexJobActive.value) return
  await ai.buildIndex(full)
}
async function rebuildIndex(): Promise<void> {
  if (indexJobActive.value) return
  if (
    !(await notify.confirm({
      title: t('rebuildIndex' /* i18n: 重建索引 */),
      content: t(
        'thisWillRebuildTheEntireClip' /* i18n: 将重建全部 CLIP 索引，图片较多时可能需要几分钟。继续？ */,
      ),
    }))
  )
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

<style scoped>
.ai-model-input {
  flex: 1;
  min-width: 0;
}

.ai-model-number {
  width: 100px;
}

.ai-model-list {
  display: grid;
  gap: var(--sm-space-2);
  padding-top: var(--sm-space-3);
  border-top: 1px solid var(--sm-color-border);
}

.ai-model-row {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  padding-bottom: var(--sm-space-2);
  border-bottom: 1px solid var(--sm-color-border);
}

.ai-model-row:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.ai-model-row__main {
  flex: 1;
  min-width: 0;
}

.ai-model-row__title {
  display: block;
  font-size: var(--sm-font-base);
  font-weight: 600;
  overflow-wrap: anywhere;
}

code {
  padding: 1px 4px;
  border-radius: var(--sm-radius-sm);
  background: var(--sm-color-bg-muted);
  font-size: var(--sm-font-sm);
}
</style>
