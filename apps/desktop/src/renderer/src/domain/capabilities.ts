/**
 * 资源类型的界面能力配置。导航、浏览布局、导入选项和资料操作使用同一张表。
 */
import type { ResourceType } from './resource'
import type { TimelineScope } from './savedView'

/** 资源库的十类资源；work_directory 是工作台，不属于资源库。 */
export type LibraryType = Exclude<ResourceType, 'work_directory'>

/** ready=可用；adapting=适配中（菜单可见但不可点）；planned=未开发（不出现）。 */
export type CapabilityStatus = 'ready' | 'adapting' | 'planned'

/** 类型内二级入口。library（资源列表）始终存在，故不列。 */
export type TypeNavKey = 'characters' | 'persons' | 'timeline' | 'map'

/**
 * 资源可挂接的组织对象。当前所有资源类型都支持分类/标签/合集/角色/人物，
 * 这五项由 InfoPanel 与批量操作统一提供；保留字段是为了让后续类型差异显式化。
 */
export type RelationKind = 'category' | 'tag' | 'collection' | 'character' | 'person'

export type PhotoViewScope = Exclude<TimelineScope, 'media'>
type ScrapeCapability = { query: 'video' | 'work' | 'book' } | { unavailableLabel: string }

export interface TypeCapability {
  status: CapabilityStatus
  nav: readonly TypeNavKey[]
  relations: readonly RelationKind[]
  /** 是否提供 AI 能力（当前只有图片有以图搜图）。 */
  ai: boolean
  /** 资源可进入时间线和地图时，对应的媒体查询范围。类型菜单入口由 nav 单独配置。 */
  photoViewScope?: PhotoViewScope
  /** 默认采用通用卡片网格。 */
  browseLayout?: 'justified'
  scrape?: ScrapeCapability
}

export const TYPE_CAPABILITIES: Record<LibraryType, TypeCapability> = {
  image: {
    status: 'ready',
    nav: ['timeline', 'map'],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: true,
    photoViewScope: 'image',
    browseLayout: 'justified',
  },
  video: {
    status: 'ready',
    nav: ['timeline'],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
    photoViewScope: 'video',
    scrape: { query: 'video' },
  },
  movie: {
    status: 'ready',
    nav: [],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
    scrape: { query: 'video' },
  },
  anime: {
    status: 'ready',
    nav: ['characters', 'persons'],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
    scrape: { query: 'work' },
  },
  av: {
    status: 'ready',
    nav: ['persons'],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
    scrape: { query: 'work' },
  },
  audio: {
    status: 'ready',
    nav: [],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
  },
  novel: {
    status: 'ready',
    nav: [],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
    scrape: { query: 'book' },
  },
  comic: {
    status: 'ready',
    nav: [],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
    scrape: { query: 'work' },
  },
  model: {
    status: 'ready',
    nav: [],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
  },
  game: {
    status: 'ready',
    nav: [],
    relations: ['category', 'tag', 'collection', 'character', 'person'],
    ai: false,
    scrape: { query: 'work' },
  },
}

export function capabilityFor(type: unknown): TypeCapability | undefined {
  if (typeof type !== 'string' || !Object.hasOwn(TYPE_CAPABILITIES, type)) return undefined
  return TYPE_CAPABILITIES[type as LibraryType]
}

export function photoViewScopeFor(
  type: unknown,
  entry?: 'timeline' | 'map',
): PhotoViewScope | undefined {
  const capability = capabilityFor(type)
  if (entry && !capability?.nav.includes(entry)) return undefined
  return capability?.photoViewScope
}

export function savedPhotoViewScope(
  type: unknown,
  entry: 'timeline' | 'map',
  savedScope: TimelineScope = 'media',
): TimelineScope | undefined {
  if (type == null || type === '') return savedScope
  const scope = photoViewScopeFor(type, entry)
  return savedScope === 'media' || savedScope === scope ? scope : undefined
}

export function isTypeReady(type: string): boolean {
  return capabilityFor(type)?.status === 'ready'
}
