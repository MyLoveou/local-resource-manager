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
      title: t('home' /* i18n: 首页 */),
      icon: 'home',
    },
  },
  {
    path: '/library',
    redirect: '/library/image',
    meta: {
      title: t('library' /* i18n: 资源库 */),
      icon: 'folder-multiple',
    },
  },
  {
    path: '/audio/albums',
    name: 'AudioAlbums',
    component: () => import('@/views/AudioAlbums/index.vue'),
    meta: { title: t('audioAlbums' /* i18n: 专辑 */) },
  },
  {
    path: '/audio/albums/:id',
    name: 'AudioAlbumDetail',
    component: () => import('@/views/AudioAlbumDetail/index.vue'),
    meta: { title: t('audioAlbums' /* i18n: 专辑 */), hideMenu: true },
  },
  {
    path: '/audio/artists',
    name: 'AudioArtists',
    component: () => import('@/views/AudioArtists/index.vue'),
    meta: { title: t('audioArtists' /* i18n: 艺术家 */) },
  },
  {
    path: '/audio/artists/:id',
    name: 'AudioArtistDetail',
    component: () => import('@/views/AudioArtistDetail/index.vue'),
    meta: { title: t('audioArtists' /* i18n: 艺术家 */), hideMenu: true },
  },
  {
    path: '/audio/timeline',
    name: 'AudioTimeline',
    component: () => import('@/views/AudioTimeline/index.vue'),
    meta: { title: t('audioTimeline' /* i18n: 音频时间线 */) },
  },
  {
    path: '/library/:type',
    name: 'Library',
    component: libraryWorkspace,
    meta: {
      title: t('library' /* i18n: 资源库 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/day/:date',
    name: 'PhotoDay',
    component: () => import('@/views/PhotoDay/index.vue'),
    meta: {
      title: t('timeline' /* i18n: 时间线 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/characters',
    name: 'TypeCharacters',
    component: () => import('@/views/Characters/index.vue'),
    meta: {
      title: t('characters' /* i18n: 角色 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/characters/:id',
    name: 'TypeCharacterDetail',
    component: () => import('@/views/CharacterDetail/index.vue'),
    meta: {
      title: t('characters' /* i18n: 角色 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/persons',
    name: 'TypePersons',
    component: () => import('@/views/Persons/index.vue'),
    meta: {
      title: t('actors' /* i18n: 扮演者 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/persons/:id',
    name: 'TypePersonDetail',
    component: () => import('@/views/PersonDetail/index.vue'),
    meta: {
      title: t('actors' /* i18n: 扮演者 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/timelines',
    name: 'TypeTimelines',
    component: () => import('@/views/Timelines/index.vue'),
    meta: {
      photoView: 'timeline',
      title: t('timeline' /* i18n: 时间线 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/timelines/:id',
    name: 'TypeTimelineDetail',
    component: () => import('@/views/TimelineDetail/index.vue'),
    meta: {
      photoView: 'timeline',
      title: t('timeline' /* i18n: 时间线 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/maps',
    name: 'TypeMaps',
    component: () => import('@/views/Maps/index.vue'),
    meta: {
      photoView: 'map',
      title: t('map' /* i18n: 地图 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/maps/:id',
    name: 'TypeMapDetail',
    component: () => import('@/views/MapDetail/index.vue'),
    meta: {
      photoView: 'map',
      title: t('map' /* i18n: 地图 */),
      hideMenu: true,
    },
  },
  {
    path: '/library/:type/series/:id',
    name: 'TypeSeriesDetail',
    component: () => import('@/views/SeriesDetail/index.vue'),
    meta: {
      title: t('works' /* i18n: 作品 */),
      hideMenu: true,
    },
  },
  {
    path: '/series/:id',
    name: 'SeriesDetail',
    component: () => import('@/views/SeriesDetail/index.vue'),
    meta: {
      title: t('works' /* i18n: 作品 */),
      hideMenu: true,
    },
  },
  {
    path: '/vault',
    name: 'PrivateVault',
    component: () => import('@/views/Vault/index.vue'),
    meta: { title: t('privateVault' /* i18n: 隐私库 */) },
  },
  {
    path: '/bookmarks',
    name: 'Bookmarks',
    component: () => import('@/views/Bookmarks/index.vue'),
    meta: { title: t('webBookmarks' /* i18n: 书签管理 */) },
  },
  {
    path: '/prompts',
    name: 'Prompts',
    component: () => import('@/views/Prompts/index.vue'),
    meta: {
      title: t('prompts' /* i18n: 提示词 */),
      icon: 'tag-text-outline',
    },
  },
  {
    path: '/authors',
    name: 'Authors',
    component: () => import('@/views/Authors/index.vue'),
    meta: {
      title: t('authors' /* i18n: 作者 */),
      icon: 'account-edit',
      menuGroup: 'organize',
    },
  },
  {
    path: '/authors/:name',
    name: 'AuthorDetail',
    component: () => import('@/views/AuthorDetail/index.vue'),
    meta: { title: t('authors' /* i18n: 作者 */), hideMenu: true },
  },
  {
    path: '/characters',
    name: 'Characters',
    component: () => import('@/views/Characters/index.vue'),
    meta: {
      title: t('characters' /* i18n: 角色 */),
      icon: 'account-group',
    },
  },
  {
    path: '/characters/:id',
    name: 'CharacterDetail',
    component: () => import('@/views/CharacterDetail/index.vue'),
    meta: {
      title: t('characters' /* i18n: 角色 */),
      hideMenu: true,
    },
  },
  {
    path: '/persons',
    name: 'Persons',
    component: () => import('@/views/Persons/index.vue'),
    meta: {
      title: t('actors' /* i18n: 扮演者 */),
      icon: 'account-star',
    },
  },
  {
    path: '/persons/:id',
    name: 'PersonDetail',
    component: () => import('@/views/PersonDetail/index.vue'),
    meta: {
      title: t('actors' /* i18n: 扮演者 */),
      hideMenu: true,
    },
  },
  {
    path: '/ai',
    name: 'AI',
    component: () => import('@/views/AI/index.vue'),
    meta: {
      title: t('aiCenter' /* i18n: AI 中心 */),
      icon: 'robot',
      menuGroup: 'tools',
    },
  },
  {
    path: '/following',
    name: 'Following',
    component: () => import('@/views/Following/index.vue'),
    meta: {
      title: t('following' /* i18n: 追更提醒 */),
      icon: 'bell-outline',
      menuGroup: 'tools',
    },
  },
  {
    path: '/health',
    name: 'Health',
    component: () => import('@/views/Health/index.vue'),
    meta: {
      title: t('libraryHealth' /* i18n: 库健康 */),
      icon: 'heart-pulse',
      menuGroup: 'tools',
    },
  },
  {
    path: '/timelines',
    name: 'Timelines',
    component: () => import('@/views/Timelines/index.vue'),
    meta: {
      title: t('timeline' /* i18n: 时间线 */),
      icon: 'chart-timeline-variant',
    },
  },
  {
    path: '/maps',
    name: 'Maps',
    component: () => import('@/views/Maps/index.vue'),
    meta: {
      title: t('map' /* i18n: 地图 */),
      icon: 'map',
    },
  },
  {
    path: '/maps/:id',
    name: 'MapDetail',
    component: () => import('@/views/MapDetail/index.vue'),
    meta: {
      title: t('map' /* i18n: 地图 */),
      hideMenu: true,
    },
  },
  {
    path: '/timelines/:id',
    name: 'TimelineDetail',
    component: () => import('@/views/TimelineDetail/index.vue'),
    meta: {
      title: t('timeline' /* i18n: 时间线 */),
      hideMenu: true,
    },
  },
  {
    path: '/search',
    name: 'Search',
    component: () => import('@/views/Search/index.vue'),
    meta: {
      title: t('search' /* i18n: 搜索 */),
      hideMenu: true,
    },
  },
  ...legacyTypeRoutes,
  {
    path: '/read/comic/:id',
    name: 'ComicReader',
    component: () => import('@/views/ComicReader/index.vue'),
    meta: {
      title: t('comicReader' /* i18n: 漫画阅读 */),
      hideMenu: true,
    },
  },
  {
    path: '/read/:id',
    name: 'NovelReader',
    component: () => import('@/views/NovelReader/index.vue'),
    meta: {
      title: t('novelReader' /* i18n: 阅读 */),
      hideMenu: true,
    },
  },
  {
    path: '/franchises',
    name: 'Franchises',
    component: () => import('@/views/Franchises/index.vue'),
    meta: {
      title: t('franchises' /* i18n: 系列 */),
      icon: 'movie-open',
    },
  },
  {
    path: '/franchises/:id',
    name: 'FranchiseDetail',
    component: () => import('@/views/FranchiseDetail/index.vue'),
    meta: {
      title: t('franchises' /* i18n: 系列 */),
      hideMenu: true,
    },
  },
  {
    path: '/collections',
    name: 'Collections',
    component: () => import('@/views/Collections/index.vue'),
    meta: {
      title: t('collections' /* i18n: 合集 */),
      icon: 'folder-multiple',
    },
  },
  {
    path: '/collections/:id',
    name: 'CollectionDetail',
    component: () => import('@/views/CollectionDetail/index.vue'),
    meta: {
      title: t('collections' /* i18n: 合集 */),
      hideMenu: true,
    },
  },
  {
    path: '/tags',
    name: 'Tags',
    component: () => import('@/views/Tags/index.vue'),
    meta: {
      title: t('tags' /* i18n: 标签 */),
      icon: 'tag-multiple-outline',
    },
  },
  {
    path: '/tags/:id',
    name: 'TagDetail',
    component: () => import('@/views/TagDetail/index.vue'),
    meta: {
      title: t('tags' /* i18n: 标签 */),
      hideMenu: true,
    },
  },
  {
    path: '/trash',
    name: 'Trash',
    component: () => import('@/views/Trash/index.vue'),
    meta: {
      title: t('trash' /* i18n: 回收站 */),
      icon: 'delete',
    },
  },
]
