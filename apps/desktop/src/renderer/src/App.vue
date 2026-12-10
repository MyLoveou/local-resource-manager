<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NConfigProvider, NMessageProvider, darkTheme } from 'naive-ui'
import MenuBar from '@/ui/layouts/MenuBar/index.vue'
import ToolBar from '@/ui/layouts/ToolBar/index.vue'
import UpdateBanner from '@/components/UpdateBanner/index.vue'
import InfoPanel from '@/ui/layouts/InfoPanel/index.vue'
import AppShell from '@/ui/layouts/AppShell/index.vue'
import ImageViewerOverlay from '@/components/ImageViewerOverlay/index.vue'
import VideoPlayerOverlay from '@/components/VideoPlayerOverlay/index.vue'
import AudioPlayerOverlay from '@/components/AudioPlayerOverlay/index.vue'
import ModelPreviewOverlay from '@/components/ModelPreviewOverlay/index.vue'
import SuggestionBadge from '@/components/SuggestionBadge/index.vue'
import ErrorBoundary from '@/components/ErrorBoundary/index.vue'
import { menuFromCapabilities } from '@/domain/menu'
import { usePrivacyStore } from '@/application/stores/privacy'
import { useSectionVisibilityStore } from '@/application/stores/sectionVisibility'
import { useThemeStore } from '@/application/stores/theme'
import { readNaiveOverrides } from '@/ui/theme/applyTheme'
import { useWatchAutoRefresh } from '@/hooks/useWatchAutoRefresh'

const route = useRoute()
// 独立阅读窗口只渲染阅读器本体，不加载完整工作台
const readerOnly = computed(() => route.path.startsWith('/read/') && route.query.reader === '1')
// 通过路由参数匹配是否显示元数据面板
const showInspector = computed(() => !route.path.startsWith('/prompts'))
const sectionVisibility = useSectionVisibilityStore()
const privacy = usePrivacyStore()
// 读取菜单项（分区隐藏与隐私库解锁态都会改变入口）
const menuItems = computed(() =>
  menuFromCapabilities({
    hiddenSections: sectionVisibility.hiddenSections,
    privacyUnlocked: privacy.unlocked,
  }),
)
// 启动时同步一次隐私库状态：后端重启即回到锁定态
let unbindPrivacyAutoLock: (() => void) | undefined
onMounted(() => {
  void privacy.refresh()
  unbindPrivacyAutoLock = privacy.bindAutoLock()
})
// 解锁态每分钟同步一次：后端空闲超时会自动锁定，界面要跟着回到解锁表单
let privacyTimer: number | undefined
watch(
  () => privacy.unlocked,
  (unlocked) => {
    if (privacyTimer !== undefined) window.clearInterval(privacyTimer)
    if (unlocked) {
      privacyTimer = window.setInterval(() => void privacy.refresh(), 60_000)
    } else {
      privacyTimer = undefined
    }
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  unbindPrivacyAutoLock?.()
  if (privacyTimer !== undefined) window.clearInterval(privacyTimer)
})
// 获取主题
const theme = useThemeStore()
const naiveTheme = computed(() =>
  theme.pack.kind === 'builtin' && theme.pack.builtinId === 'dark' ? darkTheme : null,
)
const themeOverrides = computed(() => {
  void theme.revision
  return readNaiveOverrides()
})
// 监视目录自动导入后，轮询检测并刷新资源列表（纯阅读窗口不需要）
if (!readerOnly.value) useWatchAutoRefresh()
</script>

<template>
  <!-- 通过 provider 实现主题切换 -->
  <!-- config 是Naive UI 组件的设置中心，所有组件都会继承它的配置 -->
  <n-config-provider abstract :theme="naiveTheme" :theme-overrides="themeOverrides">
    <n-message-provider>
      <!-- 独立阅读窗口：只有正文，不挂顶栏/侧栏/元数据面板 -->
      <ErrorBoundary v-if="readerOnly" :reset-key="route.fullPath">
        <router-view />
      </ErrorBoundary>
      <!-- message 一个全局提示组件 -->
      <AppShell v-else>
        <template #top>
          <!-- 顶部工具栏 -->
          <ToolBar />
        </template>
        <template #banner>
          <!-- 软件更新 -->
          <UpdateBanner />
        </template>
        <template #sidebar>
          <!-- 侧边菜单栏 -->
          <MenuBar :items="menuItems" />
        </template>
        <!-- 路由显示 -->
        <ErrorBoundary :reset-key="route.fullPath">
          <router-view />
        </ErrorBoundary>
        <!-- TODO 考虑将这几个覆盖层统一一个入口，而不是都挂载在这里 -->
        <!-- 图片显示覆盖层 -->
        <ImageViewerOverlay />
        <!-- 视频播放覆盖层 -->
        <VideoPlayerOverlay />
        <!-- 音乐播放覆盖层 -->
        <AudioPlayerOverlay />
        <!-- 模块预览覆盖层 -->
        <ModelPreviewOverlay />
        <!-- AI 建议的覆盖层 -->
        <SuggestionBadge />
        <!-- 元数据面板 -->
        <!-- TODO 考虑元数据面板在router里面，而不是在这里 -->
        <template #inspector>
          <InfoPanel v-if="showInspector" />
        </template>
      </AppShell>
    </n-message-provider>
  </n-config-provider>
</template>

<style scoped lang="less"></style>
