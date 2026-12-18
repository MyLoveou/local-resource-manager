<template>
  <p class="set-modal__hint">
    {{ t('currentVersion' /* i18n: 当前版本： */) }}{{ update.status.currentVersion || '—' }}
  </p>
  <p class="set-modal__hint">{{ t('status' /* i18n: 状态： */) }}{{ updatePhaseLabel }}</p>
  <TaskProgress
    v-if="update.status.phase === 'downloading'"
    :percentage="update.status.percent"
    processing
    :height="6"
  />
  <p v-if="update.status.phase === 'downloading'" class="set-modal__progress">
    {{ updateProgressDetail }}
  </p>
  <pre v-if="update.status.releaseNotes" class="set-modal__notes">{{
    update.status.releaseNotes
  }}</pre>
  <div class="set-modal__parse-switches">
    <n-button size="small" :loading="update.status.phase === 'checking'" @click="checkUpdate">
      {{ t('checkForUpdates' /* i18n: 检查更新 */) }}
    </n-button>
    <n-button
      v-if="update.status.phase === 'available'"
      size="small"
      type="primary"
      @click="update.download()"
    >
      {{ t('downloadUpdate' /* i18n: 下载更新 */) }}
    </n-button>
    <n-button
      v-if="update.status.phase === 'downloaded'"
      size="small"
      type="primary"
      @click="update.install()"
    >
      {{ t('restartAndInstall' /* i18n: 重启安装 */) }}
    </n-button>
    <n-button v-if="showManualDownload" size="small" quaternary @click="openReleasePage">
      {{ t('downloadManually' /* i18n: 手动下载 */) }}
    </n-button>
  </div>
  <p class="set-modal__hint set-modal__speed-tip">
    {{
      t(
        'automaticDownloadsGoThroughGithubAnd' /* i18n: 自动下载走 GitHub，速度受网络影响；较慢时可手动下载安装包。 */,
      )
    }}
  </p>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { NButton } from 'naive-ui'
import TaskProgress from '@/components/TaskProgress.vue'
import { useSettingsUpdate } from '@/hooks/useSettingsUpdate'

const {
  update,
  updatePhaseLabel,
  updateProgressDetail,
  showManualDownload,
  checkUpdate,
  openReleasePage,
} = useSettingsUpdate()
</script>

<style scoped lang="less">
.set-modal__hint {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  margin: 0 0 var(--sm-space-2);
}
.set-modal__notes {
  max-height: 220px;
  overflow: auto;
  margin: var(--sm-space-2) 0;
  padding: var(--sm-space-2);
  white-space: pre-wrap;
  font-family: inherit;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  background: var(--sm-color-bg-surface);
  border-radius: var(--sm-radius-control);
}
.set-modal__progress {
  margin: 6px 0 0;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.set-modal__speed-tip {
  margin-top: var(--sm-space-2);
  margin-bottom: 0;
}
.set-modal__parse-switches {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  margin: 10px 0;
  font-size: var(--sm-font-base);
}
</style>
