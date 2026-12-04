<template>
  <header class="entity-detail-head">
    <img v-if="coverUrl" class="entity-detail-head__cover" :src="coverUrl" alt="" />
    <div class="entity-detail-head__identity">
      <h2>{{ name }}</h2>
      <p v-if="workName">{{ t('work' /* i18n: 作品： */) }}{{ workName }}</p>
      <p v-if="aliases.length">{{ t('aliases' /* i18n: 别名： */) }}{{ aliases.join('、') }}</p>
      <p v-if="description" class="entity-detail-head__description">{{ description }}</p>
      <span class="entity-detail-head__count"
        >{{ resourceCount }} {{ t('resources' /* i18n: 项资源 */) }}</span
      >
    </div>
    <div class="entity-detail-head__actions">
      <n-button size="small" @click="emit('edit')">{{ t('edit' /* i18n: 编辑 */) }}</n-button>
      <n-button size="small" @click="emit('merge')">{{ t('merge' /* i18n: 合并 */) }}</n-button>
      <n-popconfirm
        :positive-text="t('delete' /* i18n: 删除 */)"
        :negative-text="t('cancel' /* i18n: 取消 */)"
        @positive-click="emit('delete')"
      >
        <template #trigger>
          <n-button size="small" type="error" ghost>{{ t('delete' /* i18n: 删除 */) }}</n-button>
        </template>
        {{ deleteHint }}
      </n-popconfirm>
      <n-button size="small" @click="router.push(backTo)">{{
        t('back2' /* i18n: 返回 */)
      }}</n-button>
    </div>
  </header>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { NButton, NPopconfirm } from 'naive-ui'
import { useRouter } from 'vue-router'

defineProps<{
  name: string
  coverUrl?: string | null
  workName?: string | null
  aliases: string[]
  description?: string | null
  resourceCount: number
  deleteHint: string
  backTo: string
}>()

const emit = defineEmits<{
  edit: []
  merge: []
  delete: []
}>()

const router = useRouter()
</script>

<style scoped lang="less">
.entity-detail-head {
  display: flex;
  align-items: flex-start;
  gap: 16px;
}

.entity-detail-head__cover {
  width: 112px;
  height: 112px;
  object-fit: cover;
  border-radius: 12px;
  background: var(--sm-color-bg-muted);
}

.entity-detail-head__identity {
  flex: 1;
  min-width: 0;

  h2 {
    margin: 0;
    font-size: 20px;
  }

  p {
    margin: 5px 0 0;
    color: var(--sm-color-text-muted);
    font-size: 12px;
  }
}

.entity-detail-head__description {
  max-width: 760px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.entity-detail-head__count {
  display: inline-block;
  margin-top: 8px;
  color: var(--sm-color-text-muted);
  font-size: 11px;
}

.entity-detail-head__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
