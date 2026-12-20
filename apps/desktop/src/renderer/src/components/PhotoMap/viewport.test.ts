import assert from 'node:assert/strict'
import { test } from 'node:test'
import type L from 'leaflet'
import { viewportBounds, viewportQuery } from './viewport.ts'

type Box = { west: number; east: number; south: number; north: number; valid?: boolean }

/** 只实现 viewportBounds 用到的 getBounds 子集，避免在 Node 里加载 Leaflet。 */
function mapWith(box: Box): L.Map {
  return {
    getBounds: () => ({
      isValid: () => box.valid ?? true,
      getWest: () => box.west,
      getEast: () => box.east,
      getSouth: () => box.south,
      getNorth: () => box.north,
    }),
  } as unknown as L.Map
}

test('normal viewport maps directly to min/max lat/lng', () => {
  const bounds = viewportBounds(mapWith({ west: 121, east: 122.5, south: 30, north: 31.5 }))
  assert.deepEqual(bounds, { minLat: 30, maxLat: 31.5, minLng: 121, maxLng: 122.5 })
})

test('world-span viewport uses global longitude instead of an invalid range', () => {
  const bounds = viewportBounds(mapWith({ west: -200, east: 200, south: -95, north: 95 }))
  assert.deepEqual(bounds, { minLat: -90, maxLat: 90, minLng: -180, maxLng: 180 })
})

test('antimeridian-crossing viewport is rejected', () => {
  assert.equal(viewportBounds(mapWith({ west: 170, east: -170, south: -10, north: 10 })), null)
})

test('invalid leaflet bounds are rejected', () => {
  assert.equal(
    viewportBounds(mapWith({ west: 0, east: 0, south: 0, north: 0, valid: false })),
    null,
  )
})

test('longitude is clamped to [-180, 180]', () => {
  const bounds = viewportBounds(mapWith({ west: -185, east: -170, south: 0, north: 1 }))
  assert.deepEqual(bounds, { minLat: 0, maxLat: 1, minLng: -180, maxLng: -170 })
})

test('viewportQuery expands to api params and is empty without bounds', () => {
  assert.deepEqual(viewportQuery(null), {})
  assert.deepEqual(viewportQuery(undefined), {})
  const bounds = { minLat: 1, maxLat: 2, minLng: 3, maxLng: 4 }
  const query = viewportQuery(bounds)
  assert.deepEqual(query, bounds)
  assert.notEqual(query, bounds)
})
