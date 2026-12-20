import assert from 'node:assert/strict'
import { test } from 'node:test'
import zhCN from '../../locales/zh-CN.ts'
import en from '../../locales/en.ts'
import { i18n, t } from './i18n.ts'

const locales = { 'zh-CN': zhCN, en } as const

/** 整句 key → 该句必须带齐的插值参数。片段 key 的缺失由下一条测试守住。 */
const sentenceParams = {
  mergeCharacterIntoHint: ['name'],
  mergeCosplayerIntoHint: ['name'],
  visionModelHint: ['recommended', 'example1', 'example2'],
  itemCount: ['count'],
} as const

/** M-01 之前用于拼接的半句 / 分隔符 key，改整句后不应再留在词条里。 */
const removedFragmentKeys = [
  'downloadAVisionModelRecommended',
  'chineseVision32GbYou',
  'mergeAnotherCharacterInto',
  'resourceLinksAndAliasesTransferAnd',
  'mergeAnotherCosplayerInto',
  'resourceLinksAndAliasesWillBe',
  'hardcodedAVisionModelHint',
  'hardcodedAListSeparator',
  'hardcodedASentencePeriod',
  'hardcodedBMergeCharacterSuffix',
  'hardcodedBMergeCosplayerSuffix',
  'hardcodedAItemCount',
  'hardcodedCItemCount',
] as const

test('sentence messages carry their own word order, punctuation and placeholders', () => {
  for (const [locale, messages] of Object.entries(locales)) {
    for (const [key, params] of Object.entries(sentenceParams)) {
      const message = messages[key as keyof typeof sentenceParams]
      assert.equal(typeof message, 'string', `${locale}.${key} 必须存在`)
      assert.doesNotMatch(
        message,
        /^[\s，。、；：）」』】》！？,.;:!?)\]}]/u,
        `${locale}.${key} 不能以标点或空格开头的半句出现`,
      )
      assert.doesNotMatch(message, /\s$/u, `${locale}.${key} 不能以空格结尾的半句出现`)
      for (const param of params) {
        assert.ok(message.includes(`{${param}}`), `${locale}.${key} 应含插值参数 {${param}}`)
      }
    }
  }
})

test('sentence messages render the same copy as the former concatenations', () => {
  const expected = {
    'zh-CN': {
      mergeCharacterIntoHint:
        '将另一个角色合并到「冬马和纱」，资源关联和别名会转移，来源角色删除。',
      mergeCosplayerIntoHint: '将另一个扮演者合并到「小岛秀夫」，资源关联和别名会转移。',
      visionModelHint:
        '下载视觉模型。推荐 qwen2.5vl:3b（中文、视觉、约 3.2GB）；也可输入其他 Ollama 视觉模型，例如 qwen2.5vl:7b、llava:7b。',
      itemCount: '3 项',
    },
    en: {
      mergeCharacterIntoHint:
        'Merge another character into "冬马和纱": linked resources and aliases will be transferred, and the source character will be deleted.',
      mergeCosplayerIntoHint:
        'Merge another cosplayer into "小岛秀夫": linked resources and aliases will be transferred.',
      visionModelHint:
        'Download a vision model. Recommended qwen2.5vl:3b (Chinese, visual, approx. 3.2 GB); you can also enter another Ollama vision model, e.g. qwen2.5vl:7b, llava:7b.',
      itemCount: '3 items',
    },
  } as const

  const previousLocale = i18n.global.locale.value
  try {
    for (const [locale, values] of Object.entries(expected)) {
      i18n.global.locale.value = locale
      assert.equal(
        t(
          'mergeCharacterIntoHint' /* i18n: 将另一个角色合并到「{name}」，资源关联和别名会转移，来源角色删除。 */,
          { name: '冬马和纱' },
        ),
        values.mergeCharacterIntoHint,
      )
      assert.equal(
        t(
          'mergeCosplayerIntoHint' /* i18n: 将另一个扮演者合并到「{name}」，资源关联和别名会转移。 */,
          { name: '小岛秀夫' },
        ),
        values.mergeCosplayerIntoHint,
      )
      assert.equal(
        t(
          'visionModelHint' /* i18n: 下载视觉模型。推荐 {recommended}（中文、视觉、约 3.2GB）；也可输入其他 Ollama 视觉模型，例如 {example1}、{example2}。 */,
          {
            recommended: 'qwen2.5vl:3b',
            example1: 'qwen2.5vl:7b',
            example2: 'llava:7b',
          },
        ),
        values.visionModelHint,
      )
      assert.equal(t('itemCount' /* i18n: {count} 项 */, { count: 3 }), values.itemCount)
    }
  } finally {
    i18n.global.locale.value = previousLocale
  }
})

test('fragment keys are removed from both locales', () => {
  for (const [locale, messages] of Object.entries(locales)) {
    for (const key of removedFragmentKeys) {
      assert.equal(Object.hasOwn(messages, key), false, `${locale} 不应再保留片段 key ${key}`)
    }
  }
})
