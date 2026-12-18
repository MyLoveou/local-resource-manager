import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  fallbackSettingsTab,
  filterSettingsGroups,
  isSettingsTab,
  restoreSettingsTab,
  type SettingsNavGroup,
  type SettingsTab,
} from './settingsNavigation.ts'

const groups: SettingsNavGroup[] = [
  {
    id: 'library',
    label: '资源与整理',
    items: [
      { id: 'scrape', label: '刮削', desc: '刮削源与匹配', keywords: 'scrape metadata 元数据' },
      { id: 'parse', label: '命名解析', desc: '文件名正则', keywords: 'parse regex 文件名' },
    ],
  },
  {
    id: 'app',
    label: '应用与系统',
    items: [
      { id: 'network', label: '网络', desc: '代理', keywords: 'network proxy 代理' },
      { id: 'update', label: '更新', desc: '版本检查', keywords: 'update version 更新' },
    ],
  },
]

test('only known tabs are restored, otherwise the first tab is used', () => {
  assert.equal(isSettingsTab('scrape'), true)
  assert.equal(isSettingsTab('parse'), true)
  assert.equal(isSettingsTab('update'), true)
  assert.equal(isSettingsTab('assistant'), true)
  assert.equal(isSettingsTab('bogus'), false)
  assert.equal(isSettingsTab(null), false)
  assert.equal(isSettingsTab(undefined), false)
  assert.equal(restoreSettingsTab('network'), 'network')
  assert.equal(restoreSettingsTab('bogus'), 'scrape')
  assert.equal(restoreSettingsTab(null), 'scrape')
})

test('empty keyword keeps every group and item in order', () => {
  const filtered = filterSettingsGroups(groups, '   ')
  assert.deepEqual(
    filtered.map((group) => group.id),
    ['library', 'app'],
  )
  assert.deepEqual(
    filtered.flatMap((group) => group.items.map((item) => item.id)),
    ['scrape', 'parse', 'network', 'update'],
  )
  assert.notEqual(filtered, groups)
})

test('keyword matches label, description or keywords case-insensitively and drops empty groups', () => {
  assert.deepEqual(
    filterSettingsGroups(groups, 'REGEX').flatMap((group) => group.items.map((item) => item.id)),
    ['parse'],
  )
  assert.deepEqual(
    filterSettingsGroups(groups, '代理').flatMap((group) => group.items.map((item) => item.id)),
    ['network'],
  )
  assert.deepEqual(
    filterSettingsGroups(groups, ' 更新 ').map((group) => group.id),
    ['app'],
  )
  assert.equal(filterSettingsGroups(groups, 'no-such-setting').length, 0)
})

test('search falls back to the first visible tab only when the active tab was filtered out', () => {
  const onlyUpdate = filterSettingsGroups(groups, '更新')
  assert.equal(fallbackSettingsTab(onlyUpdate, 'scrape'), 'update')
  assert.equal(fallbackSettingsTab(onlyUpdate, 'update'), null)
  assert.equal(fallbackSettingsTab([], 'scrape'), null)

  const both = filterSettingsGroups(groups, '')
  assert.equal(fallbackSettingsTab(both, 'parse' as SettingsTab), null)
})
