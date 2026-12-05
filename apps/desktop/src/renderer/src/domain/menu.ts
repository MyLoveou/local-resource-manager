import { t } from '@/i18n'
import { TYPE_PROFILES } from './libraryTypes'
import { capabilityFor } from './capabilities'
import { isSectionHidden } from './visibility'

/** 左侧导航项；group 只用于分组标题，不可点击。 */
export interface MenuItem {
  key: string
  label: string
  icon?: string
  disabled?: boolean
  type?: 'group'
  children?: MenuItem[]
}

/**
 * 类型优先的侧栏：资源库按类型平铺，跨类型能力只剩合集/搜索/回收站，
 * AI 与提示词作为工具域。类型是否可点由能力表的 status 决定。
 */
export function menuFromCapabilities(): MenuItem[] {
  return [
    {
      key: '/',
      label: t('home' /* i18n: 首页 */),
      icon: 'home',
    },
    {
      key: 'group-library',
      label: t('library' /* i18n: 资源库 */),
      type: 'group',
      children: TYPE_PROFILES.map((profile) => ({
        key: `/library/${profile.type}`,
        label:
          capabilityFor(profile.type)?.status === 'ready'
            ? profile.label
            : `${profile.label} · ${t('adapting' /* i18n: 适配中 */)}`,
        icon: profile.routeIcon,
        disabled:
          capabilityFor(profile.type)?.status === 'planned' ||
          isSectionHidden(`/library/${profile.type}`),
      })),
    },
    {
      key: 'group-organize',
      label: t('organize' /* i18n: 组织 */),
      type: 'group',
      children: [
        {
          key: '/vault',
          label: t('privateVault' /* i18n: 隐私库 */),
          icon: 'lock-outline',
        },
        {
          key: '/bookmarks',
          label: t('webBookmarks' /* i18n: 书签管理 */),
          icon: 'bookmark-outline',
        },
        {
          key: '/collections',
          label: t('collections' /* i18n: 合集 */),
          icon: 'folder-multiple',
        },
        {
          key: '/search',
          label: t('search' /* i18n: 搜索 */),
          icon: 'magnify',
        },
        {
          key: '/trash',
          label: t('trash' /* i18n: 回收站 */),
          icon: 'delete',
        },
      ],
    },
    {
      key: 'group-tools',
      label: t('tools' /* i18n: 工具 */),
      type: 'group',
      children: [
        {
          key: '/ai',
          label: t('aiCenter' /* i18n: AI 中心 */),
          icon: 'robot',
        },
        {
          key: '/prompts',
          label: t('prompts' /* i18n: 提示词 */),
          icon: 'tag-text-outline',
        },
      ],
    },
  ]
}
