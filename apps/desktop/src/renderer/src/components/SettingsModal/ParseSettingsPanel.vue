<template>
  <p class="set-modal__hint">
    {{
      t(
        'oneRegexPerLineWithNamed' /* i18n: 每行一条正则，命名组：title / author / bv / ep / date。用户规则优先于内置 bilidown 规则；不匹配时按文件名原样导入。文件名带 BV 的视频会自动获取元数据。 */,
      )
    }}
  </p>
  <n-input
    type="textarea"
    :autosize="{ minRows: 4, maxRows: 12 }"
    :value="parseRulesText"
    placeholder="^(?P<ep>\d+)-UP (?P<author>.+?)-(?P<bv>BV1[0-9A-Za-z]{9})-(?P<date>\d{4}-\d{1,2}-\d{1,2})-(?P<title>.+)$"
    :disabled="busy"
    @update:value="parseRulesText = $event"
  />
  <div class="set-modal__parse-switches">
    <n-switch
      :value="parseTitleWithEp"
      :disabled="busy"
      @update:value="parseTitleWithEp = $event"
    />
    <span>{{ t('titlesHaveAnEpPrefix43' /* i18n: 标题带 EP 前缀（43. 标题） */) }}</span>
  </div>
  <div class="set-modal__parse-switches">
    <n-switch
      :value="parseAutoCollection"
      :disabled="busy"
      @update:value="parseAutoCollection = $event"
    />
    <span>{{
      t(
        'groupWatchedVideosIntoCollectionsAutomatically' /* i18n: 监视视频自动归集合集（按目录名） */,
      )
    }}</span>
  </div>
  <n-button size="small" type="primary" :loading="busy" @click="saveParse">
    {{ t('save' /* i18n: 保存 */) }}
  </n-button>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { NButton, NInput, NSwitch } from 'naive-ui'
import { notify } from '@/application/notify'
import { saveParseSettings, type SettingsView } from '@/hooks/useSettingsSave'

const props = defineProps<{ view: SettingsView | null }>()
const emit = defineEmits<{ 'update:view': [value: SettingsView] }>()

const busy = ref(false)
const parseRulesText = ref('')
const parseTitleWithEp = ref(false)
const parseAutoCollection = ref(false)
let initialized = false

// 设置弹窗每次打开都会重新挂载；等到父级第一次读到设置后灌一次表单。
// 其它面板保存后 view 也会整体替换，但不应冲掉这里未保存的输入。
watch(
  () => props.view,
  (view) => {
    if (!view || initialized) return
    initialized = true
    parseRulesText.value = (view.parse?.rules ?? []).join('\n')
    parseTitleWithEp.value = view.parse?.titleWithEp ?? false
    parseAutoCollection.value = view.parse?.autoCollection ?? false
  },
  { immediate: true },
)

async function saveParse(): Promise<void> {
  const rules = parseRulesText.value
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
  busy.value = true
  try {
    const view = await saveParseSettings({
      rules,
      titleWithEp: parseTitleWithEp.value,
      autoCollection: parseAutoCollection.value,
    })
    parseRulesText.value = (view.parse?.rules ?? []).join('\n')
    emit('update:view', view)
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('saveNamingRules' /* i18n: 保存命名解析规则 */),
    })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped lang="less">
.set-modal__hint {
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
  margin: 0 0 var(--sm-space-2);
}
.set-modal__parse-switches {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  margin: 10px 0;
  font-size: var(--sm-font-base);
}
</style>
