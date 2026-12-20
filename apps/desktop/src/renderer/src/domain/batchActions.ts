/**
 * 批量动作的适用性判断（跨类型不静默）。
 *
 * 契约：所有类型都支持标签 / 合集 / 回收站；分类按资源类型独立成树；
 * 工作目录按设计不入隐私库；元数据抓取只对配置了 scrape 能力的类型开放。
 * 以实际选中的资源类型为准，而不是当前路由的 type（Search 等混排页没有 type）。
 */

import { capabilityFor } from './capabilities.ts'
import type { ResourceType } from './resource'

export interface BatchActionAvailability {
  /** 分类按资源类型建树：仅当所选资源同属一个类型时可设分类 */
  categories: boolean
  /** 工作目录按设计不入隐私库 */
  privacy: boolean
  /** 元数据刮削仅对配置了 scrape 能力的类型开放 */
  scrape: boolean
}

/**
 * 类型为空表示未知（例如只拿到部分 item 的跨页全选）：默认保留动作，
 * 由后端逐条结果说明原因，避免误隐藏本来可用的入口。
 */
export function batchActionAvailability(types: readonly ResourceType[]): BatchActionAvailability {
  const selected = [...new Set(types)]
  return {
    categories: selected.length <= 1,
    privacy: !selected.includes('work_directory'),
    scrape:
      selected.length === 0 ||
      selected.some((type) => {
        const scrape = capabilityFor(type)?.scrape
        return scrape !== undefined && 'query' in scrape
      }),
  }
}
