import { t } from '@/i18n'
export const NextAndPre = {
  video: {
    prev: t('previousEpisode' /* i18n: 上一集 */),
    next: t('nextEpisode' /* i18n: 下一集 */),
  },
  image: {
    prev: t('previous' /* i18n: 上一张 */),
    next: t('next' /* i18n: 下一张 */),
  },
}
export const SYSTEM_SETTING_PATH_MAP = {
  dbPath: t('database' /* i18n: 数据库 */),
  libraryPath: t('library' /* i18n: 资源库 */),
  logDir: t('logs' /* i18n: 日志 */),
  downloadDir: t('downloadStaging' /* i18n: 下载暂存 */),
  backupDir: t('backup' /* i18n: 备份 */),
} as const
