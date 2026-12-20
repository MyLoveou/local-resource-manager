import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  clampGameBackupInterval,
  clampGameBackupKeep,
  isJobActive,
  jobPhaseKey,
  jobProgressPercent,
  latestAutoBackupJob,
  newlyFinishedJobs,
  shouldPollJobs,
} from './gameBackupJobs.ts'

test('isJobActive / shouldPollJobs only treat queued and running as active', () => {
  for (const state of ['queued', 'running']) {
    assert.equal(isJobActive({ state }), true)
    assert.equal(shouldPollJobs([{ state: 'succeeded' }, { state }]), true)
  }
  for (const state of ['succeeded', 'failed', 'cancelled', 'unknown']) {
    assert.equal(isJobActive({ state }), false)
  }
  assert.equal(shouldPollJobs([]), false)
  assert.equal(shouldPollJobs([{ state: 'done' }]), false)
})

test('jobProgressPercent prefers bytes, falls back to files, clamps and returns null without totals', () => {
  const base = { processedBytes: 0, totalBytes: 0, processedFiles: 0, totalFiles: 0 }
  assert.equal(jobProgressPercent({ ...base, processedBytes: 50, totalBytes: 200 }), 25)
  assert.equal(
    jobProgressPercent({
      ...base,
      processedBytes: 4,
      totalBytes: 8,
      processedFiles: 0,
      totalFiles: 100,
    }),
    50,
  )
  assert.equal(jobProgressPercent({ ...base, processedBytes: 10, totalBytes: 5 }), 100)
  assert.equal(jobProgressPercent({ ...base, processedBytes: -1, totalBytes: 5 }), 0)
  assert.equal(jobProgressPercent({ ...base, processedFiles: 1, totalFiles: 3 }), 33)
  assert.equal(jobProgressPercent({ ...base, processedFiles: 3, totalFiles: 3 }), 100)
  assert.equal(jobProgressPercent(base), null)
})

test('newlyFinishedJobs reports only active -> terminal transitions', () => {
  const previous = new Map<string, string>([
    ['a', 'running'],
    ['b', 'succeeded'],
    ['c', 'queued'],
  ])
  const current = [
    { id: 'a', state: 'succeeded' },
    { id: 'b', state: 'failed' },
    { id: 'c', state: 'cancelled' },
    { id: 'd', state: 'failed' },
  ]
  assert.deepEqual(
    newlyFinishedJobs(previous, current).map((job) => job.id),
    ['a', 'c'],
  )
  assert.deepEqual(newlyFinishedJobs(new Map(), current), [])
})

test('latestAutoBackupJob picks the newest auto job and ignores manual/restore jobs', () => {
  const jobs = [
    { kind: 'auto', createdAt: '2026-12-19T01:00:00+00:00', id: 'newest' },
    { kind: 'backup', createdAt: '2026-12-19T01:01:00+00:00', id: 'manual' },
    { kind: 'auto', createdAt: '2026-12-19T00:00:00+00:00', id: 'older' },
    { kind: 'auto', createdAt: '2026-12-19T01:00:00+00:00', id: 'tie-older-in-list' },
  ]
  assert.equal(latestAutoBackupJob(jobs)?.id, 'newest')
  assert.equal(latestAutoBackupJob([jobs[1]]), null)
  assert.equal(latestAutoBackupJob([]), null)
})

test('clampGameBackupKeep / clampGameBackupInterval mirror backend ranges and defaults', () => {
  assert.equal(clampGameBackupKeep(undefined), 20)
  assert.equal(clampGameBackupKeep(null), 20)
  assert.equal(clampGameBackupKeep(Number.NaN), 20)
  assert.equal(clampGameBackupKeep(0), 1)
  assert.equal(clampGameBackupKeep(9999), 100)
  assert.equal(clampGameBackupKeep(37.9), 37)
  assert.equal(clampGameBackupInterval(undefined), 30)
  assert.equal(clampGameBackupInterval(-5), 0)
  assert.equal(clampGameBackupInterval(99999), 1440)
  assert.equal(clampGameBackupInterval(45), 45)
})

test('jobPhaseKey maps backend phases to locale keys and falls back to queued', () => {
  assert.equal(jobPhaseKey('scanning'), 'gameBackupJobPhaseScanning')
  assert.equal(jobPhaseKey('rolling-back'), 'gameBackupJobPhaseRollingBack')
  assert.equal(jobPhaseKey('archiving'), 'gameBackupJobPhaseArchiving')
  assert.equal(jobPhaseKey('extracting'), 'gameBackupJobPhaseExtracting')
  assert.equal(jobPhaseKey('preparing'), 'gameBackupJobPhasePreparing')
  assert.equal(jobPhaseKey('replacing'), 'gameBackupJobPhaseReplacing')
  assert.equal(jobPhaseKey('done'), 'gameBackupJobPhaseDone')
  assert.equal(jobPhaseKey('something-new'), 'gameBackupJobPhaseQueued')
})
