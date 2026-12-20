<script setup lang="ts">
/** 阅读样式面板：字号、行距、字体、主题、版心。 */
import { NSelect, NSlider } from 'naive-ui'
import { t } from '@/i18n'

const fontSize = defineModel<number>('fontSize', { required: true })
const lineHeight = defineModel<number>('lineHeight', { required: true })
const fontFamily = defineModel<string>('fontFamily', { required: true })
const themeName = defineModel<string>('themeName', { required: true })
const width = defineModel<string>('width', { required: true })

const fontOptions = [
  { label: t('serif' /* i18n: 宋体 */), value: 'serif' },
  { label: t('sans' /* i18n: 黑体 */), value: 'sans' },
]
const themeOptions = [
  { label: t('themeLight' /* i18n: 浅色 */), value: 'light' },
  { label: t('themeSepia' /* i18n: 护眼 */), value: 'sepia' },
  { label: t('themeDark' /* i18n: 深色 */), value: 'dark' },
]
const widthOptions = [
  { label: t('widthNarrow' /* i18n: 窄版心 */), value: 'narrow' },
  { label: t('widthMedium' /* i18n: 中版心 */), value: 'medium' },
  { label: t('widthWide' /* i18n: 宽版心 */), value: 'wide' },
]
</script>

<template>
  <div class="reader-settings">
    <label>
      <span>{{ t('fontSize' /* i18n: 字号 */) }}</span>
      <n-slider v-model:value="fontSize" :min="14" :max="30" :step="1" />
    </label>
    <label>
      <span>{{ t('lineHeight' /* i18n: 行距 */) }}</span>
      <n-slider v-model:value="lineHeight" :min="1.4" :max="2.4" :step="0.1" />
    </label>
    <label>
      <span>{{ t('fontFamily' /* i18n: 字体 */) }}</span>
      <n-select v-model:value="fontFamily" :options="fontOptions" />
    </label>
    <label>
      <span>{{ t('theme' /* i18n: 主题 */) }}</span>
      <n-select v-model:value="themeName" :options="themeOptions" />
    </label>
    <label>
      <span>{{ t('contentWidth' /* i18n: 版心 */) }}</span>
      <n-select v-model:value="width" :options="widthOptions" />
    </label>
  </div>
</template>

<style scoped>
.reader-settings {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px 18px;
}
.reader-settings label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--sm-font-sm);
}
.reader-settings label span {
  flex: 0 0 56px;
  color: var(--sm-color-text-muted);
}
</style>
