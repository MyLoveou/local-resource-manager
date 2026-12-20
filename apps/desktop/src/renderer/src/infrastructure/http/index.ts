/**
 * HTTP 层统一出口
 * 用法：import { getOverview } from '@/infrastructure/http'
 */
export { default as client } from './client'
export { getOverview } from './overview'
export { getLibraryHealth } from './health'
export type { HealthReport, HealthCheck, HealthSample } from './health'
export { getHome } from './home'
export {
  listCharacters,
  getCharacter,
  createCharacter,
  patchCharacter,
  deleteCharacter,
  mergeCharacter,
  getCharacterCollections,
  listWorks,
} from './characters'
export {
  listPersons,
  getPerson,
  createPerson,
  patchPerson,
  deletePerson,
  mergePerson,
  getPersonCharacters,
  setPersonRole,
} from './persons'
export { getCategoryTree, createCategory, patchCategory, deleteCategory } from './categories'
export {
  listSavedViews,
  getSavedView,
  createSavedView,
  patchSavedView,
  deleteSavedView,
} from './savedViews'
export {
  getDateNotes,
  getDateNote,
  upsertDateNote,
  deleteDateNote,
  getSavedViewNote,
  upsertSavedViewNote,
  deleteSavedViewNote,
  type TimelineNote,
  type TimelineNoteUpsert,
} from './timelineNotes'
export {
  getResources,
  getResource,
  invalidateResourceCache,
  patchResource,
  parseAvResource,
  recognizeAvBatch,
  AV_BATCH_LIMIT,
  postResourceCover,
  postResourceSubtitle,
  postResourceTodo,
  patchResourceTodo,
  deleteResourceTodo,
  deleteResource,
  restoreResource,
  purgeResource,
  batchResources,
} from './resources'
export { seedDemoLibrary } from './seed'
export type { SeedDemoResult } from './seed'
export { createImport, getImportJob } from './imports'
export {
  getGameConfig,
  putGameConfig,
  listGameSaves,
  backupGameSaves,
  launchGame,
  detectGame,
  restoreGameSave,
  deleteGameSave,
  startGameBackupJob,
  startGameRestoreJob,
  listGameBackupJobs,
  cancelGameBackupJob,
  type GameConfig,
  type GameConfigInput,
  type GameLaunch,
  type GameDetection,
  type GameSavePathSuggestion,
  type GameRestoreResult,
  type GameSaveBackup,
  type GameSaveBackupList,
  type GameLaunchResult,
  type GameBackupJob,
  type GameBackupJobList,
  type GameBackupJobState,
  type GameBackupJobKind,
  type GameBackupJobTrigger,
} from './gameSaves'
export {
  getPlaybackProgress,
  putPlaybackProgress,
  clearPlaybackProgress,
  getResumeList,
} from './progress'
export {
  listPdfAnnotations,
  createPdfAnnotation,
  deletePdfAnnotation,
  type PdfAnnotation,
} from './novels'
export {
  getSuggestionGroups,
  getSuggestionSummary,
  applySuggestions,
  rejectSuggestions,
} from './suggestions'
export type {
  SuggestionGroup,
  SuggestionPage,
  SuggestionSummary,
  SuggestionApplyResult,
  SuggestionRejectResult,
} from '@/domain/smartImport'
export type {
  PlaybackProgress,
  PlaybackProgressInput,
  ResumeItem,
  ResumePage,
} from '@/domain/progress'
export { getPhotoTimeline, backfillPhotos, backfillThumbnails, rebuildThumbnail } from './photos'
export { deleteUnusedTag, getTagStats, getTags, invalidateTags } from './vocab'
export type { TagUsage } from './vocab'
export { resolveLibraryMediaUrl, resolveCardImageUrl } from './mediaUrl'
export type {
  ResourcePatch,
  TodoPatch,
  ResourceBatchAction,
  ResourceBatchResult,
} from './resources'
export type { ImportCreate, ImportJob, ImportJobCreated, ImportSourceKind } from './imports'
export {
  getSettings,
  patchScrapeSettings,
  backupLibrary,
  prepareRestore,
  patchNetworkSettings,
  exportSettings,
  importSettings,
} from './settings'
export {
  getPrivacyState,
  setPrivacyPassword,
  unlockPrivacy,
  lockPrivacy,
  type PrivacyState,
} from './privacy'
export {
  createScrapeJob,
  getScrapeJob,
  listScrapeCandidates,
  previewScrapeCandidate,
  fetchScrapeImage,
  selectScrapeCandidate,
  getLatestScrapeJob,
} from './scrape'
export {
  getAIStatus,
  getAIPerformance,
  updateAIPerformance,
  installAIModel,
  installAnimeTagger,
  buildAIIndex,
  getAIJob,
  searchAI,
  sendAIFeedback,
  removeAIFeedback,
  getAISimilar,
  searchAISimilarFile,
  searchAIFusion,
  scanAIDuplicates,
  analyzeAIImages,
  clearAIJobs,
  getAIJobs,
  getAISuggestions,
  getVLMRuntime,
  selectOllamaBinary,
  startOllamaRuntime,
  selectVLMModel,
  pullVLMModel,
  type AIModelInfo,
  type AIStatus,
  type AIDeviceInfo,
  type AIPerformance,
  type AIJob,
  type AIVLMModelInfo,
  type AIVLMRuntime,
  type AISuggestionItem,
  type AIEntitySuggestion,
  type AISearchResult,
  type AISimilarResult,
  type AIDuplicateScanItem,
  type AIDuplicateScanResult,
  type AIQueryInsight,
  type AIMatchExplanation,
  type AIFusionResult,
  type AIFusionOptions,
} from './ai'

export { previewImport } from './imports'
export type { ImportPreview, PreviewEpisode, PreviewSeason, PreviewExtra } from './imports'
