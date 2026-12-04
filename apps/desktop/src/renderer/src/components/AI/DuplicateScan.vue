<template>
  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">
        {{ t('duplicateLibraryScan' /* i18n: 全库近重复图片 */) }}
      </h3>
      <n-button size="small" :disabled="busy" @click="scan">
        {{ t('scanImageLibrary' /* i18n: 扫描图片库 */) }}
      </n-button>
    </div>
    <TaskProgress v-if="busy" processing />
    <p v-if="summary" class="sm-hint">
      {{ t('scanCountAndFailures' /* i18n: 扫描数 / 读取失败数 */) }} {{ summary }} ·
      {{ t('duplicateGroups' /* i18n: 重复组 */) }} {{ groups.length }}
    </p>
    <fieldset v-for="g in groups" :key="g[0].id" class="ai-duplicate-group" :disabled="busy">
      <label v-for="item in g" :key="item.id" class="ai-duplicate-item">
        <input v-model="selected" type="checkbox" :value="item.id" />
        <img
          loading="lazy"
          :src="resolveLibraryMediaUrl(item.preview)"
          alt=""
          width="70"
          height="60"
        />
        <span class="sm-hint ai-duplicate-item__title">
          {{ item.title }} · Δ {{ item.distance }}
        </span>
      </label>
    </fieldset>
    <div v-if="selected.length" class="sm-actions">
      <n-button
        type="error"
        :disabled="busy || groups.some((g) => g.every((i) => selected.includes(i.id)))"
        @click="confirmTrash"
      >
        {{ t('trashChosenKeepOne' /* i18n: 移入回收站（每组至少保留一张） */) }}
      </n-button>
    </div>
    <p v-if="error" class="sm-error-text" role="alert">{{ error }}</p>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'
import TaskProgress from '@/components/TaskProgress.vue'
import { useDuplicateScan, resolveLibraryMediaUrl } from '@/hooks/useDuplicateScan'
import { notify } from '@/application/notify'
const { t } = useI18n()
const { groups, busy, selected, error, summary, scan, trash } = useDuplicateScan()
async function confirmTrash() {
  if (
    await notify.confirm({
      title: t('duplicateLibraryScan' /* i18n: 全库近重复图片 */),
      content: t('trashSelectedImages' /* i18n: 将选中的图片移入回收站？ */),
    })
  )
    await trash()
}
</script>

<style scoped>
.ai-duplicate-group {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
  min-width: 0;
  padding: var(--sm-space-3) 0;
  margin: 0;
  border: 0;
  border-bottom: 1px solid var(--sm-color-border);
}

.ai-duplicate-group:last-of-type {
  border-bottom: 0;
}

.ai-duplicate-item {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  min-width: 0;
}

.ai-duplicate-item img {
  width: 70px;
  height: 60px;
  object-fit: cover;
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
}

.ai-duplicate-item__title {
  overflow-wrap: anywhere;
}
</style>
