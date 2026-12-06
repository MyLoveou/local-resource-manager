<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{ url: string; title: string }>()
const failed = ref(false)
const host = computed(() => {
  try {
    return new URL(props.url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
})
const src = computed(() => (host.value ? `https://icons.duckduckgo.com/ip3/${host.value}.ico` : ''))
const letter = computed(() => (host.value || props.title || '?').slice(0, 1).toUpperCase())
</script>

<template>
  <span class="bookmark-icon">
    <img v-if="src && !failed" :src="src" alt="" @error="failed = true" />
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
