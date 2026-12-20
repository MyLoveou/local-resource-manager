<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NProgress, NSpin } from 'naive-ui'
import { t } from '@/i18n'
import { useFollowing, type FollowingItem } from '@/hooks/useFollowing'

const router = useRouter()
const { items, loading, error, load } = useFollowing()

onMounted(load)

function open(item: FollowingItem): void {
  void router.push(`/library/${item.type}/series/${item.resourceId}`)
}
</script>

<template>
  <section class="sm-page following">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('following' /* i18n: 追更提醒 */) }}</h2>
        <p class="sm-page__desc">
          {{ t('followingHint' /* i18n: 已开始观看但还没看完的系列，按最近观看时间排序。 */) }}
        </p>
      </div>
      <n-button size="small" :loading="loading" @click="load">
        {{ t('libraryHealthRefresh' /* i18n: 重新检查 */) }}
      </n-button>
    </header>

    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <n-spin v-else-if="loading && items.length === 0" size="small" />

    <template v-else>
      <div v-if="items.length" class="following__list">
        <button
          v-for="item in items"
          :key="item.resourceId"
          type="button"
          class="sm-panel following__row"
          @click="open(item)"
        >
          <span class="following__main">
            <span class="following__title">{{ item.title }}</span>
            <span class="following__meta">
              {{ t('followingNext' /* i18n: 下一集 {label} */, { label: item.nextLabel || '—' }) }}
              <span v-if="item.remaining > 0">
                ·
                {{ t('followingRemaining' /* i18n: 还差 {count} 集 */, { count: item.remaining }) }}
              </span>
            </span>
          </span>
          <span class="following__progress">
            <n-progress
              type="line"
              :percentage="Math.round((item.watched / Math.max(item.total, 1)) * 100)"
              :show-indicator="false"
              :height="4"
            />
            <span class="following__count">{{ item.watched }} / {{ item.total }}</span>
          </span>
        </button>
      </div>
      <p v-else-if="!loading" class="sm-empty">
        {{ t('followingEmpty' /* i18n: 没有在追的系列 */) }}
      </p>
    </template>
  </section>
</template>

<style scoped>
.following {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.following__list {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}
.following__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-4);
  padding: var(--sm-space-3);
  cursor: pointer;
  text-align: left;
}
.following__row:hover {
  border-color: var(--sm-color-primary);
}
.following__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: var(--sm-space-1);
}
.following__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--sm-font-md);
}
.following__meta {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.following__progress {
  display: flex;
  width: 180px;
  flex: none;
  align-items: center;
  gap: var(--sm-space-2);
}
.following__count {
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
  font-variant-numeric: tabular-nums;
}
</style>
