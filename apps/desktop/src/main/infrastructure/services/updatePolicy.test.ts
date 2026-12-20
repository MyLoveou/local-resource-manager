/**
 * 自动更新来源/签名策略单测（M-4）。
 *
 * 关注点：UPDATE_FEED_URL 不能仅靠一个环境变量就把更新源改到任意 http 地址；
 * app-update.yml 里的 publisherName 必须能被正确识别（没有它 electron-updater 会跳过签名校验）。
 */
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import {
  hasSignedPublisher,
  publisherNamesFromUpdateConfig,
  resolveUpdateFeed,
  updateBlockKind,
} from './updatePolicy.ts'

describe('resolveUpdateFeed', () => {
  it('uses the built-in feed when UPDATE_FEED_URL is unset', () => {
    assert.deepEqual(resolveUpdateFeed({}), { url: null, rejected: null })
    assert.deepEqual(resolveUpdateFeed({ UPDATE_FEED_URL: '   ' }), {
      url: null,
      rejected: null,
    })
  })

  it('rejects a custom feed without the explicit opt-in switch', () => {
    assert.deepEqual(resolveUpdateFeed({ UPDATE_FEED_URL: 'https://mirror.example/updates' }), {
      url: null,
      rejected: 'not-opted-in',
    })
    assert.deepEqual(
      resolveUpdateFeed({
        UPDATE_FEED_URL: 'https://mirror.example/updates',
        UPDATE_FEED_URL_ALLOW_CUSTOM: 'true',
      }),
      { url: null, rejected: 'not-opted-in' },
    )
  })

  it('accepts an opted-in https mirror and normalizes the trailing slash', () => {
    assert.deepEqual(
      resolveUpdateFeed({
        UPDATE_FEED_URL: ' https://mirror.example/updates ',
        UPDATE_FEED_URL_ALLOW_CUSTOM: '1',
      }),
      { url: 'https://mirror.example/updates/', rejected: null },
    )
    assert.deepEqual(
      resolveUpdateFeed({
        UPDATE_FEED_URL: 'https://mirror.example/updates/?channel=stable',
        UPDATE_FEED_URL_ALLOW_CUSTOM: '1',
      }),
      { url: 'https://mirror.example/updates/?channel=stable', rejected: null },
    )
  })

  it('rejects http, non-http schemes, credentials and malformed URLs even with opt-in', () => {
    const optIn = { UPDATE_FEED_URL_ALLOW_CUSTOM: '1' }
    assert.deepEqual(resolveUpdateFeed({ ...optIn, UPDATE_FEED_URL: 'http://127.0.0.1:8000' }), {
      url: null,
      rejected: 'not-https',
    })
    assert.deepEqual(resolveUpdateFeed({ ...optIn, UPDATE_FEED_URL: 'file:///C:/updates' }), {
      url: null,
      rejected: 'not-https',
    })
    assert.deepEqual(
      resolveUpdateFeed({ ...optIn, UPDATE_FEED_URL: 'https://user:pass@mirror.example/' }),
      { url: null, rejected: 'credentials' },
    )
    assert.deepEqual(resolveUpdateFeed({ ...optIn, UPDATE_FEED_URL: 'not a url' }), {
      url: null,
      rejected: 'invalid-url',
    })
  })
})

describe('publisherNamesFromUpdateConfig', () => {
  it('reads the block list emitted by electron-builder', () => {
    const config = [
      'provider: github',
      'owner: MyLoveou',
      'repo: local-resource-manager',
      'publisherName:',
      '  - CN=My Company, O=My Company, C=CN',
      "  - 'CN=Legacy Publisher, O=Legacy, C=CN'",
      'updaterCacheDirName: local-resource-manager-updater',
      '',
    ].join('\n')
    assert.deepEqual(publisherNamesFromUpdateConfig(config), [
      'CN=My Company, O=My Company, C=CN',
      'CN=Legacy Publisher, O=Legacy, C=CN',
    ])
    assert.equal(hasSignedPublisher(config), true)
  })

  it('reads scalar and flow-list values', () => {
    assert.deepEqual(publisherNamesFromUpdateConfig('publisherName: MyLoveou\n'), ['MyLoveou'])
    assert.deepEqual(
      publisherNamesFromUpdateConfig('publisherName: ["CN=A, O=A", CN=B] # comment\n'),
      ['CN=A, O=A', 'CN=B'],
    )
  })

  it('treats missing, null or empty publisherName as unsigned', () => {
    for (const config of [
      'provider: github\nowner: a\nrepo: b\n',
      'publisherName: null\n',
      'publisherName: ~\n',
      'publisherName: ""\n',
      'publisherName:\n  - ""\n',
      '  publisherName: nested-is-not-top-level\n',
    ]) {
      assert.deepEqual(publisherNamesFromUpdateConfig(config), [])
      assert.equal(hasSignedPublisher(config), false)
    }
  })
})

describe('updateBlockKind', () => {
  const builtin = resolveUpdateFeed({})
  it('allows the installed build to auto-update without publisherName (2026-12-19)', () => {
    assert.equal(updateBlockKind(true, builtin), null)
  })
  it('keeps rejecting an explicit but invalid custom feed', () => {
    const rejected = resolveUpdateFeed({ UPDATE_FEED_URL: 'http://mirror.example/updates' })
    assert.equal(updateBlockKind(true, rejected), null)
    assert.equal(updateBlockKind(false, rejected), 'feed-rejected')
  })
  it('keeps portable/dev builds without a feed unsupported', () => {
    assert.equal(updateBlockKind(false, builtin), 'unsupported')
  })
})
