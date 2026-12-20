<template>
  <div class="bookmark-cards">
    <BookmarkCard
      v-for="item in items"
      :key="item.id"
      :item="item"
      :selected="selected.includes(item.id)"
      @toggle="(id, checked) => emit('toggle', id, checked)"
      @open="(url) => emit('open', url)"
      @edit="(entry) => emit('edit', entry)"
      @remove="(id) => emit('remove', id)"
    />
  </div>
</template>

<script setup lang="ts">
import BookmarkCard from '@/components/Bookmarks/BookmarkCard.vue'
import type { Bookmark } from '@/hooks/useBookmarks'

defineProps<{ items: Bookmark[]; selected: number[] }>()
const emit = defineEmits<{
  toggle: [id: number, checked: boolean]
  open: [url: string]
  edit: [item: Bookmark]
  remove: [id: number]
}>()
</script>

<style scoped lang="less">
.bookmark-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}
</style>
