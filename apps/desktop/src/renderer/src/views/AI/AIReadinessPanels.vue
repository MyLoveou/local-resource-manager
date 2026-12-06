<template>
  <section v-if="!modelInstalled" class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">
        {{ t('installChineseClipModel' /* i18n: 安装中文 CLIP 模型 */) }}
      </h3>
    </div>
    <p class="sm-hint">
      {{
        t(
          'installClipForVisualSearch' /* i18n: 安装约 195 MB 的本地模型后，可按画面内容搜索。OCR 和标题可直接搜索。 */,
        )
      }}
    </p>
    <div class="sm-actions">
      <n-button
        type="primary"
        :loading="installJobActive"
        :disabled="jobActive"
        @click="emit('install')"
      >
        {{ t('installModel' /* i18n: 安装模型 */) }}
      </n-button>
      <span v-if="installJobActive" class="sm-hint">{{ jobProgressText }}</span>
    </div>
    <TaskProgress
      v-if="installJobActive"
      type="line"
      :percentage="jobPercent"
      processing
      :height="6"
    />
  </section>

  <section v-else-if="!canSearch" class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">{{ t('buildImageIndex' /* i18n: 建立图片索引 */) }}</h3>
    </div>
    <p class="sm-hint">
      {{ t('thisLibraryHas' /* i18n: 当前图库有 */) }}
      {{
        t('hardcodedALibraryIndexSummary' /* i18n: {total} 张图片，已索引 {indexed} 张。 */, {
          total,
          indexed: indexedCount,
        })
      }}
      {{ t('hardcodedAFirstIndexLocalOnly' /* i18n: 首次索引只在本机计算向量。 */) }}
    </p>
    <div class="sm-actions">
      <n-button
        type="primary"
        :loading="indexJobActive"
        :disabled="jobActive"
        @click="emit('index')"
      >
        {{ t('incrementalIndex' /* i18n: 增量索引 */) }}
      </n-button>
      <n-button :disabled="jobActive" @click="emit('rebuild')">
        {{ t('rebuildAll' /* i18n: 重建全部 */) }}
      </n-button>
      <span v-if="indexJobActive" class="sm-hint">{{ jobProgressText }}</span>
    </div>
    <TaskProgress
      v-if="indexJobActive"
      type="line"
      :percentage="jobPercent"
      processing
      :height="6"
    />
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'
import TaskProgress from '@/components/TaskProgress.vue'

defineProps<{
  modelInstalled: boolean
  canSearch: boolean
  total: number
  indexedCount: number
  jobActive: boolean
  installJobActive: boolean
  indexJobActive: boolean
  jobPercent: number | null
  jobProgressText: string
}>()
const emit = defineEmits<{
  install: []
  index: []
  rebuild: []
}>()
const { t } = useI18n()
</script>
