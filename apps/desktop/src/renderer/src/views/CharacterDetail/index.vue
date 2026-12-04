<template>
  <div v-if="character" class="character-detail">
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
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NButtonGroup } from 'naive-ui'
import CharacterEditorModal from '@/components/CharacterEditorModal/index.vue'
import CollectionCard from '@/components/CollectionCard/index.vue'
import EntityDetailHeader from '@/components/EntityDetailHeader/index.vue'
import EntityDetailMergeModal from '@/components/EntityDetailMergeModal/index.vue'
import PhotoTimeline from '@/components/PhotoTimeline/index.vue'
import { notify } from '@/application/notify'
import {
  deleteCharacter,
  getCharacter,
  getCharacterCollections,
  listCharacters,
  mergeCharacter,
  resolveLibraryMediaUrl,
} from '@/infrastructure/http'
import type { Character, Collection } from '@/domain'
const route = useRoute()
const router = useRouter()
const character = ref<Character | null>(null)
const collections = ref<Collection[]>([])
const allCharacters = ref<Character[]>([])
const layout = ref<'stream' | 'grid'>('grid')
const editOpen = ref(false)
const mergeOpen = ref(false)
const mergeSourceId = ref<number | null>(null)
const mergeOptions = computed(() =>
  allCharacters.value
    .filter((item) => item.id !== character.value?.id)
    .map((item) => ({
      label: item.workName ? `${item.name} · ${item.workName}` : item.name,
      value: item.id,
    })),
)
async function load(): Promise<void> {
  const id = Number(route.params.id)
  if (!Number.isFinite(id)) {
    void router.replace('/characters')
    return
  }
  try {
    const [detail, cards, options] = await Promise.all([
      getCharacter(id),
      getCharacterCollections(id),
      listCharacters(),
    ])
    character.value = detail
    collections.value = cards
    allCharacters.value = options
  } catch (error) {
    notify.fromError(error, {
      context: t('loadCharacter' /* i18n: 读取角色 */),
    })
    void router.replace('/characters')
  }
}
function onSaved(next: Character): void {
  character.value = next
  void load()
}
async function remove(): Promise<void> {
  if (!character.value) return
  try {
    await deleteCharacter(character.value.id)
    notify.toast.success(t('characterDeleted' /* i18n: 角色已删除 */))
    void router.push('/characters')
  } catch (error) {
    notify.fromError(error, {
      context: t('deleteCharacter' /* i18n: 删除角色 */),
    })
  }
}
async function merge(): Promise<void> {
  if (!character.value || mergeSourceId.value === null) return
  try {
    const merged = await mergeCharacter(character.value.id, mergeSourceId.value)
    character.value = merged
    mergeOpen.value = false
    mergeSourceId.value = null
    await load()
    notify.toast.success(t('charactersMerged' /* i18n: 角色已合并 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('mergeCharacters' /* i18n: 合并角色 */),
    })
  }
}
watch(
  () => route.params.id,
  () => void load(),
)
onMounted(() => {
  void load()
})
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
