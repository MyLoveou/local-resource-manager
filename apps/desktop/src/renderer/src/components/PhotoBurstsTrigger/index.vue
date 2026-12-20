<template>
  <n-button size="small" @click="open = true">
    {{ t('photoBursts' /* i18n: 连拍堆叠 */) }}
  </n-button>
  <PhotoBurstsPanel v-model:show="open" @open="(id: number) => emit('open', id)" />
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'
import PhotoBurstsPanel from '@/components/PhotoBurstsPanel/index.vue'

const emit = defineEmits<{ open: [id: number] }>()
const { t } = useI18n()
const open = ref(false)
</script>
