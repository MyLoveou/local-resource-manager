<template>
  <details>
    <summary>{{ t('duplicateLibraryScan' /* i18n: 全库近重复图片 */) }}</summary>
    <button :disabled="busy" @click="scan">
      {{ t('scanImageLibrary' /* i18n: 扫描图片库 */) }}
    </button>
    <TaskProgress v-if="busy" processing />
    <p v-if="summary">
      {{ t('scanCountAndFailures' /* i18n: 扫描数 / 读取失败数 */) }} {{ summary }} ·
      {{ t('duplicateGroups' /* i18n: 重复组 */) }} {{ groups.length }}
    </p>
    <fieldset v-for="g in groups" :key="g[0].id" :disabled="busy">
      <label v-for="item in g" :key="item.id"
        ><input v-model="selected" type="checkbox" :value="item.id" /><img
          loading="lazy"
          :src="resolveLibraryMediaUrl(item.preview)"
          alt=""
          width="70"
          height="60"
        />
        {{ item.title }} · Δ {{ item.distance }}</label
      >
    </fieldset>
    <button
      v-if="selected.length"
      :disabled="busy || groups.some((g) => g.every((i) => selected.includes(i.id)))"
      @click="confirmTrash"
    >
      {{ t('trashChosenKeepOne' /* i18n: 移入回收站（每组至少保留一张） */) }}
    </button>
    <p v-if="error" role="alert">{{ error }}</p>
  </details>
</template>
<script setup lang="ts">
import { useI18n } from 'vue-i18n'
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
fieldset {
  display: flex;
  flex-wrap: wrap;
  gap: 0.8rem;
}
label {
  display: grid;
}
img {
  object-fit: contain;
}
</style>
