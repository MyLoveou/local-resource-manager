<template>
  <div class="detail-placeholder">
    <section v-if="error" class="sm-panel detail-placeholder__error">
      <p class="sm-error-text">{{ error }}</p>
      <n-button size="small" type="primary" ghost @click="emit('retry')">
        {{ t('retry' /* i18n: 重试 */) }}
      </n-button>
    </section>
    <template v-else>
      <div class="detail-placeholder__head">
        <n-skeleton circle :width="72" :height="72" />
        <div class="detail-placeholder__titles">
          <n-skeleton text style="width: 180px; height: 20px" />
          <n-skeleton text style="width: 120px; height: 14px" />
        </div>
      </div>
      <div class="detail-placeholder__stats">
        <n-skeleton v-for="index in 3" :key="index" height="52px" />
      </div>
      <n-skeleton text :repeat="3" />
      <div class="detail-placeholder__grid">
        <n-skeleton v-for="index in 8" :key="index" height="140px" />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { NButton, NSkeleton } from 'naive-ui'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()

withDefaults(
  defineProps<{
    /** 首屏加载中（显示骨架） */
    loading: boolean
    /** 加载失败信息；有值时显示错误态与重试按钮 */
    error?: string | null
  }>(),
  { error: null },
)

const emit = defineEmits<{ retry: [] }>()
</script>

<style scoped lang="less">
.detail-placeholder {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
  overflow: auto;
  padding: 20px;
}

.detail-placeholder__head {
  display: flex;
  align-items: center;
  gap: 16px;
}

.detail-placeholder__titles {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.detail-placeholder__stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.detail-placeholder__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 12px;
}

.detail-placeholder__error {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  max-width: 480px;
}
</style>
