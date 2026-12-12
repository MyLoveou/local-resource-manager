<template>
  <DetailPlaceholder v-if="!character" :loading="loading" :error="loadError" @retry="load" />
  <div v-else class="character-detail">
    <EntityDetailHeader
      :name="character.name"
      :cover-url="character.coverPath ? resolveLibraryMediaUrl(character.coverPath) : null"
      :work-name="character.workName"
      :aliases="character.aliases"
      :description="character.description"
      :resource-count="character.resourceCount"
      :delete-hint="t('hardcodedBDeleteCharacterKeepsResources' /* i18n: 删除角色不会删除资源。 */)"
      back-to="/characters"
      @edit="editOpen = true"
      @merge="mergeOpen = true"
      @delete="remove"
    />

    <DetailStats :items="stats" />

    <div class="character-detail__bar">
      <n-button-group size="small">
        <n-button :type="layout === 'stream' ? 'primary' : 'default'" @click="layout = 'stream'">
          {{ t('timeline' /* i18n: 时间线 */) }}
        </n-button>
        <n-button :type="layout === 'grid' ? 'primary' : 'default'" @click="layout = 'grid'">
          {{ t('grid' /* i18n: 网格 */) }}
        </n-button>
      </n-button-group>
    </div>

    <div class="character-detail__body">
      <PhotoTimeline
        :key="`${character.id}-${layout}`"
        :character-ids="[character.id]"
        scope="media"
        :layout="layout"
        hide-filters
      />
    </div>

    <section v-if="collections.length" class="character-detail__collections">
      <h3>{{ t('inCollections' /* i18n: 所在合集 */) }}</h3>
      <div class="character-detail__collection-grid">
        <CollectionCard
          v-for="collection in collections"
          :key="collection.id"
          :title="collection.title"
          :member-count="collection.memberCount"
          :previews="collection.previewThumbnails ?? []"
          @open="router.push(`/collections/${collection.id}`)"
        />
      </div>
    </section>

    <CharacterEditorModal v-model:show="editOpen" :character="character" @saved="onSaved" />

    <EntityDetailMergeModal
      v-model:show="mergeOpen"
      v-model:source-id="mergeSourceId"
      :title="t('mergeCharacters' /* i18n: 合并角色 */)"
      :hint="
        t('mergeAnotherCharacterInto' /* i18n: 将另一个角色合并到「 */) +
        character.name +
        t('hardcodedBMergeCharacterSuffix' /* i18n: 」，资源关联和别名会转移，来源角色删除。 */)
      "
      :placeholder="t('selectACharacterToMerge' /* i18n: 选择要合并的角色 */)"
      :options="mergeOptions"
      @confirm="merge"
    />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { useRouter } from 'vue-router'
import { computed } from 'vue'
import { NButton, NButtonGroup } from 'naive-ui'
import CharacterEditorModal from '@/components/CharacterEditorModal/index.vue'
import DetailStats from '@/components/DetailStats/index.vue'
import CollectionCard from '@/components/CollectionCard/index.vue'
import EntityDetailHeader from '@/components/EntityDetailHeader/index.vue'
import DetailPlaceholder from '@/components/DetailPlaceholder/index.vue'
import EntityDetailMergeModal from '@/components/EntityDetailMergeModal/index.vue'
import PhotoTimeline from '@/components/PhotoTimeline/index.vue'
import { useCharacterDetail } from '@/hooks/useCharacterDetail'

const router = useRouter()
const {
  character,
  loading,
  loadError,
  load,
  collections,
  layout,
  editOpen,
  mergeOpen,
  mergeSourceId,
  mergeOptions,
  resolveLibraryMediaUrl,
  onSaved,
  remove,
  merge,
} = useCharacterDetail()

const stats = computed(() => [
  { label: t('works' /* i18n: 作品 */), value: character.value?.workName ? 1 : 0 },
  { label: t('collections' /* i18n: 合集 */), value: collections.value.length },
  { label: t('resources' /* i18n: 项资源 */), value: character.value?.resourceCount ?? 0 },
])
</script>

<style scoped lang="less">
.character-detail {
  height: 100%;
  overflow: auto;
  padding: 20px;
}

.character-detail__bar {
  display: flex;
  justify-content: flex-end;
  padding: 16px 0 8px;
}

.character-detail__body {
  height: min(680px, 72vh);
  min-height: 360px;
}

.character-detail__collections {
  margin-top: 24px;

  h3 {
    margin: 0 0 10px;
    font-size: 14px;
  }
}

.character-detail__collection-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
}
</style>
