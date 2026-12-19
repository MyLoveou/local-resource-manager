import { onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { fetchScrapeImage } from '@/infrastructure/http/scrape'

/**
 * 刮削封面/缩略图：经带 Bearer 头的 axios 取回受保护的 proxy-image 字节，
 * 再交给 <img> 一个临时 object URL（<img> 自身无法携带 Authorization）。
 */
export function useScrapeProxyImage(
  url: () => string,
  onFailed: () => void,
): { src: Ref<string | null> } {
  const src = ref<string | null>(null)
  let seq = 0

  function revoke(): void {
    if (src.value) URL.revokeObjectURL(src.value)
    src.value = null
  }

  watch(
    url,
    async (value) => {
      const id = ++seq
      revoke()
      if (!value) return
      try {
        const blob = await fetchScrapeImage(value)
        if (id !== seq) return
        src.value = URL.createObjectURL(blob)
      } catch {
        if (id === seq) onFailed()
      }
    },
    { immediate: true },
  )

  onBeforeUnmount(() => {
    seq += 1
    revoke()
  })

  return { src }
}
