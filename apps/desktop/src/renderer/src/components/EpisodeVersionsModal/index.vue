<template>
  <n-modal
    v-model:show="show"
    class="sm-dialog--md"
    preset="card"
    :title="
      t('episodeVersions' /* i18n: 版本管理 */) + ' · EP' + String(episodeNumber).padStart(2, '0')
    "
    :mask-closable="!busy"
  >
    <div class="versions">
      <n-list v-if="versions.length" hoverable>
        <n-list-item v-for="item in versions" :key="item.fileId">
          <div class="versions__row">
            <div class="versions__meta">
              <span class="versions__name">{{ item.name }}</span>
              <span class="versions__label">
                {{
                  item.label || (item.isDefault ? t('episodeVersionDefault' /* i18n: 默认 */) : '')
                }}
              </span>
              <span class="versions__size">{{ sizeLabel(item.size) }}</span>
            </div>
            <div class="versions__actions">
              <n-tag v-if="item.isDefault" size="small" type="success">
                {{ t('episodeVersionDefault' /* i18n: 默认 */) }}
              </n-tag>
              <n-button
                v-else
                size="tiny"
                secondary
                :disabled="busy"
                @click="onDefault(item.fileId)"
              >
                {{ t('episodeVersionSetDefault' /* i18n: 设为默认 */) }}
              </n-button>
              <n-button
                v-if="!item.isDefault"
                size="tiny"
                quaternary
                type="error"
                :disabled="busy"
                @click="onRemove(item.fileId)"
              >
                {{ t('remove' /* i18n: 移出 */) }}
              </n-button>
            </div>
          </div>
        </n-list-item>
      </n-list>
      <n-empty v-else :description="t('episodeVersionsEmpty' /* i18n: 暂无其他版本 */)" />

      <div class="versions__add">
        <n-select
          v-model:value="candidate"
          class="versions__select"
          size="small"
          filterable
          clearable
          :options="candidateOptions"
          :placeholder="t('episodeVersionAdd' /* i18n: 添加文件 */)"
          :disabled="busy"
        />
        <n-button size="small" :disabled="busy || !candidate" @click="onAdd">
          {{ t('episodeVersionAdd' /* i18n: 添加文件 */) }}
        </n-button>
      </div>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
/** 同一集的版本管理：默认版本来自 episodes.file_id，其余在 episode_files。 */
import { toRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NEmpty, NList, NListItem, NModal, NSelect, NTag } from 'naive-ui'
import { notify } from '@/application/notify'
import { useEpisodeVersions } from '@/hooks/useEpisodeVersions'

const props = defineProps<{
  resourceId: number
  episodeId: number
  episodeNumber: number
}>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const show = defineModel<boolean>('show', { default: false })
const { versions, candidate, candidateOptions, busy, sizeLabel, load, add, remove, setDefault } =
  useEpisodeVersions(toRef(props, 'resourceId'), toRef(props, 'episodeId'))

async function guard(action: () => Promise<boolean>): Promise<void> {
  try {
    if (await action()) emit('changed')
  } catch (error) {
    notify.fromError(error, { context: t('episodeVersions' /* i18n: 版本管理 */) })
  }
}

function onAdd(): void {
  void guard(add)
}

function onRemove(fileId: number): void {
  void guard(() => remove(fileId))
}

function onDefault(fileId: number): void {
  void guard(() => setDefault(fileId))
}

watch(show, (open) => {
  if (!open) return
  candidate.value = null
  void load().catch((error) =>
    notify.fromError(error, { context: t('episodeVersions' /* i18n: 版本管理 */) }),
  )
})
</script>

<style scoped lang="less">
.versions {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.versions__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.versions__meta {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.versions__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.versions__label {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}

.versions__size {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}

.versions__actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.versions__add {
  display: flex;
  gap: 8px;
}

.versions__select {
  flex: 1;
  min-width: 0;
}
</style>
