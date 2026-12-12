<template>
  <DetailPlaceholder v-if="!person" :loading="loading" :error="loadError" @retry="load" />
  <div v-else class="person-detail">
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

    <DetailStats :items="stats" />

    <section class="sm-panel person-detail__profile">
      <div class="person-detail__profile-head">
        <img
          v-if="profile?.avatarUrl"
          :src="profile.avatarUrl"
          alt=""
          class="person-detail__avatar"
        />
        <div class="person-detail__profile-copy">
          <strong>{{ person.name }}</strong>
          <p v-if="profile?.bio" class="person-detail__bio">{{ profile.bio }}</p>
          <p v-else class="sm-hint">
            {{ t('authorProfileEmpty' /* i18n: 还没有作者简介，点「添加资料」补充。 */) }}
          </p>
          <div v-if="profile?.links.length" class="person-detail__links">
            <a
              v-for="link in profile.links"
              :key="link"
              :href="link"
              target="_blank"
              rel="noreferrer"
            >
              {{ link }}
            </a>
          </div>
        </div>
        <n-button size="small" @click="profileOpen = true">
          {{
            profile?.bio
              ? t('editProfile' /* i18n: 编辑资料 */)
              : t('addProfile' /* i18n: 添加资料 */)
          }}
        </n-button>
      </div>
    </section>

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

    <section class="sm-panel person-detail__works">
      <div class="sm-panel__head">
        <strong class="sm-panel__title">{{ t('works' /* i18n: 作品 */) }}</strong>
        <span class="sm-hint">{{ credits?.count ?? 0 }}</span>
      </div>
      <p v-if="creditsError" class="sm-error-text">{{ creditsError }}</p>
      <p v-else-if="credits && !credits.groups.length" class="sm-empty">
        {{ t('noResourcesYet' /* i18n: 暂无资源 */) }}
      </p>
      <div v-for="group in credits?.groups ?? []" :key="group.type" class="person-detail__group">
        <p class="person-detail__group-title">{{ typeLabel(group.type) }}</p>
        <ul class="person-detail__works-list">
          <li v-for="item in group.items" :key="item.id">
            <button type="button" class="person-detail__work" @click="openWork(item)">
              <span class="person-detail__work-title">{{
                item.title || t('untitledResource' /* i18n: 未命名资源 */)
              }}</span>
              <span v-if="item.role" class="person-detail__role">{{ item.role }}</span>
            </button>
          </li>
        </ul>
      </div>
    </section>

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
    <PersonProfileModal
      v-if="person"
      v-model:show="profileOpen"
      :person-id="person.id"
      @saved="loadProfile(person.id)"
    />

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
import { useRouter } from 'vue-router'
import { computed, ref, watch } from 'vue'
import { NButton } from 'naive-ui'
import EntityDetailHeader from '@/components/EntityDetailHeader/index.vue'
import DetailPlaceholder from '@/components/DetailPlaceholder/index.vue'
import DetailStats from '@/components/DetailStats/index.vue'
import EntityDetailMergeModal from '@/components/EntityDetailMergeModal/index.vue'
import PersonEditorModal from '@/components/PersonEditorModal/index.vue'
import PersonProfileModal from '@/components/PersonProfileModal/index.vue'
import { usePersonProfile } from '@/hooks/usePersonProfile'
import PhotoTimeline from '@/components/PhotoTimeline/index.vue'
import { usePersonDetail } from '@/hooks/usePersonDetail'
import { usePersonCredits } from '@/hooks/usePersonCredits'
import type { CreditItem } from '@/hooks/usePersonCredits'
import { profileFor } from '@/domain'
import type { ResourceType } from '@/domain'

const router = useRouter()
const {
  person,
  loading,
  loadError,
  load,
  characters,
  layout,
  editOpen,
  mergeOpen,
  mergeSourceId,
  mergeOptions,
  resolveLibraryMediaUrl,
  onSaved,
  remove,
  merge,
} = usePersonDetail()
const stats = computed(() => {
  const workNames = new Set(characters.value.map((item) => item.workName).filter(Boolean))
  return [
    { label: t('roles' /* i18n: 角色 */), value: characters.value.length },
    { label: t('works' /* i18n: 作品 */), value: workNames.size },
    { label: t('resources' /* i18n: 项资源 */), value: person.value?.resourceCount ?? 0 },
  ]
})
const { credits, error: creditsError, load: loadCredits } = usePersonCredits()
const { profile, load: loadProfile } = usePersonProfile()
const profileOpen = ref(false)

watch(
  () => person.value?.id,
  (id) => {
    if (id) {
      void loadCredits(id)
      void loadProfile(id)
    }
  },
)

function typeLabel(type: ResourceType): string {
  return profileFor(type)?.label ?? type
}

function openWork(item: CreditItem): void {
  if (item.type === 'anime' || item.type === 'av') {
    void router.push(`/library/${item.type}/series/${item.id}`)
    return
  }
  void router.push({ path: `/library/${item.type}`, query: { focus: String(item.id) } })
}
</script>

<style scoped lang="less">
.person-detail {
  height: 100%;
  overflow: auto;
  padding: 20px;
}

.person-detail__profile {
  margin-top: 14px;
  padding: 12px 14px;
}

.person-detail__profile-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.person-detail__avatar {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  object-fit: cover;
  background: var(--sm-color-bg-muted);
}

.person-detail__profile-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.person-detail__bio {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  line-height: var(--sm-line-base);
  white-space: pre-wrap;
}

.person-detail__links {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: var(--sm-font-xs);
}

.person-detail__links a {
  color: var(--sm-color-primary);
  text-decoration: none;
}

.person-detail__links a:hover {
  text-decoration: underline;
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

.person-detail__works {
  margin-top: 14px;
}

.person-detail__group + .person-detail__group {
  margin-top: var(--sm-space-2);
}

.person-detail__group-title {
  margin: 0 0 var(--sm-space-1);
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}

.person-detail__works-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--sm-space-1);
  margin: 0;
  padding: 0;
  list-style: none;
}

.person-detail__work {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-2);
  width: 100%;
  padding: var(--sm-space-2) var(--sm-space-3);
  border: 0;
  border-radius: var(--sm-radius-control);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.person-detail__work:hover {
  background: var(--sm-color-bg-muted);
}

.person-detail__work-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.person-detail__role {
  flex: none;
  color: var(--sm-color-accent);
  font-size: var(--sm-font-sm);
}

.person-detail__body {
  height: min(680px, 72vh);
  min-height: 360px;
  margin-top: 14px;
}
</style>
