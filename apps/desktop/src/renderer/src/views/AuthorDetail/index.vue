<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NSpin } from 'naive-ui'
import { t } from '@/i18n'
import { profileFor } from '@/domain'
import type { ResourceType } from '@/domain'
import { useAuthorDetail } from '@/hooks/useAuthorDetail'
import type { CreditItem } from '@/hooks/useAuthorDetail'
import { useAuthorProfile } from '@/hooks/useAuthorProfile'
import AuthorProfileModal from '@/components/AuthorProfileModal/index.vue'

const route = useRoute()
const router = useRouter()
const { profile, loading, error, load } = useAuthorDetail()
const { profile: profileData, load: loadProfile } = useAuthorProfile()
const profileOpen = ref(false)

const name = computed(() => {
  const raw = route.params.name
  return typeof raw === 'string' ? decodeURIComponent(raw) : ''
})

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

function goBack(): void {
  void router.push('/authors')
}

async function loadProfileData(value: string): Promise<void> {
  await loadProfile(value)
}

watch(
  name,
  (value) => {
    void load(value)
    void loadProfileData(value)
  },
  { immediate: true },
)
</script>

<template>
  <div class="sm-page author-detail">
    <div class="sm-page__head">
      <div>
        <h2 class="sm-page__title author-detail__name" :title="name">{{ name }}</h2>
        <p class="sm-page__desc">
          {{ t('works' /* i18n: 作品 */) }} ·
          {{ t('authorCount' /* i18n: {count} 条 */, { count: profile?.count ?? 0 }) }}
        </p>
      </div>
      <div class="author-detail__actions">
        <n-button size="small" @click="profileOpen = true">
          {{
            profileData?.bio || profileData?.avatarUrl || profileData?.links.length
              ? t('editProfile' /* i18n: 编辑资料 */)
              : t('addProfile' /* i18n: 添加资料 */)
          }}
        </n-button>
        <n-button quaternary size="small" @click="goBack">{{
          t('back' /* i18n: 上一步 */)
        }}</n-button>
      </div>
    </div>

    <section v-if="profileData" class="sm-panel author-profile">
      <div class="author-profile__head">
        <img
          v-if="profileData.avatarUrl"
          class="author-profile__avatar"
          :src="profileData.avatarUrl"
          alt=""
        />
        <div>
          <strong class="author-profile__title">{{ name }}</strong>
          <p v-if="profileData.bio" class="author-profile__bio">{{ profileData.bio }}</p>
          <p v-else class="sm-hint">
            {{ t('authorProfileEmpty' /* i18n: 还没有作者简介，点「添加资料」补充。 */) }}
          </p>
        </div>
      </div>
      <ul v-if="profileData.links.length" class="author-profile__links">
        <li v-for="link in profileData.links" :key="link">
          <a :href="link" target="_blank" rel="noreferrer">{{ link }}</a>
        </li>
      </ul>
    </section>

    <n-spin :show="loading">
      <div v-if="error" class="sm-empty">{{ error }}</div>
      <div v-else-if="!profile || !profile.groups.length" class="sm-empty">
        {{ t('noResourcesYet' /* i18n: 暂无资源 */) }}
      </div>
      <section v-for="group in profile?.groups ?? []" :key="group.type" class="sm-panel">
        <div class="sm-panel__head">
          <strong class="sm-panel__title">{{ typeLabel(group.type) }}</strong>
          <span class="sm-hint">{{ group.items.length }}</span>
        </div>
        <ul class="author-works">
          <li v-for="item in group.items" :key="item.id">
            <button type="button" class="author-work" @click="openWork(item)">
              <span class="author-work__title">{{
                item.title || t('untitledResource' /* i18n: 未命名资源 */)
              }}</span>
              <span v-if="item.role" class="sm-hint">{{ item.role }}</span>
            </button>
          </li>
        </ul>
      </section>
    </n-spin>

    <AuthorProfileModal
      v-model:show="profileOpen"
      :name="name"
      :bio="profileData?.bio ?? ''"
      :avatar-url="profileData?.avatarUrl ?? ''"
      :links="profileData?.links ?? []"
      @saved="loadProfileData(name)"
    />
  </div>
</template>

<style scoped>
.author-detail__name {
  overflow-wrap: anywhere;
}

.author-detail__actions {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
}

.author-profile__head {
  display: flex;
  gap: var(--sm-space-3);
  align-items: flex-start;
}

.author-profile__avatar {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  object-fit: cover;
  background: var(--sm-color-bg-muted);
}

.author-profile__title {
  font-size: var(--sm-font-md);
}

.author-profile__bio {
  margin: var(--sm-space-1) 0 0;
  color: var(--sm-color-text-muted);
  line-height: var(--sm-line-base);
  white-space: pre-wrap;
}

.author-profile__links {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: var(--sm-space-2) 0 0;
  padding: 0;
  list-style: none;
}

.author-works {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  margin: 0;
  padding: 0;
  list-style: none;
}

.author-work {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-3);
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

.author-work:hover {
  background: var(--sm-color-bg-muted);
}

.author-work__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
