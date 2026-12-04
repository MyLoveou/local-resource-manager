<template>
  <EntityEditorModal
    :show="show"
    kind="person"
    :entity="person ?? null"
    @update:show="(value: boolean) => $emit('update:show', value)"
    @saved="onSaved"
  />
</template>

<script setup lang="ts">
/** 扮演者编辑器：保留旧入口签名，实现合并到 EntityEditorModal */
import EntityEditorModal from '@/components/EntityEditorModal/index.vue'
import type { Character, Person } from '@/domain'

defineProps<{
  show: boolean
  person?: Person | null
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  saved: [person: Person]
}>()

function onSaved(entity: Character | Person): void {
  emit('saved', entity as Person)
}
</script>
