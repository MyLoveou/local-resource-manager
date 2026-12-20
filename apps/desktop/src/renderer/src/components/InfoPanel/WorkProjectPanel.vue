<template>
  <section class="work-project">
    <div class="work-project__head">
      <span class="work-project__title">{{ t('workProjectTitle' /* i18n: 项目状态 */) }}</span>
      <NButton size="tiny" quaternary :loading="loading" @click="load">{{
        t('refresh' /* i18n: 刷新 */)
      }}</NButton>
    </div>

    <NAlert v-if="error" type="error" :bordered="false" class="work-project__alert">
      {{ error }}
    </NAlert>

    <div class="work-project__row">
      <label class="work-project__field">
        <span>{{ t('workProjectStatus' /* i18n: 状态 */) }}</span>
        <NSelect v-model:value="status" size="small" :options="statusOptions" />
      </label>
      <label class="work-project__field">
        <span>{{ t('workProjectPriority' /* i18n: 优先级 */) }}</span>
        <NSelect v-model:value="priority" size="small" :options="priorityOptions" />
      </label>
    </div>

    <label class="work-project__field">
      <span>{{ t('workProjectNotes' /* i18n: 项目备注 */) }}</span>
      <NInput
        v-model:value="notes"
        type="textarea"
        :rows="3"
        :placeholder="t('workProjectNotesHint' /* i18n: 记录目标、下一步或阻塞项 */)"
      />
    </label>

    <div class="work-project__actions">
      <NButton size="tiny" type="primary" :loading="busy" @click="saveConfig">
        {{ t('saveWorkProject' /* i18n: 保存项目状态 */) }}
      </NButton>
      <NButton size="tiny" :disabled="!lastPath" @click="continueLast">
        {{ t('workContinueLast' /* i18n: 继续上次位置 */) }}
      </NButton>
    </div>
    <div class="work-project__recent">
      <span class="work-project__recent-title">{{
        t('workRecentFiles' /* i18n: 最近文件 */)
      }}</span>
      <p v-if="!recentFiles.length" class="work-project__recent-empty">
        {{ t('workNoRecentFiles' /* i18n: 还没有打开过文件 */) }}
      </p>
      <button
        v-for="item in recentFiles"
        :key="item.path"
        type="button"
        class="work-project__recent-item"
        :title="item.path"
        @click="openRecent(item.path)"
      >
        {{ item.name }}
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { NAlert, NButton, NInput, NSelect } from 'naive-ui'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useWorkProject } from '@/hooks/useWorkProject'

const props = defineProps<{ resourceId: number }>()
const { t } = useI18n()
const { config, loading, busy, error, load, save } = useWorkProject(() => props.resourceId)

const status = ref<'active' | 'paused' | 'done' | 'archived'>('active')
const priority = ref<'low' | 'medium' | 'high'>('medium')
const notes = ref('')
const lastPath = ref('')
const recentFiles = ref<Array<{ name: string; path: string }>>([])

function loadRecent(): void {
  try {
    const raw = JSON.parse(localStorage.getItem(`work:recent:${props.resourceId}`) ?? '[]')
    recentFiles.value = Array.isArray(raw)
      ? raw.filter(
          (item): item is { name: string; path: string } =>
            typeof item?.name === 'string' && typeof item?.path === 'string',
        )
      : []
  } catch {
    recentFiles.value = []
  }
}

function onRecentChanged(event: Event): void {
  const detail = (event as CustomEvent<number>).detail
  if (detail === props.resourceId) loadRecent()
}

function openRecent(path: string): void {
  lastPath.value = path
  window.electron?.openPath(path)
}

watch(() => props.resourceId, loadRecent)

onMounted(() => {
  loadRecent()
  window.addEventListener('work:recent', onRecentChanged)
})
onUnmounted(() => window.removeEventListener('work:recent', onRecentChanged))

const statusOptions = computed(() => [
  { label: t('workStatusActive' /* i18n: 进行中 */), value: 'active' },
  { label: t('workStatusPaused' /* i18n: 已暂停 */), value: 'paused' },
  { label: t('workStatusDone' /* i18n: 已完成 */), value: 'done' },
  { label: t('workStatusArchived' /* i18n: 已归档 */), value: 'archived' },
])
const priorityOptions = computed(() => [
  { label: t('workPriorityLow' /* i18n: 低 */), value: 'low' },
  { label: t('workPriorityMedium' /* i18n: 中 */), value: 'medium' },
  { label: t('workPriorityHigh' /* i18n: 高 */), value: 'high' },
])

watch(
  config,
  (value) => {
    if (!value) return
    status.value = value.status
    priority.value = value.priority
    notes.value = value.notes
    lastPath.value = value.lastPath
  },
  { immediate: true },
)

async function saveConfig(): Promise<void> {
  await save({
    status: status.value,
    priority: priority.value,
    notes: notes.value,
    lastPath: lastPath.value,
  })
}

function continueLast(): void {
  const stored = localStorage.getItem(`work:last:${props.resourceId}`)
  const target = stored || lastPath.value
  if (target) {
    lastPath.value = target
    window.electron?.openPath(target)
  }
}
</script>

<style scoped>
.work-project {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
  margin-top: var(--sm-space-3);
  padding-top: var(--sm-space-3);
  border-top: 1px solid var(--sm-color-border);
}

.work-project__head,
.work-project__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
}

.work-project__title {
  font-size: var(--sm-font-sm);
  font-weight: 600;
  color: var(--sm-color-text);
}

.work-project__row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--sm-space-2);
}

.work-project__field {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.work-project__actions {
  justify-content: flex-start;
}

.work-project__alert {
  font-size: var(--sm-font-xs);
}

.work-project__recent {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
}

.work-project__recent-title {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.work-project__recent-empty {
  margin: 0;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.work-project__recent-item {
  overflow: hidden;
  padding: 2px 0;
  border: 0;
  background: none;
  color: var(--sm-color-primary);
  font-size: var(--sm-font-xs);
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: pointer;
}
</style>
