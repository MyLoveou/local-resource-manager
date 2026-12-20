import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'

import {
  LAUNCH_FILE_EXTENSIONS,
  MAX_SAVE_PATHS,
  fileNameFromPath,
  mergeSavePaths,
  missingSaveSuggestions,
  parseManualPaths,
} from './gamePaths.ts'

test('mergeSavePaths keeps order, dedupes exactly and appends new paths', () => {
  const result = mergeSavePaths(['C:\\A', 'C:\\B'], ['C:\\B', 'C:\\C', ' C:\\A ', 'C:\\C'])
  assert.deepEqual(result.list, ['C:\\A', 'C:\\B', 'C:\\C'])
  assert.equal(result.added, 1)
  assert.equal(result.skipped, 3)
  assert.equal(result.duplicates, 3)
  assert.equal(result.overflow, 0)
})

test('mergeSavePaths does not normalize case or trailing separators', () => {
  const result = mergeSavePaths(['C:\\Games\\Save'], ['c:\\games\\save', 'C:\\Games\\Save\\'])
  assert.deepEqual(result.list, ['C:\\Games\\Save', 'c:\\games\\save', 'C:\\Games\\Save\\'])
  assert.equal(result.added, 2)
  assert.equal(result.skipped, 0)
})

test('mergeSavePaths caps the list at MAX_SAVE_PATHS and counts overflow', () => {
  const existing = Array.from({ length: MAX_SAVE_PATHS - 1 }, (_, index) => `C:\\save-${index}`)
  const result = mergeSavePaths(existing, ['C:\\save-9', 'C:\\save-10', 'C:\\save-11'])
  assert.equal(MAX_SAVE_PATHS, 10)
  assert.equal(result.list.length, MAX_SAVE_PATHS)
  assert.deepEqual(result.list, [...existing, 'C:\\save-9'])
  assert.equal(result.added, 1)
  assert.equal(result.skipped, 2)
  assert.equal(result.overflow, 2)
  assert.equal(result.duplicates, 0)
})

test('mergeSavePaths dedupes and caps existing data and honours a custom max', () => {
  const result = mergeSavePaths(['A', 'A', 'B', 'C'], ['D', 'B'], 3)
  assert.deepEqual(result.list, ['A', 'B', 'C'])
  assert.equal(result.added, 0)
  assert.equal(result.skipped, 2)
  assert.equal(result.overflow, 1)
  assert.equal(result.duplicates, 1)
})

test('mergeSavePaths trims new paths and ignores blank additions', () => {
  const result = mergeSavePaths([], ['  C:\\A  ', '', '   ', 'C:\\B'])
  assert.deepEqual(result.list, ['C:\\A', 'C:\\B'])
  assert.equal(result.added, 2)
  assert.equal(result.skipped, 2)
  assert.equal(result.duplicates, 2)
  assert.equal(result.overflow, 0)
})

test('mergeSavePaths handles empty lists and max = 0', () => {
  assert.deepEqual(mergeSavePaths([], []), {
    list: [],
    added: 0,
    skipped: 0,
    duplicates: 0,
    overflow: 0,
  })
  const none = mergeSavePaths(['A'], ['A', 'B'], 0)
  assert.deepEqual(none.list, [])
  assert.equal(none.added, 0)
  assert.equal(none.skipped, 2)
  assert.equal(none.duplicates, 1)
  assert.equal(none.overflow, 1)
})

test('missingSaveSuggestions hides added paths, dedupes and keeps metadata', () => {
  const existing = ['C:\\A']
  const suggestions = [
    { path: 'C:\\A', exists: true, label: 'A' },
    { path: 'C:\\B', exists: true, label: 'B' },
    { path: ' C:\\B ', exists: false, label: 'B duplicate' },
    { path: 'C:\\C', exists: false, label: 'C' },
    { path: '   ', exists: false, label: 'blank' },
  ]
  const missing = missingSaveSuggestions(existing, suggestions)
  assert.deepEqual(missing, [
    { path: 'C:\\B', exists: true, label: 'B' },
    { path: 'C:\\C', exists: false, label: 'C' },
  ])
  assert.deepEqual(existing, ['C:\\A'])
  assert.deepEqual(missingSaveSuggestions([], []), [])
})

test('parseManualPaths splits lines, trims, drops blanks and keeps order', () => {
  assert.deepEqual(parseManualPaths('  C:\\A  \r\n\r\n C:\\B\nC:\\A\n\t\n'), [
    'C:\\A',
    'C:\\B',
    'C:\\A',
  ])
  assert.deepEqual(parseManualPaths(''), [])
  assert.deepEqual(parseManualPaths(' \n\t \r\n'), [])
})

test('fileNameFromPath returns the last path segment for fallback labels', () => {
  assert.equal(fileNameFromPath('C:\\Games\\Foo\\game.exe'), 'game.exe')
  assert.equal(fileNameFromPath('/opt/games/run.sh'), 'run.sh')
  assert.equal(fileNameFromPath('C:\\Games\\Foo\\'), 'Foo')
  assert.equal(fileNameFromPath('   '), '')
})

test('LAUNCH_FILE_EXTENSIONS matches backend GAME_LAUNCH_EXTENSIONS', () => {
  const backendFile = new URL(
    '../../../../../backend/app/library/domain/type_profile.py',
    import.meta.url,
  )
  const source = readFileSync(backendFile, 'utf8')
  const match = /GAME_LAUNCH_EXTENSIONS[^=\n]*=\s*frozenset\(\{([^}]*)\}\)/u.exec(source)
  assert.ok(match, 'backend GAME_LAUNCH_EXTENSIONS literal not found')
  const backend = [...match[1].matchAll(/"([^"]+)"/g)].map((item) => item[1].replace(/^\./, ''))
  assert.deepEqual([...LAUNCH_FILE_EXTENSIONS].sort(), backend.sort())
  assert.deepEqual([...LAUNCH_FILE_EXTENSIONS], ['exe', 'bat', 'cmd', 'lnk'])
})
