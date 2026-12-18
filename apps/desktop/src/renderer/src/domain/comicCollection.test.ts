import assert from 'node:assert/strict'
import { test } from 'node:test'
import { collectionComics, comicIndex, nextComic } from './comicCollection.ts'

const members = [
  { id: 7, type: 'comic', title: '第一卷' },
  { id: 3, type: 'video', title: '不是漫画' },
  { id: 9, type: 'comic', title: '第二卷' },
  { id: 7, type: 'comic', title: '重复成员' },
  { id: 4, type: 'comic', title: '  第三卷  ' },
  { type: 'comic', title: '缺 id' },
  { id: 5, type: 'image', title: '图片' },
]

test('collection comics keep member order while skipping non-comics', () => {
  assert.deepEqual(collectionComics(members), [
    { id: 7, title: '第一卷' },
    { id: 9, title: '第二卷' },
    { id: 4, title: '第三卷' },
  ])
})

test('non-comic-only collections produce no reading entries', () => {
  assert.deepEqual(
    collectionComics([
      { id: 1, type: 'video', title: 'v' },
      { id: 2, type: 'audio', title: 'a' },
    ]),
    [],
  )
})

test('comic position and next entry follow the filtered playlist', () => {
  const entries = collectionComics(members)
  assert.equal(comicIndex(entries, 7), 0)
  assert.equal(comicIndex(entries, 3), -1)
  assert.equal(nextComic(entries, 7)?.id, 9)
  assert.equal(nextComic(entries, 9)?.id, 4)
  assert.equal(nextComic(entries, 4), null)
  assert.equal(nextComic(entries, 3), null)
})

test('missing title falls back to the resource id', () => {
  assert.deepEqual(collectionComics([{ id: 12, type: 'comic' }]), [{ id: 12, title: '#12' }])
})
