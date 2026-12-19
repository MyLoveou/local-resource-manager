/**
 * 资源领域类型（与后端 OpenAPI 契约对齐，camelCase）
 * 后端传输类型通过 OpenAPI 声明接入，UI 保留归一化后的资源模型。
 */

import type { StorageKind } from './libraryTypes'
import type { CharacterBrief } from './character'
import type { PersonBrief } from './person'
import type { CollectionCardData } from './collection'
import type { components, paths } from './api-schema'

/** 资源类型。anime/av 是作品，不是单集。 */
export type ResourceType = components['schemas']['ResourceType']

/** 资源状态：正常 / 回收站（软删）/ 文件丢失 */
export type ResourceStatus = components['schemas']['ResourceStatus']

/**
 * OpenAPI 里 `id` 是 `number | null`；传输层 resourceWire.ts 已用 withOptionalId
 * 把 null 归一成 undefined，因此 domain 模型只暴露 `id?: number`。
 */
type ApiId = { id?: number }

/**
 * 资源（图片/视频）—— 元数据主体。
 *
 * 以 OpenAPI Resource 为底座，仅保留 UI 模型需要的三处差异：
 * - `id` 收窄为可选 number（null 已在传输层归一）；
 * - `storageKind` / `scrapePending` 在 UI 侧可缺省（列表行与测试夹具可只给必需字段）；
 * - `coverUrl` 是展示层注入的已签名 URL，不属于后端载荷。
 * 关联集合改用 domain 层收窄后的类型（服务端为可空/可选）。
 */
export type Resource = Omit<
  components['schemas']['Resource'],
  | 'id'
  | 'storageKind'
  | 'scrapePending'
  | 'characters'
  | 'persons'
  | 'categories'
  | 'tags'
  | 'files'
  | 'todos'
  | 'seasons'
  | 'extras'
> &
  ApiId & {
    storageKind?: StorageKind
    scrapePending?: boolean
    /** 作品封面 URL（已签名）；详情页头部使用 */
    coverUrl?: string | null
    characters?: CharacterBrief[]
    persons?: PersonBrief[]
    tags?: Tag[]
    files?: ResourceFile[]
    todos?: ResourceTodo[]
    /** 独立分类词条，不是资源 type */
    categories?: Category[]
    /** 仅 anime/av 详情：季集树 */
    seasons?: SeriesSeason[]
    extras?: SeriesExtra[]
  }

/** 单集（anime/av 详情）。id 归一 + 封面/字幕标记可缺省。 */
export type SeriesEpisode = Omit<
  components['schemas']['SeriesEpisode'],
  'id' | 'hasCover' | 'hasSubtitles'
> &
  ApiId & {
    /** 每集封面（已签名）；空则回退作品封面 */
    hasCover?: boolean
    /** 是否已挂字幕 */
    hasSubtitles?: boolean
  }

/** 一季。站点条目按季独立，档案/简介/封面都挂在季上。 */
export type SeriesSeason = Omit<
  components['schemas']['SeriesSeason'],
  'id' | 'hasCover' | 'episodes'
> &
  ApiId & {
    hasCover?: boolean
    episodes?: SeriesEpisode[]
  }

/** 作品站点档案（刮削字段）。schema 与手写模型一致，直接复用。 */
export type WorkCatalog = components['schemas']['WorkCatalog']

/** 特典：挂在作品下，不计入正片集数。 */
export type SeriesExtra = Omit<components['schemas']['SeriesExtra'], 'id' | 'hasCover'> &
  ApiId & {
    hasCover?: boolean
  }

/** 资源关联的物理文件（一个资源可含多文件） */
export type ResourceFile = Omit<components['schemas']['ResourceFile'], 'id' | 'role'> &
  ApiId & {
    /** 文件角色（后端默认 primary；UI 读取时容忍缺省） */
    role?: string
  }

/** 资源关联的待办 */
export type ResourceTodo = Omit<components['schemas']['ResourceTodo'], 'id'> & ApiId

/** 分类词条（资源单选）。服务端 type 可为 null，传输层归一为 undefined。 */
export type Category = Omit<
  components['schemas']['Category'],
  'id' | 'type' | 'sort' | 'isSystem'
> &
  ApiId & {
    type?: ResourceType
    sort?: number
    isSystem?: boolean
  }

/** 标签 */
export type Tag = Omit<components['schemas']['Tag'], 'id'> & ApiId

/** 面板/弹窗共用的未保存草稿（点保存才 PATCH） */
export interface MetadataDraft {
  title: string
  description: string
  synopsis: string
  author: string
  ratingStars: number
  categoryIds: number[]
  tagNames: string[]
  tagInput: string
  pendingCoverPath: string | null
  takenAtLocal: string
  /** AV 磁力链接草稿：一行一条，保存时规范化成 extra.magnets 数组。 */
  magnetsText: string
}

/** datetime-local 用到分钟；库内存到秒。 */
export function takenAtToLocalInput(iso: string | null | undefined): string {
  if (!iso) return ''
  const match = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})/.exec(iso)
  return match?.[1] ?? ''
}

export function localInputToTakenAt(local: string): string | null {
  const text = local.trim()
  if (!text) return null
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(text)) return `${text}:00`
  return text
}

/** 资源列表查询 */
export type ResourcePageQuery = NonNullable<
  paths['/library/resources']['get']['parameters']['query']
>

/** 资源列表分页信封 */
export type ResourcePage = Omit<components['schemas']['ResourcePage'], 'items'> & {
  items: (Resource | CollectionCardData)[]
}
