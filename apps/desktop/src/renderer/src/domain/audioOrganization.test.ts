import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  audioAlbumArtistLine,
  audioTrackPosition,
  compareAudioTracks,
  formatAudioDuration,
  mergeAudioTimelinePages,
  type AudioAlbum,
  type AudioAlbumTrack,
  type AudioTimeline,
} from './audioOrganization.ts'

function album(id: number, title: string): AudioAlbum {
  return {
    id,
    title,
    source: 'local',
    revision: 1,
    trackCount: 1,
    totalDuration: 60,
    artists: [{ id, name: title, credit: title }],
  }
}

function track(
  resourceId: number,
  discNumber?: number | null,
  trackNumber?: number | null,
): AudioAlbumTrack {
  return {
    resourceId,
    title: `Track ${resourceId}`,
    resourceTitle: `Track ${resourceId}`,
    discNumber,
    trackNumber,
  }
}

test('audio durations and disc/track positions are display-ready', () => {
  assert.equal(formatAudioDuration(null), '—')
  assert.equal(formatAudioDuration(0), '—')
  assert.equal(formatAudioDuration(59.9), '0:59')
  assert.equal(formatAudioDuration(3599), '59:59')
  assert.equal(formatAudioDuration(3600), '1:00:00')
  assert.equal(formatAudioDuration(7384), '2:03:04')
  assert.equal(audioTrackPosition(track(1, 2, 3)), '2-03')
  assert.equal(audioTrackPosition(track(1, null, 7)), '07')
  assert.equal(audioTrackPosition(track(1, null, null)), '—')
})

test('tracks sort by disc then track with unknown numbers last', () => {
  const rows = [
    track(40, null, 2),
    track(31, 2, 1),
    track(12, 1, 3),
    track(11, 1, 1),
    track(20, null, null),
    track(13, 1, 2),
  ]
  assert.deepEqual(
    [...rows].sort(compareAudioTracks).map((row) => row.resourceId),
    [11, 13, 12, 31, 40, 20],
  )
})

test('artist credits prefer the credited name and join deterministically', () => {
  assert.equal(
    audioAlbumArtistLine({
      artists: [
        { id: 1, name: 'Canonical', credit: 'Credited' },
        { id: 2, name: 'Second' },
      ],
    }),
    'Credited / Second',
  )
  assert.equal(audioAlbumArtistLine({ artists: [] }), '')
})

test('timeline pages merge same-day albums, dedupe unknown dates and keep cursor', () => {
  const first: AudioTimeline = {
    days: [
      { date: '2024-05-03', count: 2, albums: [album(3, 'C'), album(2, 'B')] },
      { date: '2024-05', count: 1, albums: [album(1, 'A')] },
    ],
    unknownCount: 1,
    unknownAlbums: [album(9, 'Unknown first')],
    total: 5,
    hasMore: true,
    nextCursor: 'cursor-1',
  }
  const second: AudioTimeline = {
    days: [
      { date: '2024-05-03', count: 1, albums: [album(4, 'D')] },
      { date: '2024-05', count: 2, albums: [album(1, 'A'), album(5, 'E')] },
    ],
    unknownCount: 2,
    unknownAlbums: [album(9, 'Unknown first'), album(10, 'Unknown second')],
    total: 6,
    hasMore: false,
    nextCursor: null,
  }
  const merged = mergeAudioTimelinePages(first, second)
  assert.deepEqual(
    merged.days?.map((day) => [day.date, day.albums?.map((item) => item.id)]),
    [
      ['2024-05-03', [3, 2, 4]],
      ['2024-05', [1, 5]],
    ],
  )
  assert.deepEqual(
    merged.days?.map((day) => day.count),
    [3, 2],
  )
  assert.deepEqual(
    merged.unknownAlbums?.map((item) => item.id),
    [9, 10],
  )
  assert.equal(merged.unknownCount, 2)
  assert.equal(merged.total, 6)
  assert.equal(merged.hasMore, false)
  assert.equal(merged.nextCursor, null)
  assert.equal(mergeAudioTimelinePages(null, second), second)
})
