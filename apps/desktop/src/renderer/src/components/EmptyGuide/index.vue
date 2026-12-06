<template>
  <div class="empty-guide">
    <slot />
    <p class="hint">
      {{ hintText }}
    </p>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<{
  hint?: string
}>()
const { t } = useI18n()
// defineProps 的默认值会被提升到 setup 之外，不能引用 t()
const hintText = computed(() => props.hint || t('noResourcesYet' /* i18n: 暂无资源 */))
</script>

<style scoped lang="less">
@import '@/ui/styles/variables.less';

.empty-guide {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  height: 100%;
  color: @text-muted;
}
</style>
