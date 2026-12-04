<template>
  <details>
    <summary>{{ t('indexVersions' /* i18n: 索引版本 */) }}</summary>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="!versions.length">{{ t('noIndexVersions' /* i18n: 尚无全量索引快照 */) }}</p>
    <ul v-else>
      <li v-for="version in versions" :key="version.id">
        {{ version.publishedAt }} · {{ version.modelId }}
        <span v-if="version.active">{{ t('activeIndexVersion' /* i18n: 当前版本 */) }}</span>
        <n-button
          v-else-if="version.restorable"
          size="tiny"
          :disabled="busy"
          @click="restore(version.id)"
        >
          {{ t('restoreIndexVersion' /* i18n: 切换到此版本 */) }}
        </n-button>
      </li>
    </ul>
    <n-button size="tiny" :disabled="busy" @click="load">{{
      t('refresh' /* i18n: 刷新 */)
    }}</n-button>
  </details>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'
import { useIndexVersions } from '@/hooks/useIndexVersions'
const { t } = useI18n()
const { versions, error, busy, load, restore } = useIndexVersions()
</script>
