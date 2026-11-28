<template>
  <section v-if="insight" class="ai-insight">
    <div class="ai-insight__row">
      <strong>{{ t('fcae68ee4399c3bf') }}</strong>
      <n-tag size="small" :bordered="false">
        {{ sourceLabel }}
      </n-tag>
      <button type="button" class="ai-insight__toggle" @click="expanded = !expanded">
        {{ expanded ? t('72b0e30e0441778d') : t('18ed789ba0adf619') }}
      </button>
    </div>
    <p class="ai-insight__strategy">
      {{ insight.strategy }}
    </p>
    <p v-if="!expanded" class="ai-insight__summary">
      {{ insight.source === 'text' ? insight.raw : insight.caption || t('f5b6c0bd66dbed05') }}
    </p>

    <template v-if="expanded">
      <div class="ai-insight__grid">
        <div v-if="insight.source === 'text'" class="ai-insight__item">
          <span>{{ t('d46546edd23f08f2') }}</span>
          <p>{{ insight.raw || t('254797293eeba807') }}</p>
        </div>
        <div v-if="insight.source === 'text'" class="ai-insight__item">
          <span>{{ t('936c87002157bea8') }}</span>
          <p>{{ insight.semanticText || insight.raw || t('254797293eeba807') }}</p>
        </div>

        <template v-if="insight.source !== 'text'">
          <div class="ai-insight__item">
            <span>{{ t('13246052f9ced3a9') }}</span>
            <p>{{ insight.caption || t('f5b6c0bd66dbed05') }}</p>
          </div>
          <div class="ai-insight__item">
            <span>{{ t('5d3972cbf735a173') }}</span>
            <p>{{ peopleText }}</p>
          </div>
        </template>

        <div class="ai-insight__item">
          <span>{{ t('d9c5d82c53c67f41') }}</span>
          <p>{{ insight.filters.length ? insight.filters.join(' · ') : t('254797293eeba807') }}</p>
        </div>
      </div>

      <div v-if="insight.labels.length" class="ai-insight__chips">
        <span>{{
          insight.source === 'image' ? t('68ea2d060c945f41') : t('e7f47ca7549ebb56')
        }}</span>
        <n-tag v-for="label in insight.labels" :key="label" size="small" :bordered="false">
          {{ label }}
        </n-tag>
      </div>
      <div v-if="insight.tags.length" class="ai-insight__chips">
        <span>{{
          insight.source === 'image' ? t('56b2bf8d5f85f7b4') : t('ca8e4129424e7d99')
        }}</span>
        <n-tag v-for="tag in insight.tags" :key="tag" size="small" :bordered="false">
          {{ tag }}
        </n-tag>
      </div>

      <p
        v-if="insight.source === 'text' && !insight.filters.length && !insight.labels.length"
        class="ai-insight__note"
      >
        {{ t('c11d7dc3a2de5e87') }}
      </p>
      <p v-for="note in insight.notes" :key="note" class="ai-insight__note">
        {{ note }}
      </p>
      <p class="ai-insight__foot">
        {{ t('6fef95fe9f37023a') }}
      </p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed, ref } from 'vue'
import { NTag } from 'naive-ui'
import type { AIQueryInsight } from '@/infrastructure/http'
const props = defineProps<{
  insight: AIQueryInsight | null
}>()
const expanded = ref(false)
const sourceLabel = computed(() =>
  props.insight?.source === 'image' ? t('14e64a1e5b5c35f1') : t('f091790930ac79f8'),
)
const peopleText = computed(() => {
  const count = props.insight?.personCount
  const orientation = props.insight?.orientation || t('e36d7aa89785c569')
  return t('4309cbc486bb8079', {
    name1: count ?? t('e36d7aa89785c569'),
    name2: orientation,
  })
})
</script>

<style scoped lang="less">
.ai-insight {
  margin-top: 14px;
  padding: 14px;
  border: 1px solid var(--sm-color-border);
  border-radius: 12px;
  background: var(--sm-color-bg-surface);
}

.ai-insight__row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ai-insight__toggle {
  margin-left: auto;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--sm-color-accent);
  font-size: 11px;
  cursor: pointer;
}

.ai-insight__summary {
  margin: 6px 0 0;
  color: var(--sm-color-text);
  font-size: 12px;
  line-height: 1.6;
}

.ai-insight__strategy {
  margin: 8px 0 0;
  color: var(--sm-color-text-muted);
  font-size: 12px;
  line-height: 1.7;
}

.ai-insight__grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  margin-top: 12px;
}

.ai-insight__item {
  min-width: 0;

  span {
    display: block;
    color: var(--sm-color-text-muted);
    font-size: 11px;
  }

  p {
    margin: 4px 0 0;
    font-size: 12px;
    line-height: 1.6;
  }
}

.ai-insight__chips {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;

  > span {
    color: var(--sm-color-text-muted);
    font-size: 11px;
  }
}

.ai-insight__note,
.ai-insight__foot {
  margin: 8px 0 0;
  color: var(--sm-color-text-muted);
  font-size: 11px;
  line-height: 1.6;
}

.ai-insight__foot {
  padding-top: 8px;
  border-top: 1px solid var(--sm-color-border);
}
</style>
