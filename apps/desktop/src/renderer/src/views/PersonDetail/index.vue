<template>
  <div v-if="person" class="person-detail">
    <EntityDetailHeader
      :name="person.name"
      :cover-url="person.coverPath ? resolveLibraryMediaUrl(person.coverPath) : null"
      :aliases="person.aliases"
      :description="person.description"
      :resource-count="person.resourceCount"
      :delete-hint="
        t('hardcodedBDeleteCosplayerKeepsResources' /* i18n: 删除扮演者不会删除资源。 */)
      "
      back-to="/persons"
      @edit="editOpen = true"
      @merge="mergeOpen = true"
      @delete="remove"
    />

    <div v-if="characters.length" class="person-detail__characters">
      <span>{{ t('relatedCharacters' /* i18n: 相关角色： */) }}</span>
      <button
        v-for="character in characters"
        :key="character.id"
        type="button"
        class="person-detail__character"
        @click="router.push(`/characters/${character.id}`)"
      >
        {{ character.name }}
      </button>
    </div>

    <div class="person-detail__body">
      <PhotoTimeline
        :key="`${person.id}-${layout}`"
        :person-ids="[person.id]"
        scope="media"
        :layout="layout"
        hide-filters
      />
    </div>

    <PersonEditorModal v-model:show="editOpen" :person="person" @saved="onSaved" />

    <EntityDetailMergeModal
      v-model:show="mergeOpen"
      v-model:source-id="mergeSourceId"
      :title="t('mergeCosplayer' /* i18n: 合并扮演者 */)"
      :hint="
        t('mergeAnotherCosplayerInto' /* i18n: 将另一个扮演者合并到「 */) +
        person.name +
        t('hardcodedBMergeCosplayerSuffix' /* i18n: 」，资源关联和别名会转移。 */)
      "
      :placeholder="t('selectACosplayerToMerge' /* i18n: 选择要合并的扮演者 */)"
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
import EntityDetailHeader from '@/components/EntityDetailHeader/index.vue'
import EntityDetailMergeModal from '@/components/EntityDetailMergeModal/index.vue'
import PersonEditorModal from '@/components/PersonEditorModal/index.vue'
import PhotoTimeline from '@/components/PhotoTimeline/index.vue'
import { notify } from '@/application/notify'
import {
  deletePerson,
  getPerson,
  getPersonCharacters,
  listPersons,
  mergePerson,
  resolveLibraryMediaUrl,
} from '@/infrastructure/http'
import type { CharacterBrief, Person } from '@/domain'
const route = useRoute()
const router = useRouter()
const person = ref<Person | null>(null)
const characters = ref<CharacterBrief[]>([])
const allPersons = ref<Person[]>([])
const layout = ref<'stream' | 'grid'>('grid')
const editOpen = ref(false)
const mergeOpen = ref(false)
const mergeSourceId = ref<number | null>(null)
const mergeOptions = computed(() =>
  allPersons.value
    .filter((item) => item.id !== person.value?.id)
    .map((item) => ({
      label: item.name,
      value: item.id,
    })),
)
async function load(): Promise<void> {
  const id = Number(route.params.id)
  if (!Number.isFinite(id)) {
    void router.replace('/persons')
    return
  }
  try {
    const [detail, roles, options] = await Promise.all([
      getPerson(id),
      getPersonCharacters(id),
      listPersons(),
    ])
    person.value = detail
    characters.value = roles
    allPersons.value = options
  } catch (error) {
    notify.fromError(error, {
      context: t('loadCosplayers' /* i18n: 读取扮演者 */),
    })
    void router.replace('/persons')
  }
}
function onSaved(next: Person): void {
  person.value = next
  void load()
}
async function remove(): Promise<void> {
  if (!person.value) return
  try {
    await deletePerson(person.value.id)
    notify.toast.success(t('cosplayerDeleted' /* i18n: 扮演者已删除 */))
    void router.push('/persons')
  } catch (error) {
    notify.fromError(error, {
      context: t('deleteCosplayer' /* i18n: 删除扮演者 */),
    })
  }
}
async function merge(): Promise<void> {
  if (!person.value || mergeSourceId.value === null) return
  try {
    person.value = await mergePerson(person.value.id, mergeSourceId.value)
    mergeOpen.value = false
    mergeSourceId.value = null
    await load()
    notify.toast.success(t('cosplayerMerged' /* i18n: 扮演者已合并 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('mergeCosplayer' /* i18n: 合并扮演者 */),
    })
  }
}
watch(
  () => route.params.id,
  () => void load(),
)
onMounted(() => void load())
</script>

<style scoped lang="less">
.person-detail {
  height: 100%;
  overflow: auto;
  padding: 20px;
}

.person-detail__characters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 14px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.person-detail__character {
  padding: 3px 9px;
  border: 1px solid var(--sm-color-border);
  border-radius: 999px;
  background: transparent;
  color: var(--sm-color-text);
  cursor: pointer;
}

.person-detail__body {
  height: min(680px, 72vh);
  min-height: 360px;
  margin-top: 14px;
}
</style>
