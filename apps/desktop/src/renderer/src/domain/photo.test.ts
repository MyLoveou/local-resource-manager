import assert from 'node:assert/strict'
import { test } from 'node:test'
import { i18n, t } from '../i18n.ts'
import { photoDayMessage } from './photo.ts'

/**
 * 时间线的日期串由 `useTimelineVirtual.dayLabel()` 按当前 locale 生成
 * （`name1Name2Name3`），这里用同一套词条复现，避免把「英文语境 + 中文日期」
 * 这种中英混排固化成期望值。
 */
test('photo timeline day labels render dates and unknown dates in the active locale', () => {
  const cases = {
    'zh-CN': {
      date: '11 月 29 日 · 周六',
      dated: '11 月 29 日 · 周六 · 2 张',
      unknown: '2 张',
    },
    en: { date: '11/29 · Sat', dated: '11/29 · Sat · 2 images', unknown: '2 images' },
  } as const

  for (const [locale, expected] of Object.entries(cases)) {
    i18n.global.locale.value = locale
    const date = t('name1Name2Name3' /* i18n: {name1} 月 {name2} 日 · {name3} */, {
      name1: 11,
      name2: 29,
      name3: t('sat' /* i18n: 周六 */),
    })
    assert.equal(date, expected.date, `${locale} 的日期串应跟随 locale`)

    const dated = photoDayMessage(date, 2)
    assert.equal(t(dated.key, dated.values), expected.dated)

    const unknown = photoDayMessage(null, 2)
    assert.equal(t(unknown.key, unknown.values), expected.unknown)

    if (locale !== 'zh-CN') {
      assert.doesNotMatch(t(dated.key, dated.values), /\p{Script=Han}/u)
      assert.doesNotMatch(t(unknown.key, unknown.values), /\p{Script=Han}/u)
    }
  }
})
