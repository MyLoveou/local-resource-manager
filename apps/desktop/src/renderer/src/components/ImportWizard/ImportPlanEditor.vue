<template>
  <form class="plan-editor" @submit.prevent="apply">
    <fieldset :disabled="busy">
      <legend>{{ t('editFileAssignments' /* i18n: 调整文件归属 */) }}</legend>
      <div v-for="row in rows" :key="row.file" class="assignment">
        <label>
          <span
            >{{ row.file }}
            <small v-if="duplicates.has(row.file)">{{
              t('importDuplicateContent' /* i18n: 内容重复 */)
            }}</small></span
          >
          <select v-model="row.kind" required>
            <option value="" disabled>{{ t('chooseFileRole' /* i18n: 请选择归属 */) }}</option>
            <option value="episode">{{ t('seriesEpisodeFile' /* i18n: 正片 */) }}</option>
            <option value="extra">{{ t('specials' /* i18n: 特典 */) }}</option>
            <option value="exclude">{{ t('excludeFromImport' /* i18n: 本次排除 */) }}</option>
          </select>
        </label>
        <template v-if="row.kind === 'episode'">
          <label
            >{{ t('assignmentSeason' /* i18n: 季号 */) }}
            <input v-model.number="row.season" type="number" required min="0" max="9999"
          /></label>
          <label
            >{{ t('assignmentEpisode' /* i18n: 集号 */) }}
            <input v-model.number="row.episode" type="number" required min="0" max="9999"
          /></label>
        </template>
      </div>
      <p v-if="error" role="alert">{{ error }}</p>
      <button type="submit">{{ t('checkEditedPlan' /* i18n: 校验并预览 */) }}</button>
      <button type="button" @click="$emit('cancel')">{{ t('cancel' /* i18n: 取消 */) }}</button>
    </fieldset>
  </form>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useImportPlanEditor } from '@/hooks/useImportPlanEditor'
import type { ImportPreview } from '@/hooks/useLibraryImport'

const { t } = useI18n()
const props = defineProps<{ plan: ImportPreview }>()
const duplicates = new Set(props.plan.duplicates)
const emit = defineEmits<{ cancel: []; revised: [plan: ImportPreview] }>()
const { rows, busy, error, apply } = useImportPlanEditor(props.plan, (plan) =>
  emit('revised', plan),
)
</script>

<style scoped>
.plan-editor fieldset {
  display: grid;
  gap: 0.6rem;
  min-width: 0;
  max-height: 320px;
  overflow: auto;
}
.assignment {
  display: flex;
  align-items: end;
  flex-wrap: wrap;
  gap: 0.6rem;
}
.assignment label {
  display: grid;
  gap: 0.25rem;
}
.assignment label:first-child {
  flex: 1;
  min-width: 10rem;
  overflow-wrap: anywhere;
}
.assignment input {
  width: 5rem;
}
</style>
