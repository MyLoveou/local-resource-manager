<template>
  <p v-if="envLocked" class="sm-hint">
    {{ t('watchedFoldersAreProvidedByAn' /* i18n: 监视目录由环境变量提供，不能在此修改 */) }}
  </p>
  <p v-else class="sm-hint">
    {{
      t(
        'sourceFoldersAreWatchedPerResource' /* i18n: 按资源类型监视源目录，目录内新增文件会自动进入对应类型。保存后立即生效。 */,
      )
    }}
  </p>
  <div v-for="row in watchRows" :key="row.type" class="settings-watch">
    <div class="settings-watch__head">
      <div class="settings-watch__label">{{ row.label }}</div>
      <n-button size="tiny" :disabled="busy || envLocked" @click="addDir(row.type)">
        {{ t('addFolder' /* i18n: 添加目录 */) }}
      </n-button>
    </div>
    <div class="settings-watch__tags">
      <n-tag
        v-for="dir in watchDirs[row.type] ?? []"
        :key="dir"
        closable
        size="small"
        :disabled="busy || envLocked"
        @close="removeDir(row.type, dir)"
      >
        {{ dir }}
      </n-tag>
      <span v-if="!watchDirs[row.type]?.length" class="settings-watch__empty">
        {{ t('notWatched' /* i18n: 未监视 */) }}
      </span>
    </div>
  </div>
  <div class="settings-watch">
    <div class="settings-watch__label">{{ t('watchExcludes' /* i18n: 排除规则 */) }}</div>
    <p class="sm-hint">
      {{
        t(
          'watchExcludesHint' /* i18n: 每行一条相对路径 glob，如 **\/node_modules/**、*.tmp；匹配的文件和目录不会自动入库。 */,
        )
      }}
    </p>
    <n-input
      v-model:value="excludesText"
      type="textarea"
      :autosize="{ minRows: 3, maxRows: 8 }"
      :disabled="busy || envLocked"
      :placeholder="'**/node_modules/**\n*.tmp'"
    />
  </div>
  <n-button size="small" type="primary" :loading="busy" :disabled="envLocked" @click="save">
    {{ t('save' /* i18n: 保存 */) }}
  </n-button>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput, NTag } from 'naive-ui'
import { notify } from '@/application/notify'
import { saveWatchSettings, type SettingsView } from '@/hooks/useSettingsSave'
import { TYPE_PROFILES } from '@/domain'

const props = defineProps<{ view: SettingsView | null; busy: boolean }>()
const emit = defineEmits<{ 'update:view': [value: SettingsView] }>()
const { t } = useI18n()

const watchDirs = ref<Record<string, string[]>>({})
const excludesText = ref('')
const saving = ref(false)
const busy = computed(() => props.busy || saving.value)
const envLocked = computed(() => props.view?.watch.envLocked ?? false)
const watchRows = computed(() =>
  TYPE_PROFILES.filter(
    (profile) => profile.extensions.length > 0 && profile.ingestKind !== 'package',
  ).map((profile) => ({ type: profile.type, label: profile.label })),
)

watch(
  () => props.view,
  (view) => {
    watchDirs.value = { ...(view?.watch?.dirs ?? {}) }
    excludesText.value = (view?.watch?.excludes ?? []).join('\n')
  },
  { immediate: true },
)

async function addDir(type: string): Promise<void> {
  const api = window.electron
  if (!api?.selectDirectory) {
    notify.toast.error(t('folderSelectionIsNotAvailableIn' /* i18n: 当前环境不能选择文件夹 */))
    return
  }
  const result = await api.selectDirectory()
  if (!result) return
  const current = watchDirs.value[type] ?? []
  if (current.includes(result)) {
    notify.toast.info(t('thisFolderIsAlreadyInThe' /* i18n: 该目录已在监视列表中 */))
    return
  }
  watchDirs.value = { ...watchDirs.value, [type]: [...current, result] }
}
function removeDir(type: string, dir: string): void {
  const current = watchDirs.value[type] ?? []
  watchDirs.value = { ...watchDirs.value, [type]: current.filter((item) => item !== dir) }
}

async function save(): Promise<void> {
  saving.value = true
  try {
    const excludes = excludesText.value
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
    emit('update:view', await saveWatchSettings(watchDirs.value, excludes))
    notify.toast.success(t('savedWatchingIsNowActive' /* i18n: 已保存，监视已生效 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('saveWatchedFolder' /* i18n: 保存监视目录 */),
    })
  } finally {
    saving.value = false
  }
}
</script>

<style scoped lang="less">
.settings-watch {
  margin-bottom: 12px;
}

.settings-watch__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.settings-watch__label {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text);
}

.settings-watch__tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.settings-watch__empty {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
</style>
