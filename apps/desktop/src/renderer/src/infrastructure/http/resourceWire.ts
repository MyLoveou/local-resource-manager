import type { components } from '@/domain/api-schema'
import type { Resource, ResourcePage } from '@/domain/resource'

export type ApiResource = components['schemas']['Resource']
export type ApiResourcePage = components['schemas']['ResourcePage']

function withOptionalId<T extends { id?: number | null }>(row: T) {
  return { ...row, id: row.id ?? undefined }
}

export function resourceFromApi(row: ApiResource): Resource {
  return {
    ...withOptionalId(row),
    categories: row.categories?.map((category) => ({
      ...withOptionalId(category),
      type: category.type ?? undefined,
    })),
    tags: row.tags?.map(withOptionalId),
    files: row.files?.map(withOptionalId),
    todos: row.todos?.map(withOptionalId),
    seasons: row.seasons?.map((season) => ({
      ...withOptionalId(season),
      episodes: season.episodes?.map(withOptionalId),
    })),
    extras: row.extras?.map(withOptionalId),
  }
}

export function resourcePageFromApi(page: ApiResourcePage): ResourcePage {
  return {
    ...page,
    items: page.items.map((item) => ('cardType' in item ? item : resourceFromApi(item))),
  }
}
