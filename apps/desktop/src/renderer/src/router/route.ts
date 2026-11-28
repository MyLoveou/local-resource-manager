import { t } from '@/i18n'
import type { RouteRecordRaw } from 'vue-router'
import { TYPE_PROFILES } from '@/domain/libraryTypes'
const libraryWorkspace = () => import('@/views/LibraryWorkspace/index.vue')
const legacyTypeRoutes: RouteRecordRaw[] = TYPE_PROFILES.map((profile) => ({
  path: profile.routePath,
  redirect: `/library/${profile.type}`,
  meta: {
    hideMenu: true,
  },
}))
export const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/Home/index.vue'),
    meta: {
      title: t('b0edab65850a4224'),
      icon: 'home',
    },
  },
  {
    path: '/library',
    redirect: '/library/image',
    meta: {
      title: t('a65adfc00cb1e419'),
      icon: 'folder-multiple',
    },
  },
  {
    path: '/library/:type',
    name: 'Library',
    component: libraryWorkspace,
    meta: {
      title: t('a65adfc00cb1e419'),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/day/:date',
    name: 'PhotoDay',
    component: () => import('@/views/PhotoDay/index.vue'),
    meta: {
      title: t('8f7cfd14630b68e7'),
      hideMenu: true,
    },
  },
  {
    path: '/series/:id',
    name: 'SeriesDetail',
    component: () => import('@/views/SeriesDetail/index.vue'),
    meta: {
      title: t('45fcf54cec4af4ba'),
      hideMenu: true,
    },
  },
  {
    path: '/prompts',
    name: 'Prompts',
    component: () => import('@/views/Prompts/index.vue'),
    meta: {
      title: t('8f8cbffa6c0b3613'),
      icon: 'tag-text-outline',
    },
  },
  {
    path: '/characters',
    name: 'Characters',
    component: () => import('@/views/Characters/index.vue'),
    meta: {
      title: t('f20d0caa37bfee65'),
      icon: 'account-group',
    },
  },
  {
    path: '/characters/:id',
    name: 'CharacterDetail',
    component: () => import('@/views/CharacterDetail/index.vue'),
    meta: {
      title: t('f20d0caa37bfee65'),
      hideMenu: true,
    },
  },
  {
    path: '/persons',
    name: 'Persons',
    component: () => import('@/views/Persons/index.vue'),
    meta: {
      title: t('3d32d1a3e6899e5a'),
      icon: 'account-star',
    },
  },
  {
    path: '/persons/:id',
    name: 'PersonDetail',
    component: () => import('@/views/PersonDetail/index.vue'),
    meta: {
      title: t('3d32d1a3e6899e5a'),
      hideMenu: true,
    },
  },
  {
    path: '/ai',
    name: 'AI',
    component: () => import('@/views/AI/index.vue'),
    meta: {
      title: t('a819cb74b49eb492'),
      icon: 'robot',
      menuGroup: 'tools',
    },
  },
  {
    path: '/timelines',
    name: 'Timelines',
    component: () => import('@/views/Timelines/index.vue'),
    meta: {
      title: t('8f7cfd14630b68e7'),
      icon: 'chart-timeline-variant',
    },
  },
  {
    path: '/maps',
    name: 'Maps',
    component: () => import('@/views/Maps/index.vue'),
    meta: {
      title: t('a0aa1ca32ada36d8'),
      icon: 'map',
    },
  },
  {
    path: '/maps/:id',
    name: 'MapDetail',
    component: () => import('@/views/MapDetail/index.vue'),
    meta: {
      title: t('a0aa1ca32ada36d8'),
      hideMenu: true,
    },
  },
  {
    path: '/timelines/:id',
    name: 'TimelineDetail',
    component: () => import('@/views/TimelineDetail/index.vue'),
    meta: {
      title: t('8f7cfd14630b68e7'),
      hideMenu: true,
    },
  },
  {
    path: '/photos',
    redirect: '/timelines/all',
    meta: {
      hideMenu: true,
    },
  },
  {
    path: '/photos/day/:date',
    redirect: (to) => `/library/image/day/${String(to.params.date ?? '')}`,
    meta: {
      hideMenu: true,
    },
  },
  {
    path: '/search',
    name: 'Search',
    component: () => import('@/views/Search/index.vue'),
    meta: {
      title: t('eeadb5464fbb0f5a'),
      hideMenu: true,
    },
  },
  ...legacyTypeRoutes,
  {
    path: '/collections',
    name: 'Collections',
    component: () => import('@/views/Collections/index.vue'),
    meta: {
      title: t('83fa08fa680ad053'),
      icon: 'folder-multiple',
    },
  },
  {
    path: '/collections/:id',
    name: 'CollectionDetail',
    component: () => import('@/views/CollectionDetail/index.vue'),
    meta: {
      title: t('83fa08fa680ad053'),
      hideMenu: true,
    },
  },
  {
    path: '/trash',
    name: 'Trash',
    component: () => import('@/views/Trash/index.vue'),
    meta: {
      title: t('6cce120d360606c8'),
      icon: 'delete',
    },
  },
]
