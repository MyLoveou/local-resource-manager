<template>
  <section v-if="active.length || failed.length" class="home__section">
    <div v-if="active.length" class="home__section-head">
      <h2>{{ t('inProgress' /* i18n: 进行中 */) }} {{ active.length }}</h2>
      <button type="button" class="home__more" @click="load">
        {{ t('refresh' /* i18n: 刷新 */) }}
      </button>
    </div>
    <ul v-if="active.length" class="home-tasks">
      <li v-for="task in active" :key="task.id" class="home-tasks__row">
        <span class="home-tasks__kind">{{ taskKindLabel(task.kind) }}</span>
        <span class="home-tasks__title" :title="task.message || task.title">{{ task.title }}</span>
        <TaskProgress
          class="home-tasks__bar"
          type="line"
          :percentage="task.percent"
          processing
          :show-indicator="false"
          :height="6"
        />
        <span v-if="task.percent != null" class="home-tasks__percent"
          >{{ Math.round(task.percent) }}%</span
        >
        <span v-if="task.cancelRequested">{{
          t('finishingCurrentImport' /* i18n: 正在结束已开始的导入项… */)
        }}</span>
        <n-button
          v-if="task.cancelable"
          size="tiny"
          :disabled="cancellingId === task.id"
          @click="cancel(task.id)"
        >
          {{ t('cancel' /* i18n: 取消 */) }}
        </n-button>
      </li>
    </ul>
    <div v-if="failed.length" class="home__section-head">
      <h2>{{ t('failedTasks' /* i18n: 失败任务 */) }} {{ failed.length }}</h2>
    </div>
    <ul v-if="failed.length" class="home-tasks">
      <li v-for="task in failed" :key="task.id" class="home-tasks__row">
        <span class="home-tasks__kind">{{ taskKindLabel(task.kind) }}</span>
        <span class="home-tasks__title" :title="task.error || task.title">
          {{ task.title }}
        </span>
        <small v-if="task.error">{{ task.error }}</small>
        <n-button
          v-if="task.retryable"
          size="tiny"
          :loading="retryingId === task.id"
          @click="retry(task.id)"
        >
          {{
            task.kind === 'import'
              ? t('resumeImport' /* i18n: 继续导入 */)
              : t('retry' /* i18n: 重试 */)
          }}
        </n-button>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import TaskProgress from '@/components/TaskProgress.vue'
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { NButton } from 'naive-ui'
import { useTaskActivity } from '@/hooks/useTaskActivity'

const { active, failed, load, cancel, retry, cancellingId, retryingId, taskKindLabel } =
  useTaskActivity()
</script>

<style scoped lang="less">
.home-tasks {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.home-tasks__row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--sm-font-sm);
}

.home-tasks__kind {
  flex-shrink: 0;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--sm-color-bg-muted);
}

.home-tasks__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.home-tasks__bar {
  width: 160px;
  flex-shrink: 0;
}

.home-tasks__percent {
  width: 36px;
  text-align: right;
  color: var(--sm-color-text-muted, #6b7280);
}
</style>
