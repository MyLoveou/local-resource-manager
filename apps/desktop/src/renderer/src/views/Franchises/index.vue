<script setup lang="ts">
import { NButton, NCard, NInput, NSpin } from 'naive-ui'
import { t } from '@/i18n'
import { useFranchiseList } from '@/hooks/useFranchiseList'

const { franchises, newName, loading, busy, submit, remove, open } = useFranchiseList()
</script>

<template>
  <div class="sm-page franchises">
    <div class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('franchises' /* i18n: 系列 */) }}</h2>
        <p class="sm-page__desc">
          {{ t('franchisesHint' /* i18n: 把跨类型的作品按顺序组成一个系列，比如电影三部曲。 */) }}
        </p>
      </div>
      <div class="franchises__create">
        <n-input
          v-model:value="newName"
          size="small"
          :placeholder="t('newFranchiseName' /* i18n: 新系列名称 */)"
          @keydown.enter.prevent="submit"
        />
        <n-button size="small" type="primary" :disabled="!newName.trim() || busy" @click="submit">
          {{ t('new2' /* i18n: 新建 */) }}
        </n-button>
      </div>
    </div>

    <n-spin :show="loading">
      <div v-if="!franchises.length && !loading" class="sm-empty">
        {{ t('noFranchisesYet' /* i18n: 还没有系列。输入名称新建一个，把作品按顺序放进来。 */) }}
      </div>
      <div v-else class="franchises__grid">
        <n-card
          v-for="item in franchises"
          :key="item.id"
          size="small"
          hoverable
          class="franchise-card"
          @click="item.id != null && open(item.id)"
        >
          <div class="franchise-card__body">
            <strong class="franchise-card__title">{{ item.name }}</strong>
            <span class="sm-hint">
              {{ t('franchiseMembers' /* i18n: {count} 部作品 */, { count: item.memberCount }) }}
            </span>
          </div>
          <n-button
            size="tiny"
            quaternary
            type="error"
            class="franchise-card__remove"
            @click.stop="remove(item)"
          >
            {{ t('delete' /* i18n: 删除 */) }}
          </n-button>
        </n-card>
      </div>
    </n-spin>
  </div>
</template>

<style scoped lang="less">
.franchises {
  height: 100%;
  overflow: auto;
  padding: var(--sm-space-3);
}

.franchises__create {
  display: flex;
  gap: var(--sm-space-2);
  align-items: center;
}

.franchises__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--sm-space-3);
}

.franchise-card {
  cursor: pointer;
}

.franchise-card__body {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
}

.franchise-card__title {
  font-size: var(--sm-font-md);
}

.franchise-card__remove {
  margin-top: var(--sm-space-2);
}
</style>
