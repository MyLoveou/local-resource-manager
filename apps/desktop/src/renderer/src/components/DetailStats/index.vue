<template>
  <dl class="detail-stats">
    <div v-for="item in items" :key="item.label" class="detail-stats__item">
      <dt>{{ item.label }}</dt>
      <dd>{{ item.value }}</dd>
    </div>
  </dl>
</template>

<script setup lang="ts">
export interface DetailStat {
  label: string
  value: string | number
}

defineProps<{ items: DetailStat[] }>()
</script>

<style scoped lang="less">
.detail-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 10px;
  margin: 12px 0 4px;
}

.detail-stats__item {
  padding: 10px 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-surface);

  dt {
    margin: 0;
    font-size: var(--sm-font-xs);
    color: var(--sm-color-text-muted);
  }

  dd {
    margin: 2px 0 0;
    font-size: var(--sm-font-lg);
    font-weight: 600;
    color: var(--sm-color-text);
  }
}
</style>
