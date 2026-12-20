<template>
  <EntityEditorModal
    :show="show"
    kind="character"
    :entity="character ?? null"
    @update:show="(value: boolean) => $emit('update:show', value)"
    @saved="onSaved"
  />
</template>

<script setup lang="ts">
/** 角色编辑器：保留旧入口签名，实现合并到 EntityEditorModal */
import EntityEditorModal from '@/components/EntityEditorModal/index.vue'
import type { Character, Person } from '@/domain'

defineProps<{
  show: boolean
  character?: Character | null
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  saved: [character: Character]
}>()

function onSaved(entity: Character | Person): void {
  emit('saved', entity as Character)
}
</script>
