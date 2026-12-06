<template>
  <section class="pdf-notes">
    <div class="pdf-notes__head">
      <span>{{ t('pdfAnnotations' /* i18n: PDF 批注 */) }}</span>
      <n-button size="tiny" quaternary :loading="loading" @click="load">{{
        t('refresh' /* i18n: 刷新 */)
      }}</n-button>
    </div>
    <div class="pdf-notes__form">
      <n-input
        v-model:value="draft"
        type="textarea"
        size="small"
        :autosize="{ minRows: 2, maxRows: 4 }"
        :placeholder="
          t('pdfAnnotationPlaceholder' /* i18n: 在第 {page} 页写批注，Ctrl+Enter 保存 */, { page })
        "
        @keydown.ctrl.enter="submit"
        @keydown.meta.enter="submit"
      />
      <n-button
        size="tiny"
        type="primary"
        :loading="busy"
        :disabled="!draft.trim()"
        @click="submit"
      >
        {{ t('pdfAnnotationAdd' /* i18n: 添加到第 {page} 页 */, { page }) }}
      </n-button>
    </div>
    <p v-if="!items.length" class="pdf-notes__empty">
      {{ t('pdfNoAnnotations' /* i18n: 还没有 PDF 批注 */) }}
    </p>
    <ul v-else class="pdf-notes__list">
      <li v-for="item in items" :key="item.id">
        <strong>{{ t('pdfAnnotationPage' /* i18n: 第 {page} 页 */, { page: item.page }) }}</strong>
        <span>{{ item.note }}</span>
        <button type="button" :aria-label="t('delete' /* i18n: 删除 */)" @click="remove(item.id)">
          ×
        </button>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { ref, toRef } from 'vue'
import { NButton, NInput } from 'naive-ui'
import { useI18n } from 'vue-i18n'
import { usePdfAnnotations } from '@/hooks/usePdfAnnotations'

const props = defineProps<{ resourceId: number; page: number; open: boolean }>()
const { t } = useI18n()
const draft = ref('')
const { items, loading, busy, load, add, remove } = usePdfAnnotations(
  toRef(props, 'resourceId'),
  toRef(props, 'open'),
)

function submit(): void {
  void add(props.page, draft.value)
  draft.value = ''
}
</script>

<style scoped>
.pdf-notes {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-surface);
}

.pdf-notes__head,
.pdf-notes__form {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pdf-notes__head {
  justify-content: space-between;
  font-size: var(--sm-font-sm);
  font-weight: 600;
}

.pdf-notes__form {
  align-items: flex-end;
}

.pdf-notes__form :deep(.n-input) {
  flex: 1;
}

.pdf-notes__empty {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
}

.pdf-notes__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
  max-height: 180px;
  overflow: auto;
}

.pdf-notes__list li {
  display: grid;
  grid-template-columns: auto 1fr auto;
  gap: 8px;
  align-items: start;
  padding: 6px 8px;
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
  font-size: var(--sm-font-xs);
}

.pdf-notes__list button {
  border: 0;
  background: transparent;
  color: var(--sm-color-text-muted);
  cursor: pointer;
}
</style>
