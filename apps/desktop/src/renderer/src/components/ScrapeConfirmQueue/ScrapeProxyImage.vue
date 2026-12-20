<script setup lang="ts">
/**
 * 刮削封面/缩略图：经带 Bearer 头的 axios 取回受保护的 proxy-image 字节，
 * 再交给 <img> 一个临时 object URL（<img> 自身无法携带 Authorization）。
 * 取图/生命周期逻辑在 useScrapeProxyImage hook，本组件仅渲染 UI。
 */
import { useScrapeProxyImage } from '@/hooks/useScrapeProxyImage'

const props = defineProps<{ url: string; alt?: string }>()
const emit = defineEmits<{ loaded: []; failed: [] }>()

const { src } = useScrapeProxyImage(
  () => props.url,
  () => emit('failed'),
)
</script>

<template>
  <img
    v-if="src"
    :src="src"
    :alt="alt ?? ''"
    referrerpolicy="no-referrer"
    @load="emit('loaded')"
    @error="emit('failed')"
  />
</template>
