/**
 * 时间线筛选器的选项：标签、角色、扮演者。
 *
 * 实体加载逻辑与浏览筛选器共用 useEntityOptions；这里沿用旧导出名，模板无需改动。
 */
import { useEntityOptions } from '@/hooks/useEntityOptions'
import type { ResourceType } from '@/domain'

export function useTimelineOptions(type: () => ResourceType) {
  const { tagOptions, characterOptions, personOptions, loadTags, loadPersons, loadCharacters } =
    useEntityOptions(type)

  return {
    tagOptions,
    characterOptions,
    personOptions,
    loadTagOptions: loadTags,
    loadPersons,
    loadCharacters,
  }
}
