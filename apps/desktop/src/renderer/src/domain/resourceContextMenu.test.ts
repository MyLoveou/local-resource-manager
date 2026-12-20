import assert from 'node:assert/strict'
import { test } from 'node:test'
import { resourceMenuActions, shouldSelectOnContextMenu } from './resourceContextMenu.ts'

const normal = { isCollection: false, isTrash: false, isPrivate: false, batchMode: false }

test('normal resource cards expose the four single-item actions', () => {
  assert.deepEqual(resourceMenuActions(normal), ['open', 'reveal', 'edit', 'trash'])
})

test('trash cards only offer restore and permanent delete', () => {
  assert.deepEqual(resourceMenuActions({ ...normal, isTrash: true }), ['restore', 'purge'])
})

test('collection, privacy, and batch contexts do not take over right click', () => {
  assert.deepEqual(resourceMenuActions({ ...normal, isCollection: true }), [])
  assert.deepEqual(resourceMenuActions({ ...normal, isPrivate: true }), [])
  assert.deepEqual(resourceMenuActions({ ...normal, batchMode: true }), [])
  assert.deepEqual(resourceMenuActions({ ...normal, isTrash: true, batchMode: true }), [])
})

test('only an unselected target changes selection before opening the menu', () => {
  assert.equal(shouldSelectOnContextMenu(null, 7), true)
  assert.equal(shouldSelectOnContextMenu(3, 7), true)
  assert.equal(shouldSelectOnContextMenu(7, 7), false)
})
