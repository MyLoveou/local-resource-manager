<template>
  <div v-if="message" class="resource-browser__hint" role="status" aria-live="polite">
    <p class="resource-browser__hint-text">{{ message }}</p>
    <ul
      v-if="failureDetails.length > 0 || failureGroups.length > 0"
      class="resource-browser__failures"
    >
      <li v-for="item in failureDetails" :key="`detail-${item.id}`">
        {{
          item.title
            ? t('batchFailureWithTitle' /* i18n: 「{title}」：{reason} */, {
                title: item.title,
                reason: batchReason(item.reason),
              })
            : t('batchFailureWithoutTitle' /* i18n: #{id}：{reason} */, {
                id: item.id,
                reason: batchReason(item.reason),
              })
        }}
      </li>
      <template v-if="failureGroups.length > 0">
        <li class="resource-browser__failures-more">
          {{
            t('batchFailureMore' /* i18n: 另有 {count} 项未逐条列出，按原因汇总： */, {
              count: failedOmitted,
            })
          }}
        </li>
        <li v-for="group in failureGroups" :key="`group-${group.reason}`">
          {{
            t('batchFailureGroup' /* i18n: {reason}（{count} 项） */, {
              reason: batchReason(group.reason),
              count: group.count,
            })
          }}
        </li>
      </template>
    </ul>
  </div>
</template>

<script setup lang="ts">
/** 批量结果提示 + 失败明细（ResourceBrowser 的组合子控件，无业务写入）。 */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { BatchFailureDetail, BatchFailureGroup } from '@/domain/batchFailures'

const props = defineProps<{
  message: string
  failureDetails: BatchFailureDetail[]
  failureGroups: BatchFailureGroup[]
}>()
const { t } = useI18n()

const failedOmitted = computed(() =>
  props.failureGroups.reduce((total, group) => total + group.count, 0),
)

/** 后端原因码 → 用户可读原因；未知原因原样展示，避免再次静默。 */
function batchReason(reason: string): string {
  switch (reason) {
    case 'resource not found':
      return t('batchFailureResourceNotFound' /* i18n: 资源不存在（可能已被删除） */)
    case 'resource is not trashed':
      return t('batchFailureResourceNotTrashed' /* i18n: 资源不在回收站中 */)
    case 'empty tags':
      return t('batchFailureEmptyTags' /* i18n: 未提供标签 */)
    case 'empty categories':
      return t('batchFailureEmptyCategories' /* i18n: 未选择分类 */)
    case 'category type mismatch':
      return t('batchFailureCategoryTypeMismatch' /* i18n: 分类与资源类型不匹配 */)
    case 'empty characters':
      return t('batchFailureEmptyCharacters' /* i18n: 未选择角色 */)
    case 'character not found':
      return t('batchFailureCharacterNotFound' /* i18n: 角色不存在 */)
    case 'empty persons':
      return t('batchFailureEmptyPersons' /* i18n: 未选择扮演者 */)
    case 'person not found':
      return t('batchFailurePersonNotFound' /* i18n: 扮演者不存在 */)
    case 'invalid action':
      return t('batchFailureInvalidAction' /* i18n: 不支持的操作 */)
    case 'operation failed':
      return t('batchFailureOperationFailed' /* i18n: 操作失败，请查看后端日志 */)
    default:
      return reason
  }
}
</script>

<style scoped>
.resource-browser__hint {
  margin: var(--sm-space-1) var(--sm-space-2) 0;
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}

.resource-browser__hint-text {
  margin: 0;
}

.resource-browser__failures {
  margin: var(--sm-space-1) 0 0;
  padding-left: var(--sm-space-4);
  color: var(--sm-color-text);
  line-height: 1.5;
}

.resource-browser__failures-more {
  color: var(--sm-color-text-muted);
}
</style>
