<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()

import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton } from 'naive-ui'
import ResourceBrowser from '@/components/ResourceBrowser/index.vue'
import { useTagDetail } from '@/hooks/useTagVocabulary'

const route = useRoute()
const router = useRouter()

const tagId = computed(() => {
  const value = Number(route.params.id)
  return Number.isInteger(value) && value > 0 ? value : null
})
const { tag, loaded, error, tagIds } = useTagDetail(tagId)
</script>

<template>
  <section class="tag-detail">
    <header class="tag-detail__head">
      <n-button size="small" quaternary @click="router.push('/tags')">
        {{ t('tagBackToList' /* i18n: 返回标签列表 */) }}
      </n-button>
      <h2 class="tag-detail__title">
        {{
          tag
            ? t('tagResourceTitle' /* i18n: 标签：{name} */, { name: tag.name })
            : t('tags' /* i18n: 标签 */)
        }}
      </h2>
    </header>
    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <p v-else-if="loaded && !tag" class="sm-empty">
      {{ t('tagMissing' /* i18n: 标签不存在或已删除 */) }}
    </p>
    <div v-else-if="tag" class="tag-detail__body">
      <ResourceBrowser
        :key="tag.id"
        class="tag-detail__browser"
        :tag-ids-override="tagIds"
        :include-collected-override="true"
        :q-override="''"
        :empty-hint="t('tagNoResources' /* i18n: 这个标签下暂无可浏览的资源 */)"
        hide-controls
      />
    </div>
    <p v-else class="sm-empty">{{ t('loading' /* i18n: 加载中… */) }}</p>
  </section>
</template>

<style scoped lang="less">
.tag-detail {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
  height: 100%;
  min-height: 0;
  padding: var(--sm-space-3) var(--sm-space-5);
  box-sizing: border-box;
}

.tag-detail__head {
  display: flex;
  align-items: center;
  gap: var(--sm-space-3);
  flex: none;
}

.tag-detail__title {
  margin: 0;
  font-size: var(--sm-font-lg);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tag-detail__body {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
}

.tag-detail__browser {
  flex: 1;
  min-height: 0;
}
</style>
