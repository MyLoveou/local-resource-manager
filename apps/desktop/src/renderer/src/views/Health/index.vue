<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NSelect, NSpin } from 'naive-ui'
import { t } from '@/i18n'
import { TYPE_PROFILES } from '@/domain'
import { useLibraryHealth } from '@/hooks/useLibraryHealth'

const { loading, error, report, total, checks: rawChecks, typeFilter, load } = useLibraryHealth()

const typeOptions = [
  { label: t('all' /* i18n: 全部 */), value: '' },
  ...TYPE_PROFILES.map((profile) => ({ label: profile.label, value: profile.type })),
]

const labels: Record<string, string> = {
  missingFiles: t('libraryHealthMissingFiles' /* i18n: 文件丢失 */),
  noCover: t('libraryHealthNoCover' /* i18n: 缺封面 */),
  noEpisodes: t('libraryHealthNoEpisodes' /* i18n: 缺集 */),
  unscraped: t('libraryHealthUnscraped' /* i18n: 未刮削 */),
  noCategory: t('libraryHealthNoCategory' /* i18n: 未分类 */),
}

const checks = computed(() =>
  rawChecks.value.map((check) => ({
    ...check,
    label: labels[check.key] ?? check.key,
    empty: check.count === 0,
  })),
)
</script>

<template>
  <section class="sm-page health">
    <header class="sm-page__head">
      <div>
        <h2 class="sm-page__title">{{ t('libraryHealth' /* i18n: 库健康 */) }}</h2>
        <p class="sm-page__desc">
          {{
            t(
              'libraryHealthHint' /* i18n: 只读体检：统计缺文件、缺封面、缺集、未刮削、未分类，不会修改数据。 */,
            )
          }}
        </p>
      </div>
      <div class="sm-actions">
        <n-select
          v-model:value="typeFilter"
          :options="typeOptions"
          size="small"
          class="health__type"
          @update:value="load"
        />
        <n-button size="small" :loading="loading" @click="load">
          {{ t('libraryHealthRefresh' /* i18n: 重新检查 */) }}
        </n-button>
      </div>
    </header>

    <p v-if="error" class="sm-error-text">{{ error }}</p>
    <n-spin v-else-if="loading && !report" size="small" />

    <template v-else-if="report">
      <p class="health__total">
        {{ t('libraryHealthTotal' /* i18n: 共 {count} 条资源 */, { count: total }) }}
      </p>
      <div class="health__grid">
        <article v-for="check in checks" :key="check.key" class="sm-panel health__card">
          <div class="sm-panel__head">
            <strong class="sm-panel__title">{{ check.label }}</strong>
            <span class="health__count" :class="{ 'is-ok': check.empty }">{{ check.count }}</span>
          </div>
          <p v-if="check.empty" class="sm-hint">{{ t('libraryHealthOk' /* i18n: 正常 */) }}</p>
          <ul v-else class="health__samples">
            <li v-for="sample in check.samples" :key="sample.id" class="health__sample">
              <span class="health__sample-title">{{ sample.title }}</span>
              <span class="health__sample-type">{{ sample.type }}</span>
            </li>
          </ul>
        </article>
      </div>
      <p v-if="!checks.some((check) => !check.empty)" class="sm-empty">
        {{ t('libraryHealthEmpty' /* i18n: 没有发现问题 */) }}
      </p>
    </template>
  </section>
</template>

<style scoped>
.health {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-4);
  height: 100%;
  overflow: auto;
}
.health__type {
  width: 140px;
}
.health__total {
  margin: 0;
  color: var(--sm-color-text-muted);
  font-size: var(--sm-font-sm);
}
.health__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: var(--sm-space-3);
}
.health__card {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-2);
}
.health__count {
  color: var(--sm-color-warning);
  font-size: var(--sm-font-lg);
  font-variant-numeric: tabular-nums;
}
.health__count.is-ok {
  color: var(--sm-color-success);
}
.health__samples {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
}
.health__sample {
  display: flex;
  gap: var(--sm-space-2);
  justify-content: space-between;
  font-size: var(--sm-font-sm);
}
.health__sample-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.health__sample-type {
  flex: none;
  color: var(--sm-color-text-muted);
}
</style>
