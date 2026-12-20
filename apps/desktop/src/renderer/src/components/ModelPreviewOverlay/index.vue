<template>
  <div
    v-show="preview.visible"
    ref="overlayRef"
    class="model-preview-overlay"
    role="dialog"
    aria-modal="true"
  >
    <ModelCanvas
      v-if="preview.visible && src"
      :src="src"
      :format="primaryFile?.format ?? undefined"
    />
    <n-button
      class="model-preview-overlay__close"
      size="small"
      circle
      :aria-label="t('close' /* i18n: 关闭 */)"
      @click="preview.close"
    >
      ×
    </n-button>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { computed, defineAsyncComponent, ref } from 'vue'
import { NButton } from 'naive-ui'
import { useModelPreviewStore } from '@/application/stores/modelPreview'
import { useFocusTrap } from '@/hooks/useFocusTrap'
import { useOverlayEscape } from '@/hooks/useOverlayEscape'
import { usePlayerResource } from '@/hooks/usePlayerResource'

const ModelCanvas = defineAsyncComponent(() => import('@/components/ModelCanvas/index.vue'))

const preview = useModelPreviewStore()
const overlayRef = ref<HTMLElement | null>(null)
const overlayVisible = computed(() => preview.visible)
useFocusTrap(overlayRef, overlayVisible)
const { src, primaryFile } = usePlayerResource(
  () => preview.resourceId,
  () => preview.visible,
)
useOverlayEscape(overlayVisible, () => preview.close(), { allowInTypingTarget: true })
</script>

<style scoped lang="less">
.model-preview-overlay {
  position: absolute;
  inset: 0;
  z-index: var(--sm-z-overlay);
  background: #111;
}

.model-preview-overlay__close {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 21;
}
</style>
