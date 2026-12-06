/**
 * 时间线 / 地图收藏视图（后端 /library/saved-views 契约）
 *
 * 传输类型直接取自 OpenAPI 生成声明；服务端把 filters 内部字段声明为可选/可空
 * （如 image?/video?/tagIds?），但前端消费方始终按完整规则读取（emptyFilters 与
 * 编辑器负责补齐），因此在 domain 层用 Omit + 收窄保留原有的非空形状，不改变
 * 现有导出名与读取方语义。
 */
import type { components } from './api-schema'

type ApiSavedView = components['schemas']['SavedView']
type SavedViewCreate = components['schemas']['SavedViewCreate']

/** 视图范围。取值由 schema 的创建载荷枚举派生：'image' | 'video' | 'media'。 */
export type TimelineScope = SavedViewCreate['scope']

/** 分类规则。服务端 include/exclude 可省略；读取侧按必填消费（编辑器总是写全）。 */
export type CategoryRule = Required<components['schemas']['CategoryRule']>

/** 时间线筛选规则：服务端字段可选，前端始终读取完整规则。 */
export type SavedViewFilters = Omit<
  components['schemas']['SavedViewFilters'],
  'image' | 'video' | 'tagIds' | 'characterIds' | 'personIds'
> & {
  image: CategoryRule
  video: CategoryRule
  tagIds: number[]
  characterIds: number[]
  personIds: number[]
}

/**
 * 已保存视图。
 * - `id`：schema 为 `number | null`，能读到视图时必存在，domain 层收窄为 number。
 * - `kind` / `scope`：schema 在读取模型里是宽 string，用创建载荷枚举收窄，
 *   避免字符串扩散到路由/查询参数。
 */
export type SavedView = Omit<ApiSavedView, 'id' | 'kind' | 'scope' | 'filters'> & {
  id: number
  kind: SavedViewCreate['kind']
  scope: TimelineScope
  filters: SavedViewFilters
}
