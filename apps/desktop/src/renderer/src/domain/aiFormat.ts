/**
 * AI 检索的纯展示格式化。
 */
import { t } from '@/i18n'

export function scoreLabel(score: number): string {
  return t('7fa9fb9310b83dde', { name1: score.toFixed(2) })
}

export function searchScoreLabel(score: number): string {
  return t('a14c805a36540853', { name1: score.toFixed(2) })
}

export function matchReason(explanation?: { reasons?: string[] } | null): string {
  return explanation?.reasons?.slice(0, 3).join(' · ') ?? ''
}
