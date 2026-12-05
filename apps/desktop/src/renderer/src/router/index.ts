import { createRouter, createWebHashHistory } from 'vue-router'
import { routes } from './route'
import { logger } from '@/infrastructure/logging/logger'
import { useSectionVisibilityStore } from '@/application/stores/sectionVisibility'
import { capabilityFor, savedPhotoViewScope } from '@/domain/capabilities'
const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

// 全局路由守卫：隐藏分区直达时重定向首页，其余仅记录导航
router.beforeEach((to) => {
  if (useSectionVisibilityStore().isPathHidden(to.path)) return { path: '/' }
  const photoView = to.meta.photoView
  const type = to.params.type
  if ((photoView === 'timeline' || photoView === 'map') && !savedPhotoViewScope(type, photoView)) {
    return { path: capabilityFor(type) ? `/library/${type}` : '/' }
  }
  logger.info('[renderer] navigating to', to.fullPath)
})

export default router
