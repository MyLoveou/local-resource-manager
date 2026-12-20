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
 * AI 与提示词作为工具域。类型是否可点由能力表的 status 决定；
 * 分区隐藏清单与隐私库解锁态由调用方（App.vue 的 store）注入。
 */
export interface MenuContext {
  hiddenSections?: readonly string[]
  privacyUnlocked?: boolean
}

export function menuFromCapabilities(context: MenuContext = {}): MenuItem[] {
  const hiddenSections = context.hiddenSections ?? []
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
      // 工作目录管理暂不提供（2026-12-20 用户明确移除）；不再生成侧栏入口。
      // 音乐是资源库的一个类型：歌曲(原音频) + 专辑/艺术家/时间线都归在「音乐」子菜单下，
      // 不再作为独立的顶级分组。
      children: TYPE_PROFILES.filter((profile) => profile.type !== 'work_directory')
        .flatMap((profile): MenuItem[] => {
          const disabled =
            capabilityFor(profile.type)?.status === 'planned' ||
            isSectionHidden(`/library/${profile.type}`, hiddenSections)
          if (profile.type === 'audio') {
            return [
              {
                key: 'music-library',
                label: profile.label,
                icon: profile.routeIcon,
                disabled,
                children: [
                  { key: '/library/audio', label: t('audioSongs' /* i18n: 歌曲 */), icon: 'music' },
                  { key: '/audio/albums', label: t('audioAlbums' /* i18n: 专辑 */), icon: 'album' },
                  {
                    key: '/audio/artists',
                    label: t('audioArtists' /* i18n: 艺术家 */),
                    icon: 'account-music',
                  },
                  {
                    key: '/audio/timeline',
                    label: t('audioTimeline' /* i18n: 音频时间线 */),
                    icon: 'timeline-clock-outline',
                  },
                ],
              },
            ]
          }
          return [
            {
              key: `/library/${profile.type}`,
              label:
                capabilityFor(profile.type)?.status === 'ready'
                  ? profile.label
                  : `${profile.label} · ${t('adapting' /* i18n: 适配中 */)}`,
              icon: profile.routeIcon,
              disabled,
            },
          ]
        })
        .concat([
          {
            key: '/bookmarks',
            label: t('webBookmarks' /* i18n: 书签管理 */),
            icon: 'bookmark-outline',
          },
          {
            key: '/prompts',
            label: t('prompts' /* i18n: 提示词 */),
            icon: 'tag-text-outline',
          },
        ]),
    },
    {
      key: 'group-organize',
      label: t('organize' /* i18n: 组织 */),
      type: 'group',
      children: [
        {
          key: '/authors',
          label: t('authors' /* i18n: 作者 */),
          icon: 'account-edit',
        },
        {
          key: '/persons',
          label: t('actors' /* i18n: 扮演者 */),
          icon: 'account-star',
        },
        {
          key: '/collections',
          label: t('collections' /* i18n: 合集 */),
          icon: 'folder-multiple',
        },
        {
          key: '/tags',
          label: t('tags' /* i18n: 标签 */),
          icon: 'tag-multiple-outline',
        },
        {
          key: '/franchises',
          label: t('franchises' /* i18n: 系列 */),
          icon: 'movie-open',
        },
      ],
    },
    {
      key: 'group-tools',
      label: t('tools' /* i18n: 工具 */),
      type: 'group',
      children: [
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
        {
          key: '/ai',
          label: t('aiCenter' /* i18n: AI 中心 */),
          icon: 'robot',
        },
        {
          key: '/following',
          label: t('following' /* i18n: 追更提醒 */),
          icon: 'bell-outline',
        },
        {
          key: '/health',
          label: t('libraryHealth' /* i18n: 库健康 */),
          icon: 'heart-pulse',
        },
      ],
    },
  ]
}
