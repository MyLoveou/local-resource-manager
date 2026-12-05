<template>
  <div class="interface-panel">
    <p class="interface-panel__hint">
      {{
        t(
          'interfaceVisibilityHint' /* i18n: 关闭某项后，它的侧栏入口、首页卡片、导入选项与直达链接都会隐藏；已导入的资源不会被删除。 */,
        )
      }}
    </p>
    <ul class="interface-panel__list">
      <li v-for="item in rows" :key="item.type" class="interface-panel__row">
        <div class="interface-panel__text">
          <span class="interface-panel__label">{{ item.label }}</span>
          <span v-if="item.adapting" class="interface-panel__tag">{{
            t('adapting' /* i18n: 适配中 */)
          }}</span>
        </div>
        <n-switch
          :value="sectionVisibility.isTypeVisible(item.type)"
          @update:value="(value: boolean) => sectionVisibility.setTypeVisible(item.type, value)"
        />
      </li>
    </ul>
    <div class="interface-panel__actions">
      <n-button size="small" @click="sectionVisibility.reset()">
        {{ t('restoreDefaultVisibility' /* i18n: 恢复默认（只显示已完成的类型） */) }}
      </n-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NSwitch } from 'naive-ui'
import { useSectionVisibility } from '@/hooks/useSectionVisibility'
import { capabilityFor } from '@/domain/capabilities'

const { t } = useI18n()
const sectionVisibility = useSectionVisibility()
const rows = computed(() =>
  sectionVisibility.typeOptions.map((option) => ({
    ...option,
    adapting: capabilityFor(option.type)?.status !== 'ready',
  })),
)
</script>

<style scoped lang="less">
.interface-panel {
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-3);
}
.interface-panel__hint {
  margin: 0;
  font-size: var(--sm-font-base);
  line-height: var(--sm-line-base);
  color: var(--sm-color-text-muted);
}
.interface-panel__list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--sm-space-1);
}
.interface-panel__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sm-space-3);
  padding: var(--sm-space-2) var(--sm-space-3);
  border-radius: var(--sm-radius-control);
  background: var(--sm-color-bg-muted);
}
.interface-panel__text {
  display: flex;
  align-items: center;
  gap: var(--sm-space-2);
  min-width: 0;
}
.interface-panel__label {
  font-size: var(--sm-font-md);
  color: var(--sm-color-text);
}
.interface-panel__tag {
  font-size: var(--sm-font-xs);
  color: var(--sm-color-text-muted);
}
.interface-panel__actions {
  display: flex;
  justify-content: flex-end;
}
</style>
