import { t } from '@/i18n'
/**
 * 类型能力目录（与后端 type_profile 字段同名；扩展名去点）。
 */
import type { ResourceType } from './resource'
import type { components } from './api-schema'
import { SourceKind } from './constants'
export type IngestKind = 'file' | 'series' | 'package' | 'directory'
/**
 * 界面展示/分发用的打开方式，不是后端 `type_profile.consume_kind` 的镜像：
 * 后端小说/漫画的领域值是 `embedded`，这里保留 `shell-open` 让信息栏仍提供
 * 「用系统程序打开」入口（路由由 consumeResource.ts 单独处理）。
 */
export type ConsumeKind =
  | 'overlay-image'
  | 'overlay-video'
  | 'overlay-audio'
  | 'overlay-series'
  | 'overlay-model'
  | 'shell-open'
export type StorageKind = 'owned' | 'indexed'
/** 署名角色组：与后端 domain/credits.py 的 ROLE_GROUPS 同键。 */
export type CreditRoleGroup = 'authorship' | 'music' | 'performing'
export const IMAGE_EXTENSIONS = [
  'jpg',
  'jpeg',
  'png',
  'webp',
  'gif',
  'bmp',
  'heic',
  'avif',
  'nef',
  'cr2',
  'cr3',
  'arw',
  'dng',
  'raf',
  'orf',
  'rw2',
  'pef',
  'srw',
] as const
export const VIDEO_EXTENSIONS = ['mp4', 'mkv', 'avi', 'mov', 'webm', 'flv', 'ts', 'm4v'] as const
export const AUDIO_EXTENSIONS = ['mp3', 'flac', 'wav', 'aac', 'ogg', 'm4a', 'wma', 'opus'] as const
export const NOVEL_EXTENSIONS = ['epub', 'pdf', 'txt', 'html', 'htm', 'mobi', 'azw3'] as const
export const GAME_LAUNCH_EXTENSIONS = ['exe', 'bat', 'cmd', 'lnk'] as const
export const MODEL_EXTENSIONS = ['gltf', 'glb', 'obj', 'fbx', 'stl'] as const
export const MODEL_PREVIEW_EXTENSIONS = ['gltf', 'glb', 'obj', 'fbx', 'stl'] as const
export const COMIC_ARCHIVE_EXTENSIONS = [
  'cbz',
  'zip',
  'cbt',
  'tar',
  'cb7',
  '7z',
  'cbr',
  'rar',
] as const
export interface TypeProfile {
  type: ResourceType
  label: string
  emptyHint: string
  routePath: string
  routeIcon: string
  ingestKind: IngestKind
  /** 界面打开方式（见 ConsumeKind 的说明），后端同名字段只作领域契约。 */
  consumeKind: ConsumeKind
  defaultSource: SourceKind
  defaultStorage: StorageKind
  allowedStorage: readonly StorageKind[]
  extensions: readonly string[]
  coverFallback: boolean
  allowsFileSource: boolean
  allowsUserCover: boolean
  /** 该类型支持的署名角色组；作者页类型筛选等入口由它生成。 */
  creditGroups: readonly CreditRoleGroup[]
  /** 旧 resources.author 字段对应的署名角色；空串表示该类型不写旧作者字段。 */
  defaultCreditRole: string
  searchKeys?: readonly string[]
  sortKeys?: readonly ResourceSortKey[]
}
export const TYPE_PROFILES: readonly TypeProfile[] = [
  {
    type: 'image',
    label: t('images' /* i18n: 图片 */),
    emptyHint: t('noImagesYetImportSomeFrom' /* i18n: 暂无图片，请先在顶栏导入 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    searchKeys: ['format'],
    sortKeys: ['width', 'height', 'pixelArea', 'takenAt'],
  },
  {
    type: 'video',
    label: t('videos' /* i18n: 视频 */),
    emptyHint: t('noVideosYetImportSomeFrom' /* i18n: 暂无视频，请先在顶栏导入 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    searchKeys: ['format'],
    sortKeys: ['duration', 'resolution', 'bitrate'],
  },
  {
    type: 'movie',
    label: t('movies' /* i18n: 电影 */),
    emptyHint: t('noMoviesYetImportSomeFrom' /* i18n: 暂无电影，请先在顶栏导入 */),
    routePath: '/movie',
    routeIcon: 'movie-open',
    ingestKind: 'file',
    consumeKind: 'overlay-video',
    defaultSource: SourceKind.FILE,
    defaultStorage: 'owned',
    allowedStorage: ['owned'],
    extensions: VIDEO_EXTENSIONS,
    coverFallback: false,
    allowsFileSource: true,
    allowsUserCover: true,
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    searchKeys: ['format'],
    sortKeys: ['duration', 'resolution', 'bitrate'],
  },
  {
    type: 'anime',
    label: t('anime' /* i18n: 番剧 */),
    emptyHint: t('noAnimeYetImportAFolder' /* i18n: 暂无番剧，请先在顶栏导入文件夹 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    sortKeys: ['episodeCount'],
  },
  {
    type: 'av',
    label: 'AV',
    emptyHint: t('noAvYetImportAFolder' /* i18n: 暂无 AV，请先在顶栏导入文件夹 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    sortKeys: ['episodeCount'],
  },
  {
    type: 'audio',
    label: t('audioMusic' /* i18n: 音乐 */),
    emptyHint: t('noAudioYetImportSomeFrom' /* i18n: 暂无音乐，请先在顶栏导入 */),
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
    creditGroups: ['music', 'performing'],
    defaultCreditRole: 'album_artist',
    searchKeys: ['format'],
    sortKeys: ['duration'],
  },
  {
    type: 'novel',
    label: t('novels' /* i18n: 小说 */),
    emptyHint: t('noNovelsYetImportSomeFrom' /* i18n: 暂无小说，请先在顶栏导入 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
  },
  {
    type: 'game',
    label: t('games' /* i18n: 游戏 */),
    emptyHint: t('noGamesYetImportAFolder' /* i18n: 暂无游戏，请先在顶栏导入文件夹 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    searchKeys: ['path'],
  },
  {
    type: 'model',
    label: t('models' /* i18n: 模型 */),
    emptyHint: t('noModelsYetImportSomeFrom' /* i18n: 暂无模型，请先在顶栏导入 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    searchKeys: ['format'],
  },
  {
    type: 'comic',
    label: t('manga' /* i18n: 漫画 */),
    emptyHint: t('noMangaYetImportAFolder' /* i18n: 暂无漫画，请先在顶栏导入文件夹 */),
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
    creditGroups: ['authorship', 'performing'],
    defaultCreditRole: 'author',
    sortKeys: ['pageCount'],
  },
  {
    type: 'work_directory',
    label: t('workingDirectory' /* i18n: 工作目录 */),
    emptyHint: t('noWorkingDirectoryYetClickAbove' /* i18n: 暂无工作目录，点上方添加本地文件夹 */),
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
    creditGroups: [],
    defaultCreditRole: '',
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
export type ResourceSortKey = components['schemas']['ResourceSortField']
export const SORT_LABELS: Record<ResourceSortKey, string> = {
  createdAt: t('created' /* i18n: 创建时间 */),
  updatedAt: t('updated' /* i18n: 更新时间 */),
  title: t('title' /* i18n: 标题 */),
  rating: t('rating' /* i18n: 评分 */),
  size: t('size' /* i18n: 体积 */),
  width: t('width' /* i18n: 宽度 */),
  height: t('height' /* i18n: 高度 */),
  pixelArea: t('pixelArea' /* i18n: 像素面积 */),
  takenAt: t('dateTaken' /* i18n: 拍摄时间 */),
  duration: t('duration' /* i18n: 时长 */),
  resolution: t('resolution' /* i18n: 分辨率 */),
  bitrate: t('bitrate' /* i18n: 码率 */),
  pageCount: t('pages' /* i18n: 页数 */),
  episodeCount: t('episodes' /* i18n: 集数 */),
}
export function isResourceSortKey(value: unknown): value is ResourceSortKey {
  return typeof value === 'string' && Object.hasOwn(SORT_LABELS, value)
}
export function allowedSortKeys(type?: ResourceType | null): ResourceSortKey[] {
  if (!type) return [...SHARED_SORT_KEYS]
  return [...SHARED_SORT_KEYS, ...(profileFor(type)?.sortKeys ?? [])]
}
