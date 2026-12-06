<template>
  <section class="info-panel-section">
    <div class="info-panel-section-title">
      {{ t('organize' /* i18n: 组织 */) }}
    </div>
    <div class="info-panel-label">
      {{ t('rating' /* i18n: 评分 */) }}
    </div>
    <n-rate allow-half :count="5" :value="rating" @update:value="emit('update:rating', $event)" />
    <div class="info-panel-label">
      {{ t('category' /* i18n: 分类 */) }}
    </div>
    <n-select
      multiple
      filterable
      clearable
      :options="categoryOptions"
      :value="categoryIds"
      @update:value="(value: number[]) => emit('update:category-ids', value ?? [])"
    />
    <div class="info-panel-label">
      {{ t('tagsEnterToAdd' /* i18n: 标签（Enter 添加） */) }}
    </div>
    <div class="info-panel-tags">
      <n-tag v-for="name in tagNames" :key="name" closable @close="emit('remove-tag', name)">
        {{ name }}
      </n-tag>
      <n-input
        :value="tagInput"
        :placeholder="t('enterTag' /* i18n: 输入标签 */)"
        size="small"
        style="width: 120px"
        @update:value="emit('update:tag-input', $event)"
        @keydown.enter.prevent="emit('commit-tag')"
      />
    </div>
    <div class="info-panel-label">
      {{ t('characters' /* i18n: 角色 */) }}
    </div>
    <n-select
      multiple
      filterable
      clearable
      :options="characterOptions"
      :value="characterIds"
      :loading="characterBusy"
      @update:value="(value: number[]) => emit('update:characters', value ?? [])"
    />
    <div class="info-panel-label">
      {{ t('actors' /* i18n: 扮演者 */) }}
    </div>
    <n-select
      multiple
      filterable
      clearable
      :options="personOptions"
      :value="personIds"
      :loading="personBusy"
      @update:value="(value: number[]) => emit('update:persons', value ?? [])"
    />
    <template v-if="resourceType === 'av' && personRoles.length">
      <div class="info-panel-label">
        {{ t('personRole' /* i18n: 人物角色 */) }}
      </div>
      <div class="info-panel-roles">
        <div
          v-for="person in personRoles"
          :key="`${person.id}:${person.character ?? ''}`"
          class="info-panel-role-row"
        >
          <span class="info-panel-role-name">{{ person.name }}</span>
          <n-input
            size="tiny"
            :default-value="person.character ?? ''"
            :placeholder="t('characterName' /* i18n: 角色名 */)"
            :disabled="roleBusy"
            style="width: 108px"
            @change="(value: string) => emit('update:person-character', person.id, value || null)"
          />
          <n-select
            size="tiny"
            clearable
            :value="person.role ?? null"
            :options="roleOptions"
            :disabled="roleBusy"
            style="width: 96px"
            @update:value="(value: string | null) => emit('update:person-role', person.id, value)"
          />
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()

import { NInput, NRate, NSelect, NTag } from 'naive-ui'
import type { PersonBrief } from '@/domain'

defineProps<{
  rating: number
  categoryOptions: { label: string; value: number }[]
  categoryIds: number[]
  tagNames: string[]
  tagInput: string
  characterOptions: { label: string; value: number }[]
  characterIds: number[]
  characterBusy: boolean
  personOptions: { label: string; value: number }[]
  personIds: number[]
  personBusy: boolean
  personRoles: PersonBrief[]
  roleBusy: boolean
  resourceType?: string
}>()

const roleOptions = computed(() => [
  { label: t('roleActress' /* i18n: 女优 */), value: 'actress' },
  { label: t('roleDirector' /* i18n: 监督 */), value: 'director' },
  { label: t('roleStudio' /* i18n: 厂牌 */), value: 'studio' },
  { label: t('roleOther' /* i18n: 其他 */), value: 'other' },
])

const emit = defineEmits<{
  'update:rating': [value: number]
  'update:category-ids': [value: number[]]
  'update:tag-input': [value: string]
  'remove-tag': [name: string]
  'commit-tag': []
  'update:characters': [value: number[]]
  'update:persons': [value: number[]]
  'update:person-role': [personId: number, role: string | null]
  'update:person-character': [personId: number, character: string | null]
}>()
</script>

<style scoped lang="less">
.info-panel-section {
  padding: 12px 0;
}

.info-panel-section-title {
  color: var(--sm-color-text);
  font-size: 12px;
  font-weight: 600;
}

.info-panel-label {
  margin: 12px 0 6px;
  color: var(--sm-color-text-muted);
  font-size: 11px;
}

.info-panel-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.info-panel-roles {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.info-panel-role-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.info-panel-role-name {
  color: var(--sm-color-text);
  font-size: var(--sm-font-sm);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
