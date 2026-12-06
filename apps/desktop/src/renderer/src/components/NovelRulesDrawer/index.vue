<script setup lang="ts">
/** 小说清理规则：可配置替换、预览与命中反馈。 */
import { computed, ref, watch } from 'vue'
import {
  NButton,
  NDrawer,
  NDrawerContent,
  NEmpty,
  NInput,
  NPopconfirm,
  NSwitch,
  NTag,
} from 'naive-ui'
import { useNovel } from '@/hooks/useNovel'
import { t } from '@/i18n'

const props = defineProps<{ show: boolean; resourceId: number }>()
const emit = defineEmits<{ 'update:show': [value: boolean]; applied: [] }>()

const { rules, loadRules, addRule, editRule, removeRule, preview } = useNovel()
const name = ref('')
const pattern = ref('')
const replacement = ref('')
const busy = ref(false)
const previewChapters = ref<{ title: string; content: string }[]>([])
const previewHits = ref<{ name: string; matches: number }[]>([])

const canAdd = computed(() => name.value.trim() !== '' && pattern.value.trim() !== '')

async function refresh(): Promise<void> {
  await loadRules()
}

async function toggle(ruleId: number, enabled: boolean): Promise<void> {
  busy.value = true
  const ok = await editRule(ruleId, { enabled })
  busy.value = false
  if (ok) emit('applied')
}

async function submit(): Promise<void> {
  if (!canAdd.value) return
  busy.value = true
  const created = await addRule({
    name: name.value.trim(),
    pattern: pattern.value,
    replacement: replacement.value,
  })
  busy.value = false
  if (created) {
    name.value = ''
    pattern.value = ''
    replacement.value = ''
    emit('applied')
  }
}

async function drop(ruleId: number): Promise<void> {
  busy.value = true
  const ok = await removeRule(ruleId)
  busy.value = false
  if (ok) emit('applied')
}

async function runPreview(): Promise<void> {
  busy.value = true
  const result = await preview(props.resourceId)
  busy.value = false
  previewChapters.value = result?.chapters ?? []
  previewHits.value = result?.hits ?? []
}

watch(
  () => props.show,
  (value) => {
    if (value) {
      void refresh()
      void runPreview()
    }
  },
  { immediate: true },
)
</script>

<template>
  <n-drawer :show="show" :width="560" @update:show="emit('update:show', $event)">
    <n-drawer-content :title="t('novelRules' /* i18n: 清理规则 */)" closable>
      <p class="rules__hint">
        {{
          t('novelRulesHint' /* i18n: 导入和阅读时按顺序替换，原始文件不改动；命中次数会记录。 */)
        }}
      </p>
      <div class="rules__list">
        <div v-for="rule in rules" :key="rule.id" class="rules__item">
          <n-switch
            size="small"
            :value="rule.enabled"
            :disabled="busy"
            @update:value="toggle(rule.id, $event)"
          />
          <div class="rules__body">
            <div class="rules__name">
              {{ rule.name }}
              <n-tag v-if="rule.builtin" size="tiny" :bordered="false">
                {{ t('novelRuleBuiltin' /* i18n: 内置 */) }}
              </n-tag>
            </div>
            <code class="rules__pattern">{{ rule.pattern }}</code>
          </div>
          <n-popconfirm
            v-if="!rule.builtin"
            :positive-text="t('confirm' /* i18n: 确认 */)"
            :negative-text="t('cancel' /* i18n: 取消 */)"
            @positive-click="drop(rule.id)"
          >
            <template #trigger>
              <n-button size="tiny" quaternary type="error">{{
                t('delete' /* i18n: 删除 */)
              }}</n-button>
            </template>
            {{ t('novelRuleDeleteConfirm' /* i18n: 删除这条规则？ */) }}
          </n-popconfirm>
        </div>
        <n-empty
          v-if="!rules.length"
          :description="t('novelRulesEmpty' /* i18n: 还没有清理规则 */)"
        />
      </div>

      <div class="rules__form">
        <n-input v-model:value="name" :placeholder="t('novelRuleName' /* i18n: 规则名称 */)" />
        <n-input
          v-model:value="pattern"
          type="textarea"
          :rows="2"
          :placeholder="t('novelRulePattern' /* i18n: 正则，例如 ^广告：.*$ */)"
        />
        <n-input
          v-model:value="replacement"
          :placeholder="t('novelRuleReplacement' /* i18n: 替换成（留空即删除） */)"
        />
        <n-button type="primary" :disabled="!canAdd || busy" @click="submit">
          {{ t('novelRuleAdd' /* i18n: 添加规则 */) }}
        </n-button>
      </div>

      <div class="rules__preview">
        <div class="rules__preview-head">
          <strong>{{ t('novelRulePreview' /* i18n: 前 3 章预览 */) }}</strong>
          <n-button size="tiny" secondary :loading="busy" @click="runPreview">
            {{ t('refresh' /* i18n: 刷新 */) }}
          </n-button>
        </div>
        <div v-if="previewHits.length" class="rules__hits">
          <n-tag v-for="hit in previewHits" :key="hit.name" size="tiny" :bordered="false">
            {{ hit.name }} × {{ hit.matches }}
          </n-tag>
        </div>
        <div v-for="chapter in previewChapters" :key="chapter.title" class="rules__chapter">
          <strong>{{ chapter.title }}</strong>
          <pre>{{ chapter.content }}</pre>
        </div>
      </div>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.rules__hint {
  margin: 0 0 12px;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.rules__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 34vh;
  overflow-y: auto;
}
.rules__item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 8px 0;
  border-bottom: 1px solid var(--sm-color-border);
}
.rules__body {
  flex: 1;
  min-width: 0;
}
.rules__name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--sm-font-sm);
}
.rules__pattern {
  display: block;
  overflow: hidden;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rules__form {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 16px 0;
}
.rules__preview-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.rules__hits {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 8px 0;
}
.rules__chapter {
  margin-top: 8px;
  font-size: var(--sm-font-sm);
}
.rules__chapter pre {
  margin: 4px 0 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  white-space: pre-wrap;
}
</style>
