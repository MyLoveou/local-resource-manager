<template>
  <DuplicateScan />
  <input
    ref="fileInput"
    class="ai-file-input"
    type="file"
    accept="image/*"
    @change="onFileChange"
  />
  <section
    v-if="!similarSource && !externalPreview"
    class="ai-setup"
    @dragover.prevent
    @drop.prevent="onDrop"
  >
    <h3>{{ t('searchByImage' /* i18n: 以图搜图 */) }}</h3>
    <p>
      {{
        t(
          'chooseALocalImageOrUse' /* i18n: 选择本地图片，或从图片查看器 / Inspector 的「找相似」进入。也可以把图片拖到这里，或按 Ctrl/Cmd+V 粘贴。 */,
        )
      }}
    </p>
    <div class="ai-setup__actions">
      <n-button type="primary" size="small" @click="chooseFile">
        {{ t('chooseLocalImage' /* i18n: 选择本地图片 */) }}
      </n-button>
    </div>
  </section>

  <template v-else>
    <section class="ai-similar-source" @dragover.prevent @drop.prevent="onDrop">
      <img
        :src="similarSource ? resolveCardImageUrl(similarSource) : externalPreview"
        :alt="similarSource?.title ?? externalName"
      />
      <div>
        <strong>{{ similarSource?.title ?? externalName }}</strong>
        <p class="ai-muted">
          {{
            t(
              'theQueryImageIsExcludedFrom' /* i18n: 查询图不会出现在结果中。可拖入或粘贴另一张图片。 */,
            )
          }}
        </p>
        <n-button size="tiny" quaternary @click="chooseFile">
          {{ t('chooseAnotherImage' /* i18n: 选择其他图片 */) }}
        </n-button>
      </div>
    </section>

    <AIInsightPanel :insight="similar?.queryInsight ?? null" />

    <div class="ai-similar-modes">
      <n-button-group size="small">
        <n-button
          v-for="mode in similarModes"
          :key="mode.value"
          :type="similarMode === mode.value ? 'primary' : 'default'"
          @click="changeSimilarMode(mode.value)"
        >
          {{ mode.label }}
        </n-button>
      </n-button-group>
      <span class="ai-muted">
        {{ t('indexed' /* i18n: 已索引 */) }}
        {{
          t('hardcodedBSimilarIndexedAndReturned' /* i18n: {indexed} 张 · 返回 {returned} 张 */, {
            indexed: similar?.indexed ?? 0,
            returned: similar?.returned ?? 0,
          })
        }}
      </span>
    </div>

    <div v-if="similarSource" class="ai-fusionbar">
      <n-input
        v-model:value="fusionText"
        size="small"
        clearable
        :placeholder="t('likeThisImageButWithA' /* i18n: 像这张图，但要有红帽子 / 室内 / 两个人 */)"
        @keydown.enter.prevent="runFusion"
      />
      <n-checkbox v-model:checked="fusionStrict">
        {{ t('strictMatch' /* i18n: 严格匹配 */) }}
      </n-checkbox>
      <n-button
        type="primary"
        size="small"
        :loading="fusionLoading"
        :disabled="!fusionText.trim()"
        @click="runFusion"
      >
        {{ t('textImageFusion' /* i18n: 图文融合 */) }}
      </n-button>
    </div>

    <p v-if="fusionError" class="ai-center__error">
      {{ fusionError }}
    </p>
    <p v-if="similarError && !fusion" class="ai-center__error">
      {{ similarError }}
    </p>
    <div v-if="similarLoading && !fusionLoading" class="ai-empty">
      <n-spin size="small" /> {{ t('computingSimilarity' /* i18n: 正在计算相似度 */) }}
    </div>

    <div v-if="fusionLoading" class="ai-empty">
      <n-spin size="small" /> {{ t('fusingImageAndText' /* i18n: 正在融合图片和文字 */) }}
    </div>

    <section v-if="fusion" class="ai-panel">
      <div class="ai-panel__row">
        <strong>{{ t('textImageFusion' /* i18n: 图文融合 */) }}</strong>
        <n-tag size="small" :bordered="false">
          {{ fusionText }}
        </n-tag>
      </div>
      <p class="ai-muted">
        {{ t('indexed' /* i18n: 已索引 */) }}
        {{
          t(
            'hardcodedBFusionMatchCounts' /* i18n: {indexed} 张 · 匹配 {matched} 张 · 显示 {returned} 张 */,
            {
              indexed: fusion.indexed,
              matched: fusion.matched,
              returned: fusion.returned,
            },
          )
        }}
      </p>
      <div v-if="fusion.filters.length" class="ai-filters">
        <n-tag v-for="filter in fusion.filters" :key="filter" size="small" :bordered="false">
          {{ filter }}
        </n-tag>
      </div>
      <div v-if="fusion.items.length" class="ai-results">
        <button
          v-for="(item, index) in fusion.items"
          :key="`fusion-${item.id}`"
          type="button"
          class="ai-result"
          @click="openFusionResult(item)"
        >
          <img :src="resolveCardImageUrl(item)" :alt="item.title" loading="lazy" />
          <span class="ai-result__score">
            {{ scoreLabel(fusion.scores[index] ?? 0) }}
          </span>
          <span class="ai-result__title">{{ item.title }}</span>
        </button>
      </div>
      <div v-else class="ai-empty">
        {{ t('noResultsMatchBothTheImage' /* i18n: 没有同时满足图片和文字条件的结果。 */) }}
      </div>
    </section>

    <template v-else-if="similar && !fusionLoading">
      <section v-if="similar.duplicates.length" class="ai-panel">
        <div class="ai-panel__row">
          <strong>{{ t('nearDuplicates' /* i18n: 近似重复 */) }}</strong>
          <n-tag size="small" :bordered="false">
            {{ similar.duplicates.length }} {{ t('photos' /* i18n: 张 */) }}
          </n-tag>
        </div>
        <div class="ai-results">
          <button
            v-for="(item, index) in similar.duplicates"
            :key="`dup-${item.id}`"
            type="button"
            class="ai-result"
            @click="openDuplicateResult(item)"
          >
            <img :src="resolveCardImageUrl(item)" :alt="item.title" loading="lazy" />
            <span class="ai-result__score"
              >{{ t('duplicates' /* i18n: 重复 */) }}
              {{ ((similar.duplicateScores[index] ?? 0) * 100).toFixed(0) }}%</span
            >
            <span class="ai-result__title">{{ item.title }}</span>
            <span v-if="matchReason(similar.duplicateExplanations[index])" class="ai-result__why">
              {{ matchReason(similar.duplicateExplanations[index]) }}
            </span>
          </button>
        </div>
      </section>

      <section v-if="similar.items.length" class="ai-panel">
        <div class="ai-panel__row">
          <strong>{{ t('similarImages' /* i18n: 相似图片 */) }}</strong>
          <n-tag size="small" :bordered="false">
            {{ similar.items.length }} {{ t('photos' /* i18n: 张 */) }}
          </n-tag>
        </div>
        <div class="ai-results">
          <button
            v-for="(item, index) in similar.items"
            :key="`similar-${item.id}`"
            type="button"
            class="ai-result"
            @click="openSimilarResult(item)"
          >
            <img :src="resolveCardImageUrl(item)" :alt="item.title" loading="lazy" />
            <span class="ai-result__score">
              {{ scoreLabel(similar.scores[index] ?? 0) }}
            </span>
            <span class="ai-result__title">{{ item.title }}</span>
            <span v-if="matchReason(similar.explanations[index])" class="ai-result__why">
              {{ matchReason(similar.explanations[index]) }}
            </span>
          </button>
        </div>
      </section>

      <div v-if="similar.duplicates.length === 0 && similar.items.length === 0" class="ai-empty">
        {{ t('noSimilarImagesFound' /* i18n: 没有找到相近图片。 */) }}
      </div>
    </template>
  </template>
</template>

<script setup lang="ts">
import DuplicateScan from './DuplicateScan.vue'
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NButtonGroup, NCheckbox, NInput, NSpin, NTag } from 'naive-ui'
import AIInsightPanel from '@/components/AIInsightPanel/index.vue'
import { openResource } from '@/infrastructure/consume/consumeResource'
import {
  getAISimilar,
  getResource,
  resolveCardImageUrl,
  searchAIFusion,
  searchAISimilarFile,
} from '@/infrastructure/http'
import type { AIFusionResult, AISimilarResult } from '@/infrastructure/http'
import type { Resource } from '@/domain'
import { matchReason, scoreLabel } from '@/domain/aiFormat'

const props = defineProps<{ resourceId?: number | null }>()

const { t } = useI18n()

const similarModes = [
  { value: 'auto', label: t('overall' /* i18n: 综合 */) },
  { value: 'semantic', label: t('semantic' /* i18n: 语义 */) },
  { value: 'duplicate', label: t('nearDuplicates' /* i18n: 近似重复 */) },
] as const

const similar = ref<AISimilarResult | null>(null)
const similarSource = ref<Resource | null>(null)
const similarLoading = ref(false)
const similarMode = ref<'auto' | 'semantic' | 'duplicate'>('auto')
const similarError = ref('')
const fusionText = ref('')
const fusionStrict = ref(false)
const fusion = ref<AIFusionResult | null>(null)
const fusionLoading = ref(false)
const fusionError = ref('')
let similarRequest = 0
let externalRequest = 0
let fusionRequest = 0
const externalFile = ref<File | null>(null)
const externalPreview = ref('')
const externalName = ref('')
const fileInput = ref<HTMLInputElement | null>(null)

async function loadSimilar(resourceId: number): Promise<void> {
  const request = ++similarRequest
  externalRequest += 1
  fusionRequest += 1
  similarLoading.value = true
  similarError.value = ''
  fusion.value = null
  fusionText.value = ''
  fusionError.value = ''
  externalFile.value = null
  externalName.value = ''
  if (externalPreview.value) URL.revokeObjectURL(externalPreview.value)
  externalPreview.value = ''
  try {
    const source = await getResource(resourceId)
    const result = await getAISimilar(resourceId, similarMode.value)
    if (request !== similarRequest) return
    similarSource.value = source
    similar.value = result
  } catch (error) {
    if (request !== similarRequest) return
    similarError.value =
      error instanceof Error ? error.message : t('similaritySearchFailed' /* i18n: 相似搜索失败 */)
    similar.value = null
  } finally {
    if (request === similarRequest) similarLoading.value = false
  }
}

async function changeSimilarMode(mode: 'auto' | 'semantic' | 'duplicate'): Promise<void> {
  similarMode.value = mode
  fusionRequest += 1
  fusionLoading.value = false
  fusion.value = null
  fusionText.value = ''
  fusionError.value = ''
  if (externalFile.value) {
    await loadExternal(externalFile.value)
    return
  }
  if (props.resourceId) await loadSimilar(props.resourceId)
}

async function chooseFile(): Promise<void> {
  try {
    const api = window.electron
    if (api?.selectImageFile) {
      const picked = await api.selectImageFile()
      if (!picked) return
      const binary = atob(picked.dataBase64)
      const bytes = new Uint8Array(binary.length)
      for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i)
      await loadExternal(new File([bytes], picked.name))
      return
    }
    fileInput.value?.click()
  } catch (error) {
    similarError.value =
      error instanceof Error ? error.message : t('similaritySearchFailed' /* i18n: 相似搜索失败 */)
  }
}

async function loadExternal(file: File): Promise<void> {
  const request = ++externalRequest
  similarRequest += 1
  fusionRequest += 1
  externalFile.value = file
  externalName.value = file.name
  similarSource.value = null
  if (externalPreview.value) URL.revokeObjectURL(externalPreview.value)
  externalPreview.value = URL.createObjectURL(file)
  similarLoading.value = true
  similarError.value = ''
  fusion.value = null
  fusionError.value = ''
  try {
    const result = await searchAISimilarFile(file, similarMode.value)
    if (request !== externalRequest) return
    similar.value = result
  } catch (error) {
    if (request !== externalRequest) return
    similar.value = null
    similarError.value =
      error instanceof Error ? error.message : t('similaritySearchFailed' /* i18n: 相似搜索失败 */)
  } finally {
    if (request === externalRequest) similarLoading.value = false
  }
}

function onFileChange(event: Event): void {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (file) void loadExternal(file)
  ;(event.target as HTMLInputElement).value = ''
}

function onDrop(event: DragEvent): void {
  const file = event.dataTransfer?.files?.[0]
  if (file && file.type.startsWith('image/')) void loadExternal(file)
}

function onPaste(event: ClipboardEvent): void {
  const target = event.target
  if (
    target instanceof HTMLElement &&
    target.closest('input, textarea, [contenteditable="true"]')
  ) {
    return
  }
  const item = [...(event.clipboardData?.items ?? [])].find((entry) =>
    entry.type.startsWith('image/'),
  )
  const file = item?.getAsFile()
  if (!file) return
  event.preventDefault()
  void loadExternal(file)
}

async function runFusion(): Promise<void> {
  if (!similarSource.value?.id || !fusionText.value.trim()) return
  const request = ++fusionRequest
  fusionLoading.value = true
  fusionError.value = ''
  try {
    const result = await searchAIFusion(similarSource.value.id, fusionText.value, {
      strict: fusionStrict.value,
    })
    if (request !== fusionRequest) return
    fusion.value = result
  } catch (error) {
    if (request !== fusionRequest) return
    fusion.value = null
    fusionError.value =
      error instanceof Error ? error.message : t('fusionSearchFailed' /* i18n: 融合搜索失败 */)
  } finally {
    if (request === fusionRequest) fusionLoading.value = false
  }
}

function openSimilarResult(item: Resource): void {
  const ids = (similar.value?.items ?? []).flatMap((row) => (row.id == null ? [] : [row.id]))
  void openResource(item, {
    playlist: ids,
    pager: {
      hasMore: () => false,
      loadingMore: () => false,
      loadMore: async () => undefined,
      imageIds: () => ids,
    },
  })
}

function openFusionResult(item: Resource): void {
  const ids = (fusion.value?.items ?? []).flatMap((row) => (row.id == null ? [] : [row.id]))
  void openResource(item, {
    playlist: ids,
    pager: {
      hasMore: () => false,
      loadingMore: () => false,
      loadMore: async () => undefined,
      imageIds: () => ids,
    },
  })
}

function openDuplicateResult(item: Resource): void {
  const ids = (similar.value?.duplicates ?? []).flatMap((row) => (row.id == null ? [] : [row.id]))
  void openResource(item, {
    playlist: ids,
    pager: {
      hasMore: () => false,
      loadingMore: () => false,
      loadMore: async () => undefined,
      imageIds: () => ids,
    },
  })
}

watch(
  () => props.resourceId,
  (id) => {
    if (id) void loadSimilar(id)
  },
)

onMounted(() => {
  window.addEventListener('paste', onPaste)
  if (props.resourceId) void loadSimilar(props.resourceId)
})

onUnmounted(() => {
  window.removeEventListener('paste', onPaste)
  if (externalPreview.value) URL.revokeObjectURL(externalPreview.value)
})
</script>
