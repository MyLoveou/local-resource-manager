<template>
  <section class="info-panel-section">
    <div class="info-panel-section-title">
      {{ t('organize' /* i18n: 组织 */) }}
    </div>
    <div class="info-panel-label">
      {{ t('rating' /* i18n: 评分 */) }}
    </div>
    <n-rate
      allow-half
      :count="5"
      :value="draft.ratingStars"
      @update:value="actions.setRating($event)"
    />
    <div class="info-panel-label">
      {{ t('category' /* i18n: 分类 */) }}
    </div>
    <n-select
      multiple
      filterable
      clearable
      :options="state.categoryOptions"
      :value="draft.categoryIds"
      @update:value="(value: number[]) => actions.setCategoryIds(value ?? [])"
    />
    <div class="info-panel-label">
      {{ t('tagsEnterToAdd' /* i18n: 标签（Enter 添加） */) }}
    </div>
    <div class="info-panel-tags">
      <n-tag v-for="name in draft.tagNames" :key="name" closable @close="actions.removeTag(name)">
        {{ name }}
      </n-tag>
      <n-input
        :value="draft.tagInput"
        :placeholder="t('enterTag' /* i18n: 输入标签 */)"
        size="small"
        style="width: 120px"
        @update:value="actions.setTagInput($event)"
        @keydown.enter.prevent="actions.commitTag()"
      />
    </div>
    <div class="info-panel-label">
      {{ t('characters' /* i18n: 角色 */) }}
    </div>
    <n-select
      multiple
      filterable
      clearable
      :options="state.characterOptions"
      :value="state.characterIds"
      :loading="state.characterBusy"
      @update:value="(value: number[]) => actions.updateCharacters(value ?? [])"
    />
    <div class="info-panel-label">
      {{ t('actors' /* i18n: 扮演者 */) }}
    </div>
    <n-select
      multiple
      filterable
      clearable
      :options="state.personOptions"
      :value="state.personIds"
      :loading="state.personBusy"
      @update:value="(value: number[]) => actions.updatePersons(value ?? [])"
    />
    <template v-if="state.resourceType === 'av' && state.personRoles.length">
      <div class="info-panel-label">
        {{ t('personRole' /* i18n: 人物角色 */) }}
      </div>
      <div class="info-panel-roles">
        <div
          v-for="person in state.personRoles"
          :key="`${person.id}:${person.character ?? ''}`"
          class="info-panel-role-row"
        >
          <span class="info-panel-role-name">{{ person.name }}</span>
          <n-input
            size="tiny"
            :default-value="person.character ?? ''"
            :placeholder="t('characterName' /* i18n: 角色名 */)"
            :disabled="state.roleBusy"
            style="width: 108px"
            @change="(value: string) => actions.setCharacter(person.id, value || null)"
          />
          <n-select
            size="tiny"
            clearable
            :value="person.role ?? null"
            :options="roleOptions"
            :disabled="state.roleBusy"
            style="width: 96px"
            @update:value="(value: string | null) => actions.setRole(person.id, value)"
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
import type { InfoPanelDraft, InfoPanelRelationActions, InfoPanelRelationState } from './types'

defineProps<{
  draft: InfoPanelDraft
  state: InfoPanelRelationState
  actions: InfoPanelRelationActions
}>()

const roleOptions = computed(() => [
  { label: t('roleActress' /* i18n: 女优 */), value: 'actress' },
  { label: t('roleDirector' /* i18n: 监督 */), value: 'director' },
  { label: t('roleStudio' /* i18n: 厂牌 */), value: 'studio' },
  { label: t('roleOther' /* i18n: 其他 */), value: 'other' },
])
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
