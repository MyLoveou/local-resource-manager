<template>
  <nav class="ps__rail">
    <template v-for="group in groups" :key="group.label">
      <div class="ps__group">
        {{ group.label }}
      </div>
      <button
        v-for="item in group.items"
        :key="item.id"
        type="button"
        :class="['ps__nav', { 'is-active': item.id === category }]"
        @click="emit('select', item.id)"
      >
        <span class="ps__nav-icon">{{ item.icon }}</span>
        <span class="ps__nav-name">{{ item.name }}</span>
        <span class="ps__nav-count">{{ compact(item.count) }}</span>
      </button>
    </template>
  </nav>
</template>

<script setup lang="ts">
import { compact } from '@/domain/prompts/format'

export interface PromptNavItem {
  id: string
  name: string
  icon: string
  count: number
}
export interface PromptNavGroup {
  label: string
  items: PromptNavItem[]
}

defineProps<{
  groups: PromptNavGroup[]
  category: string
}>()
const emit = defineEmits<{
  select: [id: string]
}>()
</script>

<style scoped lang="less">
.ps__rail {
  overflow: auto;
  padding-right: var(--sm-space-1);
}

.ps__group {
  margin: 10px 0 var(--sm-space-1);
  padding-left: var(--sm-space-2);
  font-size: var(--sm-font-xs);
  letter-spacing: 0.04em;
  color: var(--sm-color-text-muted);
}

.ps__group:first-child {
  margin-top: 0;
}

.ps__nav {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  width: 100%;
  padding: 6px var(--sm-space-2);
  border: none;
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
  text-align: left;
  cursor: pointer;
}

.ps__nav:hover {
  background: var(--sm-color-bg-muted);
}

.ps__nav.is-active {
  background: var(--sm-color-bg-muted);
  font-weight: 600;
}

.ps__nav-icon {
  width: 16px;
}

.ps__nav-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ps__nav-count {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
</style>
