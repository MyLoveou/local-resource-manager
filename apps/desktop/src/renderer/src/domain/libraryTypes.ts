import { t } from '@/i18n'
/**
 * 类型能力目录（与后端 type_profile 字段同名；扩展名去点）。
 */
import type { ResourceType } from './resource'
import { SourceKind } from './constants'
export type IngestKind = 'file' | 'series' | 'package' | 'directory'
export type ConsumeKind =
  | 'overlay-image'
  | 'overlay-video'
  | 'overlay-audio'
  | 'overlay-series'
  | 'overlay-model'
  | 'shell-open'
export type StorageKind = 'owned' | 'indexed'
export const IMAGE_EXTENSIONS = [
  'jpg',
  'jpeg',
  'png',
  'webp',
  'gif',
  'bmp',
  'heic',
  'avif',
] as const
export const VIDEO_EXTENSIONS = ['mp4', 'mkv', 'avi', 'mov', 'webm', 'flv', 'ts', 'm4v'] as const
export const AUDIO_EXTENSIONS = ['mp3', 'flac', 'wav', 'aac', 'ogg', 'm4a', 'wma', 'opus'] as const
export const NOVEL_EXTENSIONS = ['epub', 'pdf', 'txt', 'html', 'htm', 'mobi', 'azw3'] as const
export const GAME_LAUNCH_EXTENSIONS = ['exe', 'bat', 'cmd', 'lnk'] as const
export const MODEL_EXTENSIONS = ['gltf', 'glb', 'obj', 'fbx', 'stl'] as const
export const MODEL_PREVIEW_EXTENSIONS = ['gltf', 'glb'] as const
export const COMIC_ARCHIVE_EXTENSIONS = ['cbz', 'cbr'] as const
export interface TypeProfile {
  type: ResourceType
  label: string
  emptyHint: string
  routePath: string
  routeIcon: string
  ingestKind: IngestKind
  consumeKind: ConsumeKind
  defaultSource: SourceKind
  defaultStorage: StorageKind
  allowedStorage: readonly StorageKind[]
  extensions: readonly string[]
  coverFallback: boolean
  allowsFileSource: boolean
  allowsUserCover: boolean
  searchKeys?: readonly string[]
  sortKeys?: readonly string[]
}
export const TYPE_PROFILES: readonly TypeProfile[] = [
  {
    type: 'image',
    label: t('4b495f516f31bf40'),
    emptyHint: t('c106965d27abe1c2'),
    routePath: '/image',
    routeIcon: 'image',
    ingestKind: 'file',
    consumeKind: 'overlay-image',
    defaultSource: SourceKind.FILE,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: IMAGE_EXTENSIONS,
    coverFallback: true,
    allowsFileSource: true,
    allowsUserCover: false,
    searchKeys: ['format'],
    sortKeys: ['width', 'height', 'pixelArea', 'takenAt'],
  },
  {
    type: 'video',
    label: t('83b0495158a7f9ec'),
    emptyHint: t('e14d82ad427f2e98'),
    routePath: '/video',
    routeIcon: 'video',
    ingestKind: 'file',
    consumeKind: 'overlay-video',
    defaultSource: SourceKind.FILE,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: VIDEO_EXTENSIONS,
    coverFallback: false,
    allowsFileSource: true,
    allowsUserCover: true,
    searchKeys: ['format'],
    sortKeys: ['duration', 'resolution', 'bitrate'],
  },
  {
    type: 'anime',
    label: t('62210526199b942e'),
    emptyHint: t('53f7e230b046398a'),
    routePath: '/anime',
    routeIcon: 'television-classic',
    ingestKind: 'series',
    consumeKind: 'overlay-series',
    defaultSource: SourceKind.DIRECTORY,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: VIDEO_EXTENSIONS,
    coverFallback: true,
    allowsFileSource: false,
    allowsUserCover: true,
    sortKeys: ['episodeCount'],
  },
  {
    type: 'av',
    label: 'AV',
    emptyHint: t('5d6a209cca4933f4'),
    routePath: '/av',
    routeIcon: 'movie-open',
    ingestKind: 'series',
    consumeKind: 'overlay-series',
    defaultSource: SourceKind.DIRECTORY,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: VIDEO_EXTENSIONS,
    coverFallback: true,
    allowsFileSource: false,
    allowsUserCover: true,
    sortKeys: ['episodeCount'],
  },
  {
    type: 'audio',
    label: t('b1ace8d5fb6a30ce'),
    emptyHint: t('c5b3dbd019f1041d'),
    routePath: '/audio',
    routeIcon: 'music',
    ingestKind: 'file',
    consumeKind: 'overlay-audio',
    defaultSource: SourceKind.FILE,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: AUDIO_EXTENSIONS,
    coverFallback: false,
    allowsFileSource: true,
    allowsUserCover: true,
    searchKeys: ['format'],
    sortKeys: ['duration'],
  },
  {
    type: 'novel',
    label: t('67a8379e46f9340e'),
    emptyHint: t('d4e945da3497f56e'),
    routePath: '/novel',
    routeIcon: 'book-open-page-variant',
    ingestKind: 'file',
    consumeKind: 'shell-open',
    defaultSource: SourceKind.FILE,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: NOVEL_EXTENSIONS,
    coverFallback: false,
    allowsFileSource: true,
    allowsUserCover: true,
  },
  {
    type: 'game',
    label: t('73ceb709dc98766b'),
    emptyHint: t('354dd9de69c77638'),
    routePath: '/game',
    routeIcon: 'controller-classic',
    ingestKind: 'package',
    consumeKind: 'shell-open',
    defaultSource: SourceKind.DIRECTORY,
    defaultStorage: 'indexed',
    allowedStorage: ['indexed', 'owned'],
    extensions: GAME_LAUNCH_EXTENSIONS,
    coverFallback: false,
    allowsFileSource: false,
    allowsUserCover: true,
    searchKeys: ['path'],
  },
  {
    type: 'model',
    label: t('0e3cacc08cf655a3'),
    emptyHint: t('15e354ef6988bcf3'),
    routePath: '/model',
    routeIcon: 'cube-outline',
    ingestKind: 'file',
    consumeKind: 'overlay-model',
    defaultSource: SourceKind.FILE,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: MODEL_EXTENSIONS,
    coverFallback: false,
    allowsFileSource: true,
    allowsUserCover: true,
    searchKeys: ['format'],
  },
  {
    type: 'comic',
    label: t('a8000917ec69121a'),
    emptyHint: t('109ac6199c1551c4'),
    routePath: '/comic',
    routeIcon: 'book-open-blank-variant',
    ingestKind: 'package',
    consumeKind: 'shell-open',
    defaultSource: SourceKind.DIRECTORY,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: [...IMAGE_EXTENSIONS, ...COMIC_ARCHIVE_EXTENSIONS],
    coverFallback: true,
    allowsFileSource: true,
    allowsUserCover: true,
    sortKeys: ['pageCount'],
  },
  {
    type: 'work_directory',
    label: t('b90d3dd259e009fe'),
    emptyHint: t('fcdde1feba3efde3'),
    routePath: '/work',
    routeIcon: 'folder-outline',
    ingestKind: 'directory',
    consumeKind: 'shell-open',
    defaultSource: SourceKind.DIRECTORY,
    defaultStorage: 'indexed',
    allowedStorage: ['indexed'],
    extensions: [],
    coverFallback: false,
    allowsFileSource: false,
    allowsUserCover: false,
  },
]
const BY_TYPE = Object.fromEntries(TYPE_PROFILES.map((p) => [p.type, p])) as Record<
  ResourceType,
  TypeProfile
>
export function profileFor(type: ResourceType): TypeProfile | undefined {
  return BY_TYPE[type]
}
export function consumeKindOf(type: ResourceType): ConsumeKind | undefined {
  return BY_TYPE[type]?.consumeKind
}
export const RESOURCE_TYPE_LABEL: Record<ResourceType, string> = Object.fromEntries(
  TYPE_PROFILES.map((p) => [p.type, p.label]),
) as Record<ResourceType, string>
export const DEFAULT_IMPORT_SOURCE_KIND: Record<ResourceType, SourceKind> = Object.fromEntries(
  TYPE_PROFILES.map((p) => [p.type, p.defaultSource]),
) as Record<ResourceType, SourceKind>
export const SHARED_SORT_KEYS = ['createdAt', 'updatedAt', 'title', 'rating', 'size'] as const
export type ResourceSortKey =
  | (typeof SHARED_SORT_KEYS)[number]
  | 'width'
  | 'height'
  | 'pixelArea'
  | 'takenAt'
  | 'duration'
  | 'resolution'
  | 'bitrate'
  | 'pageCount'
  | 'episodeCount'
export const SORT_LABELS: Record<string, string> = {
  createdAt: t('0b446907201e1ae7'),
  updatedAt: t('5610f65b3397ba1f'),
  title: t('0befa149e78b620c'),
  rating: t('120c26acade4d7ef'),
  size: t('9ae418af533fb7b1'),
  width: t('41d0b6e5686c1829'),
  height: t('205cec9849ba71fa'),
  pixelArea: t('8a4b8a63859eded3'),
  takenAt: t('f926694a4a74ff28'),
  duration: t('3ce9c6c7ce544f7b'),
  resolution: t('f203ca98d7172b9d'),
  bitrate: t('e2301e72d123544f'),
  pageCount: t('571ddabb7a42547d'),
  episodeCount: t('d6859adefd300689'),
}
export function allowedSortKeys(type?: ResourceType | null): string[] {
  if (!type) return [...SHARED_SORT_KEYS]
  return [...SHARED_SORT_KEYS, ...(profileFor(type)?.sortKeys ?? [])]
}
