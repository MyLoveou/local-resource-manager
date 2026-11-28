<template>
  <div class="type-browse">
    <ResourceBrowser :key="type" :type="type" :empty-hint="emptyHint" />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import ResourceBrowser from '@/components/ResourceBrowser/index.vue'
import { profileFor, type ResourceType } from '@/domain'
const route = useRoute()
const type = computed(() => route.meta.resourceType as ResourceType)
const emptyHint = computed(() => profileFor(type.value)?.emptyHint ?? t('8bb4ea41310a2999'))
</script>

<style scoped lang="less">
.type-browse {
  height: 100%;
  min-height: 0;
}
</style>
