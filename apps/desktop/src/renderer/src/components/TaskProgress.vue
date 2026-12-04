<template>
  <n-progress v-if="value !== null" v-bind="$attrs" :percentage="value" :processing="processing" />
  <progress
    v-else-if="processing"
    class="task-progress-unknown"
    :class="$attrs.class"
    :aria-label="t('taskProgress' /* i18n: 任务进度 */)"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NProgress } from 'naive-ui'

defineOptions({ inheritAttrs: false })
const props = defineProps<{ percentage?: number | null; processing?: boolean }>()
const { t } = useI18n()
const value = computed(() =>
  props.percentage != null && Number.isFinite(props.percentage)
    ? Math.min(100, Math.max(0, props.percentage))
    : null,
)
</script>

<style scoped>
.task-progress-unknown {
  display: block;
  width: 100%;
  height: 8px;
  accent-color: var(--sm-color-primary, #5249e8);
}
</style>
