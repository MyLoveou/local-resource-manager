<template>
  <div v-if="error" class="error-boundary" role="alert">
    <div class="error-boundary__card">
      <p class="error-boundary__eyebrow">{{ t('appCrashedEyebrow' /* i18n: 界面异常 */) }}</p>
      <h1>{{ t('appCrashedTitle' /* i18n: 这个页面暂时无法显示 */) }}</h1>
      <p class="error-boundary__hint">
        {{ t('appCrashedHint' /* i18n: 已保留导航和播放状态，可以返回首页或重新加载。 */) }}
      </p>
      <div class="error-boundary__actions">
        <button type="button" class="error-boundary__primary" @click="goHome">
          {{ t('backHome' /* i18n: 返回首页 */) }}
        </button>
        <button type="button" class="error-boundary__secondary" @click="reload">
          {{ t('reloadApp' /* i18n: 重新加载 */) }}
        </button>
      </div>
    </div>
  </div>
  <slot v-else />
</template>

<script setup lang="ts">
import { onErrorCaptured, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

const props = defineProps<{ resetKey?: string }>()
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const error = ref<unknown>(null)

onErrorCaptured((err) => {
  console.error('[renderer] captured component error', err)
  error.value = err
  return false
})

watch(
  () => props.resetKey ?? route.fullPath,
  () => {
    error.value = null
  },
)

function goHome(): void {
  error.value = null
  void router.push('/')
}

function reload(): void {
  window.location.reload()
}
</script>

<style scoped lang="less">
.error-boundary {
  display: grid;
  place-items: center;
  height: 100%;
  padding: 24px;
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
}

.error-boundary__card {
  width: min(440px, 100%);
  padding: 28px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-lg);
  background: var(--sm-color-bg-raised);
  box-shadow: var(--sm-shadow-card);

  h1 {
    margin: 6px 0 10px;
    font-size: var(--sm-font-xl);
    font-weight: 600;
    line-height: 1.35;
  }
}

.error-boundary__eyebrow {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.error-boundary__hint {
  margin: 0 0 20px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-base);
  line-height: 1.7;
}

.error-boundary__actions {
  display: flex;
  gap: 10px;
}

.error-boundary__primary,
.error-boundary__secondary {
  min-height: 34px;
  padding: 0 14px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  font: inherit;
  cursor: pointer;
}

.error-boundary__primary {
  border-color: var(--sm-color-primary);
  background: var(--sm-color-primary);
  color: var(--sm-color-on-media);
}

.error-boundary__secondary {
  background: transparent;
  color: var(--sm-color-text);
}

.error-boundary__primary:focus-visible,
.error-boundary__secondary:focus-visible {
  outline: 2px solid var(--sm-color-primary);
  outline-offset: 2px;
}
</style>
