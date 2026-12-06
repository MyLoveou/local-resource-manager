import assert from 'node:assert/strict'
import { test } from 'node:test'
import { i18n, t } from '../i18n.ts'
import { photoDayMessage } from './photo.ts'

test('photo timeline day labels render dates and unknown dates in both catalogues', () => {
  for (const [locale, dated, unknown] of [
    ['zh-CN', '11月29日 · 2 张', '2 张'],
    ['en', '11月29日 · 2 images', '2 images'],
  ] as const) {
    i18n.global.locale.value = locale
    for (const [date, expected] of [
      ['11月29日', dated],
      [null, unknown],
    ] as const) {
      const { key, values } = photoDayMessage(date, 2)
      assert.equal(t(key, values), expected)
    }
  }
})
