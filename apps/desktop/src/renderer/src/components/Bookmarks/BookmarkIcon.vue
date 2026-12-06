<script setup lang="ts">
import { computed, ref } from 'vue'

import { bookmarkIconUrl } from '@/hooks/useBookmarkIcon'

const props = defineProps<{ id: number; title: string }>()
const failed = ref(false)
const safeSrc = computed(() => bookmarkIconUrl(props.id))
const letter = computed(() => (props.title || '?').slice(0, 1).toUpperCase())
</script>

<template>
  <span class="bookmark-icon">
    <img v-if="safeSrc && !failed" :src="safeSrc" alt="" @error="failed = true" />
    <span v-else>{{ letter }}</span>
  </span>
</template>

<style scoped lang="less">
.bookmark-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  border-radius: 4px;
  background: var(--sm-color-bg-muted);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  overflow: hidden;
}
.bookmark-icon img {
  width: 16px;
  height: 16px;
}
</style>
