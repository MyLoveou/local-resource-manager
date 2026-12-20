<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NModal, NSelect, NSpin } from 'naive-ui'
import { notify } from '@/application/notify'
import { t } from '@/i18n'
import { TYPE_PROFILES } from '@/domain'
import { useLibraryHealth } from '@/hooks/useLibraryHealth'

const router = useRouter()
const {
  loading,
  error,
  report,
  total,
  checks: rawChecks,
  typeFilter,
  fixing,
  fixingResult,
  issues,
  fix,
  loadIssues,
  reprocess,
  duplicates,
  load,
} = useLibraryHealth()

const issuesOpen = ref(false)
const issuesKey = ref('')
const reprocessing = ref(false)
const duplicatesOpen = ref(false)
const duplicateGroups = ref<{ type: string; key: string; count: number; titles: string[] }[]>([])

async function onReprocess(): Promise<void> {
  if (reprocessing.value) return
  reprocessing.value = true
  try {
    const result = await reprocess(50)
    if (result) {
      notify.toast.success(
        t('healthReprocessDone' /* i18n: 已重探测 {count} 条 */, { count: result.metadata }),
      )
    }
  } finally {
    reprocessing.value = false
  }
}

async function openDuplicates(): Promise<void> {
  duplicateGroups.value = await duplicates()
  duplicatesOpen.value = true
}

function openDuplicateGroup(group: { type: string; titles: string[] }): void {
  duplicatesOpen.value = false
  void router.push({ path: `/library/${group.type}`, query: { q: group.titles[0] } })
}

async function onFix(key: string): Promise<void> {
  const confirmed = await notify.confirm({
    title: t('healthFix' /* i18n: 批量修复 */),
    content: t('healthFixConfirm' /* i18n: 将按当前类型筛选修复这一类问题，是否继续？ */),
  })
  if (!confirmed) return
  const result = await fix(key)
  if (!result) return
  notify.toast.success(t('healthFixedCount' /* i18n: 已修复 {count} 条 */, { count: result.fixed }))
}

async function openIssues(key: string): Promise<void> {
  issuesKey.value = key
  await loadIssues(key)
  issuesOpen.value = true
}

function openIssue(type: string, id: number): void {
  issuesOpen.value = false
  void router.push({ path: `/library/${type}`, query: { focus: String(id) } })
}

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
        <n-button size="small" :loading="reprocessing" @click="onReprocess">
          {{ t('healthReprocess' /* i18n: 修复元数据 */) }}
        </n-button>
        <n-button size="small" quaternary @click="openDuplicates">
          {{ t('healthDuplicates' /* i18n: 重复标题 */) }}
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
          <div v-if="!check.empty" class="sm-actions health__actions">
            <n-button
              size="tiny"
              :loading="fixing === check.key"
              :disabled="Boolean(fixing)"
              @click="onFix(check.key)"
            >
              {{ t('healthFix' /* i18n: 批量修复 */) }}
            </n-button>
            <n-button size="tiny" quaternary @click="openIssues(check.key)">
              {{ t('healthIssues' /* i18n: 查看全部 */) }}
            </n-button>
          </div>
        </article>
      </div>
      <p v-if="!checks.some((check) => !check.empty)" class="sm-empty">
        {{ t('libraryHealthEmpty' /* i18n: 没有发现问题 */) }}
      </p>
    </template>

    <n-modal
      v-model:show="issuesOpen"
      class="sm-dialog--md"
      preset="card"
      :title="t('healthIssues' /* i18n: 查看全部 */)"
    >
      <p v-if="!issues.length" class="sm-hint">
        {{ t('healthNoIssues' /* i18n: 暂无问题条目 */) }}
      </p>
      <ul v-else class="health__issues">
        <li v-for="issue in issues" :key="issue.id">
          <button class="health__issue" type="button" @click="openIssue(issue.type, issue.id)">
            <span>{{ issue.title }}</span>
            <span class="health__sample-type">{{ issue.type }}</span>
          </button>
        </li>
      </ul>
      <p v-if="fixingResult" class="sm-hint">
        {{ t('healthFixedCount' /* i18n: 已修复 {count} 条 */, { count: fixingResult.fixed }) }}
        · {{ fixingResult.skipped }} skipped · {{ fixingResult.failed }} failed
      </p>
    </n-modal>

    <n-modal
      v-model:show="duplicatesOpen"
      class="sm-dialog--md"
      preset="card"
      :title="t('healthDuplicates' /* i18n: 重复标题 */)"
    >
      <p v-if="!duplicateGroups.length" class="sm-hint">
        {{ t('healthNoDuplicates' /* i18n: 没有重复标题 */) }}
      </p>
      <ul v-else class="health__issues">
        <li v-for="group in duplicateGroups" :key="group.type + group.key">
          <button class="health__issue" type="button" @click="openDuplicateGroup(group)">
            <span>{{ group.key }}</span>
            <span class="health__sample-type">{{ group.type }} · {{ group.count }}</span>
          </button>
        </li>
      </ul>
    </n-modal>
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
.health__actions {
  margin-top: auto;
}
.health__issues {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
  max-height: 50vh;
  overflow: auto;
}
.health__issue {
  width: 100%;
  border: 0;
  background: transparent;
  display: flex;
  justify-content: space-between;
  gap: var(--sm-space-2);
  padding: var(--sm-space-1) 0;
  color: inherit;
  cursor: pointer;
  font-size: var(--sm-font-sm);
}
.health__issue:hover {
  color: var(--sm-color-primary);
}
</style>
