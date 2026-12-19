import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  VISIBILITY_SCHEMA_VERSION,
  defaultVisibilityState,
  migrateVisibilityState,
  migrateVisibilityStorage,
} from './visibility.ts'

test('新默认全部类型可见（导入向导包含 AV/游戏/模型）', () => {
  assert.deepEqual(defaultVisibilityState(), {
    hiddenTypes: [],
    visibilitySchema: VISIBILITY_SCHEMA_VERSION,
  })
})

test('旧默认隐藏的 av/game/model/comic 升级后放开；用户隐藏的其他类型保留', () => {
  assert.deepEqual(migrateVisibilityState({ hiddenTypes: ['av', 'game', 'model'] }).state, {
    hiddenTypes: [],
    visibilitySchema: 2,
  })
  assert.deepEqual(migrateVisibilityState({ hiddenTypes: ['model'] }).state.hiddenTypes, [])
  assert.deepEqual(migrateVisibilityState({ hiddenTypes: ['audio', 'game'] }).state.hiddenTypes, [
    'audio',
  ])
})

test('已迁移或用户显式隐藏的状态不再被自动改写', () => {
  const current = { hiddenTypes: ['av'], visibilitySchema: 2 }
  assert.deepEqual(migrateVisibilityState(current), {
    state: { hiddenTypes: ['av'], visibilitySchema: 2 },
    changed: false,
  })
})

test('持久化 JSON 迁移只改可见性字段并保留其他数据', () => {
  const before = JSON.stringify({ hiddenTypes: ['av', 'game', 'model'], other: 1 })
  const migrated = migrateVisibilityStorage(before)
  assert.equal(migrated.changed, true)
  assert.deepEqual(JSON.parse(migrated.value ?? '{}'), {
    hiddenTypes: [],
    other: 1,
    visibilitySchema: 2,
  })
  assert.equal(migrateVisibilityStorage('not-json').changed, false)
})
