import assert from 'node:assert/strict'
import { test } from 'node:test'
import { filterCommands, type CommandItem } from './filter.ts'

const commands: CommandItem[] = [
  { id: 'nav:home', title: '首页', group: 'navigate', keywords: ['home', 'start'] },
  { id: 'nav:image', title: '图片', group: 'navigate', keywords: ['image', 'photos'] },
  { id: 'action:import', title: '导入', group: 'action', keywords: ['import'] },
  {
    id: 'action:work-directory',
    title: '添加工作目录',
    group: 'action',
    keywords: ['work directory'],
  },
  { id: 'action:settings', title: '设置', group: 'action', keywords: ['settings', 'preferences'] },
  { id: 'theme:dark', title: '切换到暗色主题', group: 'action', keywords: ['dark', 'theme'] },
  { id: 'ai:models', title: '模型管理', group: 'ai', keywords: ['models'] },
]

test('empty or whitespace query returns all commands in original order', () => {
  assert.deepEqual(
    filterCommands(commands, '').map((command) => command.id),
    commands.map((command) => command.id),
  )
  assert.deepEqual(
    filterCommands(commands, '   ').map((command) => command.id),
    commands.map((command) => command.id),
  )
  const result = filterCommands(commands, '')
  assert.notEqual(result, commands)
})

test('matches titles case-insensitively', () => {
  assert.deepEqual(
    filterCommands(commands, 'SETTINGS').map((command) => command.id),
    ['action:settings'],
  )
  assert.deepEqual(
    filterCommands(commands, '  设置  ').map((command) => command.id),
    ['action:settings'],
  )
})

test('matches localized title substrings and keywords', () => {
  assert.deepEqual(
    filterCommands(commands, '主题').map((command) => command.id),
    ['theme:dark'],
  )
  assert.deepEqual(
    filterCommands(commands, 'pref').map((command) => command.id),
    ['action:settings'],
  )
  assert.deepEqual(
    filterCommands(commands, 'models').map((command) => command.id),
    ['ai:models'],
  )
})

test('ignores whitespace inside the query and candidate text', () => {
  const list: CommandItem[] = [
    { id: 'a', title: 'Add Work Directory', group: 'action' },
    { id: 'b', title: 'Work', group: 'action' },
  ]
  assert.deepEqual(
    filterCommands(list, '  work dir ').map((command) => command.id),
    ['a'],
  )
  assert.deepEqual(
    filterCommands(list, 'addwork').map((command) => command.id),
    ['a'],
  )
})

test('keeps the input order instead of sorting by match position', () => {
  const list: CommandItem[] = [
    { id: 'late', title: 'zzz settings', group: 'action' },
    { id: 'early', title: 'settings zzz', group: 'action' },
    { id: 'exact', title: 'settings', group: 'action' },
  ]
  assert.deepEqual(
    filterCommands(list, 'settings').map((command) => command.id),
    ['late', 'early', 'exact'],
  )
})

test('returns an empty list when nothing matches', () => {
  assert.deepEqual(filterCommands(commands, 'no-such-command'), [])
})

test('keeps disabled commands in the result (the UI decides how to present them)', () => {
  const list: CommandItem[] = [
    { id: 'off', title: '设置', group: 'action', disabled: true },
    { id: 'on', title: '设置主题', group: 'action' },
  ]
  assert.deepEqual(
    filterCommands(list, '设置').map((command) => command.id),
    ['off', 'on'],
  )
})
