<template>
  <n-modal
    :show="show"
    preset="card"
    :title="t('settings' /* i18n: 设置 */)"
    :content-style="{ padding: '0' }"
    :header-style="{ fontSize: 'var(--sm-font-md)' }"
    class="set-modal sm-dialog--lg"
    @update:show="onShow"
  >
    <div class="set">
      <SettingsNav
        v-model:filter="filter"
        :groups="visibleGroups"
        :active-tab="activeTab"
        @select="selectTab"
      />
      <main class="set__main">
        <header class="set__head">
          <h3 class="set__title">{{ activeSection.label }}</h3>
          <p class="set__desc">{{ activeSection.desc }}</p>
        </header>
        <div class="set__body">
          <section class="set-pane">
            <KeepAlive>
              <component
                :is="activeSection.component"
                v-bind="panelBindings"
                v-on="panelListeners"
              />
            </KeepAlive>
          </section>
        </div>
      </main>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { NModal } from 'naive-ui'
import { useSettingsView, type SettingsView } from '@/hooks/useSettingsView'
import SettingsNav from './SettingsNav.vue'
import {
  fallbackSettingsTab,
  filterSettingsGroups,
  isSettingsTab,
  restoreSettingsTab,
  type SettingsTab,
} from './settingsNavigation'
import { useSettingsSections } from './settingsSections'

const props = defineProps<{
  show: boolean
  tab?: string
}>()
const emit = defineEmits<{
  'update:show': [boolean]
}>()

const activeTab = ref<SettingsTab>(restoreSettingsTab(localStorage.getItem('settings:tab')))
const filter = ref('')
const { view, load } = useSettingsView()
const { sections, groups } = useSettingsSections()
const visibleGroups = computed(() => filterSettingsGroups(groups.value, filter.value))
const activeSection = computed(
  () => sections.value.find((item) => item.id === activeTab.value) ?? sections.value[0],
)
const panelBindings = computed(() => {
  const section = activeSection.value
  if (!section.needsView) return {}
  return section.needsBusy ? { view: view.value, busy: false } : { view: view.value }
})
const panelListeners = computed(() =>
  activeSection.value.needsView ? { 'update:view': onViewChange } : {},
)

function onViewChange(value: SettingsView): void {
  view.value = value
}
function selectTab(tab: SettingsTab): void {
  activeTab.value = tab
  localStorage.setItem('settings:tab', tab)
}
function onShow(value: boolean): void {
  emit('update:show', value)
}
watch(
  [() => props.show, () => props.tab],
  ([open, tab]) => {
    if (open && isSettingsTab(tab)) selectTab(tab)
    if (open) {
      filter.value = ''
      void load()
    }
  },
  {
    immediate: true,
  },
)
watch(visibleGroups, (list) => {
  if (!filter.value.trim() || !list.length) return
  const fallback = fallbackSettingsTab(list, activeTab.value)
  if (fallback) selectTab(fallback)
})
</script>

<style scoped lang="less">
.set {
  display: flex;
  height: min(66vh, 600px);
  min-height: 420px;
  border-top: 1px solid var(--sm-color-border);
}
.set__main {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
  background: var(--sm-color-bg-surface);
}
.set__head {
  flex: none;
  padding: var(--sm-space-3) var(--sm-space-4);
  border-bottom: 1px solid var(--sm-color-border);
}
.set__title {
  margin: 0;
  font-size: var(--sm-font-md);
}
.set__desc {
  margin: var(--sm-space-1) 0 0;
  font-size: var(--sm-font-sm);
  color: var(--sm-color-text-muted);
}
.set__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--sm-space-4);
}
.set-pane {
  outline: none;
}
@media (max-width: 720px) {
  .set {
    flex-direction: column;
    height: min(74vh, 640px);
  }
  .set__head {
    padding: var(--sm-space-2) var(--sm-space-3);
  }
  .set__body {
    padding: var(--sm-space-3);
  }
}
</style>
