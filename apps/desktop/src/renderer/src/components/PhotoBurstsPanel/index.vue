<template>
  <n-modal
    class="sm-dialog--lg"
    :show="show"
    preset="card"
    :title="t('photoBursts' /* i18n: 连拍堆叠 */)"
    @update:show="(value: boolean) => emit('update:show', value)"
  >
    <div v-if="loading" class="bursts__loading">
      <n-spin size="small" />
      <span>{{ t('loading' /* i18n: 加载中… */) }}</span>
    </div>
    <p v-else-if="error" class="sm-error-text">{{ error }}</p>
    <p v-else-if="!groups.length" class="sm-empty">
      {{ t('photoBurstsEmpty' /* i18n: 没有可归组的连拍照片 */) }}
    </p>
    <div v-else class="bursts">
      <section v-for="group in groups" :key="group.burstId" class="bursts__group">
        <div class="bursts__head">
          <strong>{{ group.takenAt.slice(0, 10) }}</strong>
          <span class="sm-hint">{{
            t('imageCount' /* i18n: {count} 张 */, { count: group.count })
          }}</span>
        </div>
        <div class="bursts__grid">
          <button
            v-for="item in group.items"
            :key="item.id"
            type="button"
            class="bursts__item"
            :title="item.title"
            @click="open(item.id)"
          >
            <img
              v-if="item.thumbUrl"
              :src="resolveMedia(item.thumbUrl)"
              :alt="item.title"
              loading="lazy"
            />
            <span v-else class="bursts__placeholder">{{ item.title.slice(0, 1) }}</span>
          </button>
        </div>
      </section>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NModal, NSpin } from 'naive-ui'
import { usePhotoBursts } from '@/hooks/usePhotoBursts'

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ 'update:show': [value: boolean]; open: [id: number] }>()
const { t } = useI18n()

const { groups, loading, error, load, resolveMedia } = usePhotoBursts()

function open(id: number) {
  emit('open', id)
}

watch(
  () => props.show,
  (value) => {
    if (value) void load()
  },
)
</script>

<style scoped>
.bursts {
  max-height: 60vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.bursts__group {
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  padding: 10px;
}
.bursts__head {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}
.bursts__grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.bursts__item {
  aspect-ratio: 1;
  border: 0;
  padding: 0;
  overflow: hidden;
  border-radius: var(--sm-radius-sm);
  cursor: pointer;
  background: var(--sm-color-bg-muted);
}
.bursts__item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.bursts__placeholder {
  font-size: var(--sm-font-lg);
  color: var(--sm-color-text-muted);
}
.bursts__loading {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
