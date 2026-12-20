<template>
  <aside class="set__nav" :aria-label="t('settings' /* i18n: 设置 */)">
    <n-input
      v-model:value="filterModel"
      size="small"
      clearable
      class="set__search"
      :placeholder="t('settingsSearch' /* i18n: 搜索设置 */)"
    />
    <div v-for="group in groups" :key="group.id" class="set__nav-group">
      <div class="set__nav-label">{{ group.label }}</div>
      <button
        v-for="item in group.items"
        :key="item.id"
        type="button"
        class="set__nav-item"
        :class="{ 'is-active': activeTab === item.id }"
        :title="item.desc"
        @click="emit('select', item.id)"
      >
        <span class="set__nav-name">{{ item.label }}</span>
        <span class="set__nav-desc">{{ item.desc }}</span>
      </button>
    </div>
    <p v-if="!groups.length" class="set__empty">
      {{ t('settingsNoMatch' /* i18n: 没有匹配的设置项 */) }}
    </p>
  </aside>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { NInput } from 'naive-ui'
import type { SettingsGroup } from './settingsSections'
import type { SettingsTab } from './settingsNavigation'

const props = defineProps<{
  filter: string
  groups: SettingsGroup[]
  activeTab: SettingsTab
}>()
const emit = defineEmits<{
  'update:filter': [value: string]
  select: [tab: SettingsTab]
}>()

const filterModel = computed({
  get: () => props.filter,
  set: (value: string) => emit('update:filter', value ?? ''),
})
</script>

<style scoped lang="less">
.set__nav {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  flex: 0 0 218px;
  width: 218px;
  padding: var(--sm-space-3);
  overflow-y: auto;
  border-right: 1px solid var(--sm-color-border);
  background: var(--sm-color-bg-muted);
  box-sizing: border-box;
}
.set__search {
  margin-bottom: var(--sm-space-2);
}
.set__nav-label {
  padding: var(--sm-space-2) var(--sm-space-2) var(--sm-space-1);
  font-size: var(--sm-font-xs);
  letter-spacing: 0.04em;
  color: var(--sm-color-text-muted);
}
.set__nav-item {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 1px;
  width: 100%;
  border: none;
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: var(--sm-color-text);
  text-align: left;
  padding: 6px var(--sm-space-2);
  cursor: pointer;
}
.set__nav-item:hover {
  background: var(--sm-color-bg-surface);
}
.set__nav-item.is-active {
  background: var(--sm-color-bg-surface);
  box-shadow: inset 2px 0 0 var(--sm-color-primary);
}
.set__nav-name {
  font-size: var(--sm-font-base);
}
.set__nav-item.is-active .set__nav-name {
  color: var(--sm-color-primary);
  font-weight: 600;
}
.set__nav-desc {
  font-size: var(--sm-font-xs);
  line-height: var(--sm-line-tight);
  color: var(--sm-color-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.set__empty {
  margin: 0;
  padding: var(--sm-space-3) var(--sm-space-2);
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
@media (max-width: 720px) {
  .set__nav {
    flex: none;
    width: auto;
    flex-direction: row;
    align-items: center;
    overflow-x: auto;
    overflow-y: hidden;
    border-right: none;
    border-bottom: 1px solid var(--sm-color-border);
    padding: var(--sm-space-2);
  }
  .set__search {
    flex: 0 0 160px;
    margin-bottom: 0;
  }
  .set__nav-group {
    display: contents;
  }
  .set__nav-label {
    display: none;
  }
  .set__nav-item {
    width: auto;
    white-space: nowrap;
  }
  .set__nav-desc {
    display: none;
  }
}
</style>
