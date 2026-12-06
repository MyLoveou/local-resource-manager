import assert from 'node:assert/strict'
import { test } from 'node:test'
import { capabilityFor, photoViewScopeFor, savedPhotoViewScope } from './capabilities.ts'

test('photo view membership and typed navigation are independent', () => {
  assert.equal(photoViewScopeFor('image', 'map'), 'image')
  assert.equal(photoViewScopeFor('video', 'timeline'), 'video')
  assert.equal(photoViewScopeFor('video'), 'video')
  assert.equal(photoViewScopeFor('video', 'map'), undefined)
  assert.equal(photoViewScopeFor('anime'), undefined)
})

test('comic is fully available now that the reader shipped', () => {
  assert.equal(capabilityFor('comic')?.status, 'ready')
})

test('route parameters outside the capability table are ignored', () => {
  for (const type of [undefined, ['image'], 'work_directory', '__proto__', 'toString']) {
    assert.equal(capabilityFor(type), undefined)
    assert.equal(photoViewScopeFor(type, 'timeline'), undefined)
  }
})

test('typed photo routes narrow all-media views and reject incompatible details', () => {
  assert.equal(savedPhotoViewScope('image', 'timeline'), 'image')
  assert.equal(savedPhotoViewScope('video', 'timeline', 'media'), 'video')
  assert.equal(savedPhotoViewScope('image', 'timeline', 'video'), undefined)
  assert.equal(savedPhotoViewScope('image', 'map', 'media'), 'image')
  assert.equal(savedPhotoViewScope('video', 'map'), undefined)
  assert.equal(savedPhotoViewScope(undefined, 'timeline'), 'media')
  assert.equal(savedPhotoViewScope(undefined, 'map', 'video'), 'video')
})
