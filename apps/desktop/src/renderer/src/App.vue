<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { NConfigProvider, NMessageProvider } from 'naive-ui'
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
import { routes } from '@/router/route'
import { menuFromRoutes } from '@/domain/menu'
import { isSectionHidden } from '@/domain/visibility'
import { useThemeStore } from '@/application/stores/theme'
import { readNaiveOverrides } from '@/ui/theme/applyTheme'
import { useWatchAutoRefresh } from '@/hooks/useWatchAutoRefresh'

const route = useRoute()
// 通过路由参数匹配是否显示元数据面板
const showInspector = computed(() => !route.path.startsWith('/prompts'))
// 读取菜单项
const menuItems = computed(() => menuFromRoutes(routes, isSectionHidden))
// 获取主题
const theme = useThemeStore()
const themeOverrides = computed(() => {
  // TODO 这里是在做什么
  void theme.revision
  return readNaiveOverrides()
})
// 监视目录自动导入后，轮询检测并刷新资源列表
useWatchAutoRefresh()
</script>

<template>
  <!-- 通过 provider 实现主题切换 -->
  <!-- config 是Naive UI 组件的设置中心，所有组件都会继承它的配置 -->
  <n-config-provider abstract :theme-overrides="themeOverrides">
    <n-message-provider>
      <!-- message 一个全局提示组件 -->
      <AppShell>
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
        <router-view />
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
