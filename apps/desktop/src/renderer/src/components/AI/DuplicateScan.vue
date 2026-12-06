<template>
  <section class="sm-panel">
    <div class="sm-panel__head">
      <h3 class="sm-panel__title">
        {{ t('duplicateLibraryScan' /* i18n: 全库近重复图片 */) }}
      </h3>
      <n-button size="small" :loading="scanning" :disabled="busy" @click="scan">
        {{ t('scanImageLibrary' /* i18n: 扫描图片库 */) }}
      </n-button>
    </div>

    <div class="ai-duplicate-threshold-row">
      <span class="sm-hint">{{ t('duplicateThreshold' /* i18n: 汉明距离阈值 */) }}</span>
      <n-slider
        v-model:value="threshold"
        class="ai-duplicate-threshold"
        :min="DUPLICATE_THRESHOLD_MIN"
        :max="DUPLICATE_THRESHOLD_MAX"
        :step="1"
        :disabled="busy"
        :marks="{ 4: '4', 8: '8', 12: '12', 16: '16' }"
      />
      <span class="sm-hint">Δ ≤ {{ threshold }}</span>
    </div>
    <p class="sm-hint">
      {{ t('duplicateThresholdHint' /* i18n: 4–16，数值越大匹配越宽松 */) }}
    </p>
    <p v-if="thresholdChanged" class="sm-hint ai-duplicate-notice">
      {{
        t('duplicateThresholdChanged' /* i18n: 阈值已改为 {threshold}，重新扫描后生效 */, {
          threshold,
        })
      }}
    </p>

    <TaskProgress v-if="scanning" processing />
    <p v-if="scanning" class="sm-hint">
      {{
        t('duplicateScanning' /* i18n: 正在扫描图片库（已用 {seconds} 秒）… */, {
          seconds: elapsed,
        })
      }}
    </p>

    <p v-if="hasScan" class="sm-hint">
      {{ t('scanCountAndFailures' /* i18n: 扫描数 / 读取失败数 */) }} {{ scanned }} / {{ failed }} ·
      {{ t('duplicateGroups' /* i18n: 重复组 */) }} {{ groups.length }} · Δ ≤ {{ scannedThreshold }}
    </p>

    <div
      v-for="(group, index) in groups"
      :key="group[0].id"
      class="ai-duplicate-group"
      role="group"
    >
      <div class="ai-duplicate-group__head">
        <span class="sm-hint">#{{ index + 1 }} · {{ group.length }}</span>
        <n-button text size="tiny" :disabled="busy" @click="toggleGroup(group)">
          {{
            isGroupFullySelected(group)
              ? t('duplicateClearGroup' /* i18n: 取消本组 */)
              : t('duplicateSelectGroup' /* i18n: 全选本组 */)
          }}
        </n-button>
      </div>
      <div class="ai-duplicate-group__items">
        <label v-for="item in group" :key="item.id" class="ai-duplicate-item">
          <input v-model="selected" type="checkbox" :value="item.id" :disabled="busy" />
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
      </div>
    </div>

    <p v-if="hasScan && !groups.length" class="sm-hint">
      {{ t('duplicateNoGroups' /* i18n: 没有发现近重复图片 */) }}
    </p>

    <div v-if="selectedCount" class="sm-actions ai-duplicate-actions">
      <span class="sm-hint">
        {{ t('duplicateSelectedCount' /* i18n: 已选 {count} 张 */, { count: selectedCount }) }}
      </span>
      <n-button
        size="small"
        :disabled="busy || !keepSelectedTargets.length"
        :loading="trashing"
        @click="confirmKeepSelected"
      >
        {{ t('duplicateKeepSelected' /* i18n: 保留选中，其余移入回收站 */) }}
      </n-button>
      <n-button
        size="small"
        type="error"
        :disabled="busy || !wholeGroupTargets.length"
        :loading="trashing"
        @click="confirmTrashWholeGroups"
      >
        {{ t('duplicateTrashWholeGroups' /* i18n: 整组移入回收站 */) }}
      </n-button>
      <n-button text size="tiny" :disabled="busy" @click="clearSelection">
        {{ t('duplicateClearSelection' /* i18n: 取消选择 */) }}
      </n-button>
    </div>

    <p v-if="error" class="sm-error-text" role="alert">{{ error }}</p>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton, NSlider } from 'naive-ui'
import TaskProgress from '@/components/TaskProgress.vue'
import {
  DUPLICATE_THRESHOLD_MAX,
  DUPLICATE_THRESHOLD_MIN,
  useDuplicateScan,
  resolveLibraryMediaUrl,
} from '@/hooks/useDuplicateScan'
import { notify } from '@/application/notify'
const { t } = useI18n()
const {
  groups,
  threshold,
  scannedThreshold,
  scanned,
  failed,
  selected,
  selectedCount,
  selectedGroups,
  keepSelectedTargets,
  wholeGroupTargets,
  scanning,
  trashing,
  busy,
  elapsed,
  error,
  hasScan,
  thresholdChanged,
  scan,
  trashKeepSelected,
  trashWholeGroups,
  isGroupFullySelected,
  toggleGroup,
  clearSelection,
} = useDuplicateScan()

async function confirmKeepSelected(): Promise<void> {
  const count = keepSelectedTargets.value.length
  if (!count) return
  const confirmed = await notify.confirm({
    title: t('duplicateLibraryScan' /* i18n: 全库近重复图片 */),
    content: t(
      'duplicateKeepSelectedConfirm' /* i18n: 将 {count} 张未选中的图片移入回收站，每组保留选中的图片？ */,
      {
        count,
      },
    ),
    level: 'error',
  })
  if (!confirmed) return
  const result = await trashKeepSelected()
  if (!result) return
  if (result.failed) {
    notify.toast.warning(
      t('duplicateTrashFailed' /* i18n: {count} 张移入回收站失败 */, { count: result.failed }),
    )
  }
  if (result.ok) {
    notify.toast.success(
      t('duplicateTrashDone' /* i18n: 已移入回收站 {count} 张 */, { count: result.ok }),
    )
  }
}

async function confirmTrashWholeGroups(): Promise<void> {
  const count = wholeGroupTargets.value.length
  const groupCount = selectedGroups.value.length
  if (!count || !groupCount) return
  const confirmed = await notify.confirm({
    title: t('duplicateLibraryScan' /* i18n: 全库近重复图片 */),
    content: t(
      'duplicateTrashWholeConfirm' /* i18n: 将选中图片所在的 {groups} 个重复组共 {count} 张图片全部移入回收站？ */,
      { groups: groupCount, count },
    ),
    level: 'error',
  })
  if (!confirmed) return
  const result = await trashWholeGroups()
  if (!result) return
  if (result.failed) {
    notify.toast.warning(
      t('duplicateTrashFailed' /* i18n: {count} 张移入回收站失败 */, { count: result.failed }),
    )
  }
  if (result.ok) {
    notify.toast.success(
      t('duplicateTrashDone' /* i18n: 已移入回收站 {count} 张 */, { count: result.ok }),
    )
  }
}
</script>

<style scoped>
.ai-duplicate-threshold-row {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  min-width: 0;
}

.ai-duplicate-threshold {
  flex: 1;
  min-width: 120px;
  max-width: 280px;
}

.ai-duplicate-notice {
  color: var(--sm-color-primary, #2f6fed);
}

.ai-duplicate-group {
  min-width: 0;
  padding: var(--sm-space-3) 0;
  border-bottom: 1px solid var(--sm-color-border);
}

.ai-duplicate-group:last-of-type {
  border-bottom: 0;
}

.ai-duplicate-group__head {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  min-width: 0;
}

.ai-duplicate-group__items {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sm-space-2);
  min-width: 0;
  margin-top: var(--sm-space-2);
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

.ai-duplicate-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sm-space-2);
}
</style>
