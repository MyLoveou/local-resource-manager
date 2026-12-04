import { t } from '@/i18n'
/**
 * 资源类型展示名（首页卡片）。已启用类型走 RESOURCE_TYPE_LABEL。
 */
import { RESOURCE_TYPE_LABEL } from '@/domain/mediaTypes'
export const typeMap: Record<string, string> = {
  ...RESOURCE_TYPE_LABEL,
  audio: t('audio' /* i18n: 音频 */),
  document: t('documents' /* i18n: 文档 */),
  other: t('other' /* i18n: 其他 */),
}
