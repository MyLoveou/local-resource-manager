<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import { loadBookmarkIcon } from '@/hooks/useBookmarkIcon'

const props = defineProps<{ id: number; title: string }>()
const failed = ref(false)
const src = ref<string | null>(null)
const root = ref<HTMLElement | null>(null)
const letter = computed(() => (props.title || '?').slice(0, 1).toUpperCase())

let observer: IntersectionObserver | null = null
let started = false

async function start(): Promise<void> {
  if (started) return
  started = true
  const url = await loadBookmarkIcon(props.id)
  if (url) src.value = url
  else failed.value = true
}

onMounted(() => {
  if (typeof IntersectionObserver === 'undefined') {
    void start()
    return
  }
  // 可见（附近）才取图标：几百个书签时不做“一次请求全部 icon”。
  observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return
      observer?.disconnect()
      observer = null
      void start()
    },
    { rootMargin: '120px' },
  )
  if (root.value) observer.observe(root.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
})
</script>

<template>
  <span ref="root" class="bookmark-icon">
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
