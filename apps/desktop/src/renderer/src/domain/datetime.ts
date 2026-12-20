/**
 * 本地化日期/时间格式。
 *
 * `toLocale*String()` 不传 locale 时会用运行环境默认语言，导致界面是 en 但日期仍是
 * 中文格式（或反之）。这里统一读当前 i18n locale，让日期与文案走同一套语言。
 */
import { i18n } from '@/i18n'

export type DateInput = Date | string | number

function toDate(value: DateInput): Date | null {
  const date = value instanceof Date ? value : new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

/** 当前生效的 i18n locale（如 `zh-CN` / `en`）。 */
export function currentLocale(): string {
  return i18n.global.locale.value
}

/** 只到日期。无法解析时原样返回入参。 */
export function formatLocaleDate(value: DateInput): string {
  const date = toDate(value)
  return date ? date.toLocaleDateString(currentLocale()) : String(value)
}

/** 日期 + 时间。无法解析时原样返回入参。 */
export function formatLocaleDateTime(value: DateInput): string {
  const date = toDate(value)
  return date ? date.toLocaleString(currentLocale()) : String(value)
}

/** 只到时间。无法解析时原样返回入参。 */
export function formatLocaleTime(value: DateInput): string {
  const date = toDate(value)
  return date ? date.toLocaleTimeString(currentLocale()) : String(value)
}
