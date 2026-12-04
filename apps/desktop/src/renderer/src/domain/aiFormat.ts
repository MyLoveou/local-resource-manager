/**
 * AI 检索的纯展示格式化。
 */
import { t } from '@/i18n'

export function scoreLabel(score: number): string {
  return t('similarityName1' /* i18n: 相似度 {name1} */, { name1: score.toFixed(2) })
}

export function searchScoreLabel(score: number): string {
  return t('overallName1' /* i18n: 综合 {name1} */, { name1: score.toFixed(2) })
}

export function matchReason(explanation?: { reasons?: string[] } | null): string {
  return explanation?.reasons?.slice(0, 3).join(' · ') ?? ''
}
