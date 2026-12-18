<template>
  <Teleport to="body">
    <div v-if="open" class="command-palette" @mousedown.self="close">
      <div
        class="command-palette__panel"
        role="dialog"
        aria-modal="true"
        :aria-label="t('commandPaletteTitle' /* i18n: 命令面板 */)"
        @keydown.tab.prevent
      >
        <input
          ref="inputRef"
          v-model="query"
          class="command-palette__input"
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded="true"
          :aria-controls="listId"
          :aria-activedescendant="activeOptionId"
          :aria-label="t('commandPaletteTitle' /* i18n: 命令面板 */)"
          :placeholder="t('commandPalettePlaceholder' /* i18n: 输入命令名称… */)"
          autocomplete="off"
          spellcheck="false"
          @keydown="onKeydown"
        />
        <div
          :id="listId"
          class="command-palette__list"
          role="listbox"
          :aria-label="t('commandPaletteTitle' /* i18n: 命令面板 */)"
        >
          <template v-if="sections.length">
            <template v-for="section in sections" :key="section.group">
              <div class="command-palette__group" role="presentation">
                {{ section.label }}
              </div>
              <div
                v-for="entry in section.entries"
                :id="entry.optionId"
                :key="entry.command.id"
                class="command-palette__option"
                :class="{
                  'command-palette__option--active': entry.index === activeIndex,
                  'command-palette__option--disabled': entry.command.disabled,
                }"
                role="option"
                :aria-selected="entry.index === activeIndex"
                :aria-disabled="entry.command.disabled ? 'true' : undefined"
                @mousedown.prevent
                @mousemove="setActive(entry)"
                @click="choose(entry.command)"
              >
                {{ entry.command.title }}
              </div>
            </template>
          </template>
          <div v-else class="command-palette__empty" role="status">
            {{ t('noMatchingCommands' /* i18n: 没有匹配的命令 */) }}
          </div>
        </div>
        <div class="command-palette__footer">
          {{ t('commandPaletteHint' /* i18n: ↑↓ 选择 · Enter 执行 · Esc 关闭 */) }}
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, toRef, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { filterCommands, type CommandGroup, type CommandItem } from '@/domain/commands/filter'
import { useOverlayEscape } from '@/hooks/useOverlayEscape'

interface PaletteEntry {
  command: CommandItem
  index: number
  optionId: string
}

interface PaletteSection {
  group: CommandGroup
  label: string
  entries: PaletteEntry[]
}

const props = defineProps<{
  open: boolean
  commands: CommandItem[]
}>()
const emit = defineEmits<{
  'update:open': [open: boolean]
  run: [id: string]
}>()
const { t } = useI18n()

const GROUP_ORDER: readonly CommandGroup[] = ['navigate', 'action', 'ai']
const instanceId = useId()
const listId = `command-palette-list-${instanceId}`
const inputRef = ref<HTMLInputElement | null>(null)
const query = ref('')
const activeIndex = ref(-1)

function groupLabel(group: CommandGroup): string {
  if (group === 'navigate') return t('commandGroupNavigate' /* i18n: 导航 */)
  if (group === 'action') return t('commandGroupAction' /* i18n: 操作 */)
  return t('commandGroupAi' /* i18n: AI */)
}

const filtered = computed(() => filterCommands(props.commands, query.value))
const sections = computed<PaletteSection[]>(() => {
  let index = 0
  return GROUP_ORDER.map((group) => {
    const entries = filtered.value
      .filter((command) => command.group === group)
      .map<PaletteEntry>((command) => {
        const entry = {
          command,
          index,
          optionId: `command-palette-option-${instanceId}-${index}`,
        }
        index += 1
        return entry
      })
    return { group, label: groupLabel(group), entries }
  }).filter((section) => section.entries.length > 0)
})
const entries = computed(() => sections.value.flatMap((section) => section.entries))
const activeEntry = computed(() => entries.value[activeIndex.value] ?? null)
const activeOptionId = computed(() => activeEntry.value?.optionId)

function firstEnabledIndex(list: PaletteEntry[]): number {
  return list.findIndex((entry) => !entry.command.disabled)
}

function resetActive(): void {
  activeIndex.value = firstEnabledIndex(entries.value)
}

watch(query, resetActive)
watch(() => props.commands, resetActive)
watch(
  () => props.open,
  (open) => {
    if (!open) return
    query.value = ''
    resetActive()
    void nextTick(() => inputRef.value?.focus())
  },
  { immediate: true },
)
watch(activeOptionId, (id) => {
  if (!id) return
  void nextTick(() => document.getElementById(id)?.scrollIntoView({ block: 'nearest' }))
})

function setActive(entry: PaletteEntry): void {
  activeIndex.value = entry.index
}

function move(delta: number): void {
  const list = entries.value
  if (!list.length) return
  let index = activeIndex.value
  for (let step = 0; step < list.length; step += 1) {
    index = (index + delta + list.length) % list.length
    if (!list[index]?.command.disabled) {
      activeIndex.value = index
      return
    }
  }
}

function choose(command: CommandItem): void {
  if (command.disabled) return
  emit('run', command.id)
}

function close(): void {
  emit('update:open', false)
}

function onKeydown(event: KeyboardEvent): void {
  if (event.isComposing || event.keyCode === 229) return
  if (event.key === 'ArrowDown') {
    event.preventDefault()
    move(1)
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    move(-1)
  } else if (event.key === 'Enter') {
    event.preventDefault()
    if (activeEntry.value) choose(activeEntry.value.command)
  }
  // Esc 不在这里处理：由 overlayLayers（useOverlayEscape）统一关闭，避免双关。
}

useOverlayEscape(toRef(props, 'open'), close, { allowInTypingTarget: true })
</script>

<style scoped lang="less">
.command-palette {
  position: fixed;
  inset: 0;
  z-index: var(--sm-z-modal);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 12vh var(--sm-space-4) var(--sm-space-4);
  background: color-mix(in srgb, var(--sm-color-overlay-strong) 55%, transparent);
}

.command-palette__panel {
  display: flex;
  flex-direction: column;
  width: min(560px, 100%);
  max-height: 60vh;
  overflow: hidden;
  color: var(--sm-color-text);
  background: var(--sm-color-bg-raised);
  border: 1px solid var(--sm-color-border);
  border-radius: var(--sm-radius-lg);
  box-shadow: var(--sm-shadow-modal);
}

.command-palette__input {
  width: 100%;
  padding: var(--sm-space-4);
  border: 0;
  border-bottom: 1px solid var(--sm-color-border);
  outline: none;
  background: transparent;
  color: var(--sm-color-text);
  font-family: inherit;
  font-size: var(--sm-font-md);
  line-height: var(--sm-line-base);
}

.command-palette__input::placeholder {
  color: var(--sm-color-text-muted);
}

.command-palette__input:focus-visible {
  outline: none;
  box-shadow: none;
}

.command-palette__list {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: var(--sm-space-2);
}

.command-palette__group {
  padding: var(--sm-space-2) var(--sm-space-3) var(--sm-space-1);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.command-palette__option {
  padding: var(--sm-space-2) var(--sm-space-3);
  border-radius: var(--sm-radius-control);
  color: var(--sm-color-text);
  font-size: var(--sm-font-base);
  line-height: var(--sm-line-tight);
  cursor: pointer;
}

.command-palette__option--active {
  color: var(--sm-color-primary);
  background: var(--sm-color-primary-soft);
}

.command-palette__option--disabled {
  opacity: 0.5;
  cursor: default;
}

.command-palette__empty {
  padding: var(--sm-space-5);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  text-align: center;
}

.command-palette__footer {
  padding: var(--sm-space-2) var(--sm-space-4);
  border-top: 1px solid var(--sm-color-border);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-xs);
  text-align: center;
}
</style>
