import { t } from '@/i18n'
/**
 * 资源类型展示名（首页卡片）。已启用类型走 RESOURCE_TYPE_LABEL。
 */
import { RESOURCE_TYPE_LABEL } from '@/domain/mediaTypes'
export const typeMap: Record<string, string> = {
  ...RESOURCE_TYPE_LABEL,
  audio: t('b1ace8d5fb6a30ce'),
  document: t('81164494fe46aad0'),
  other: t('752da29a7adf0406'),
}
