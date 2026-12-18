import assert from 'node:assert/strict'
import { test } from 'node:test'
import { cityMapping } from 'city-timezones'
import { createCityIndex, nearestCityLinear, type CityRecord } from './cityIndex.ts'

const cities = cityMapping as CityRecord[]
const index = createCityIndex(cities)

/** 网格索引必须返回与旧线性扫描同一个城市（同一个对象 / 同为 null） */
function assertSameAsScan(lat: number, lng: number): void {
  const fast = index.nearest(lat, lng)
  const slow = nearestCityLinear(cities, lat, lng)
  assert.equal(fast, slow, `(${lat}, ${lng})：${fast?.city ?? 'null'} != ${slow?.city ?? 'null'}`)
}

test('index covers all valid cities of the real dataset', () => {
  assert.equal(cities.length, 7329)
  assert.equal(index.size, cities.length)
})

test('matches linear scan at cities, oceans, poles and grid boundaries', () => {
  const coordinates: Array<[number, number]> = [
    // 城市本身与常见城市
    [cities[0].lat, cities[0].lng],
    [cities[1000].lat, cities[1000].lng],
    [cities[4000].lat, cities[4000].lng],
    [39.9042, 116.4074], // 北京
    [31.2304, 121.4737], // 上海
    [40.7128, -74.006], // 纽约
    [-33.8688, 151.2093], // 悉尼
    [51.5074, -0.1278], // 伦敦
    [-1.2921, 36.8219], // 内罗毕
    // 海洋 / 空旷地区
    [0, 0],
    [0, -160],
    [-30, -120],
    [30, -40],
    [-55.5, 179.9],
    // 极点与极区（线性扫描兜底路径）
    [90, 0],
    [-90, 0],
    [89.999, 45],
    [-89.5, -170],
    [89.9, 45],
    [87, 12],
    // 经纬网整度/格边界
    [0, 180],
    [0, -180],
    [0, 179.999],
    [0, -179.999],
    [30, 60],
    [30, 121],
    [-33.999999, 151],
    [40, -74],
    [45, 90],
    [45.000001, 90],
    // 越界坐标（线性扫描兜底路径）
    [100, 200],
    [-95, 10],
    [91, -170],
    [0, 200],
    [0, -200],
    [95, 181],
    [-91, -181],
  ]
  for (const [lat, lng] of coordinates) assertSameAsScan(lat, lng)
})

test('matches linear scan for deterministic random points across the globe', () => {
  let seed = 0x2f6e2b1
  const random = (): number => {
    seed = (seed * 1664525 + 1013904223) >>> 0
    return seed / 0x100000000
  }
  const samples: Array<[number, number]> = []
  for (let i = 0; i < 2000; i += 1) {
    const lat = random() * 180 - 90
    const lng = random() * 360 - 180
    samples.push([lat, lng])
  }
  // 再在城市附近撒点，覆盖人口密集、单格多城市的区域
  for (let i = 0; i < 400; i += 1) {
    const city = cities[Math.floor(random() * cities.length)]
    samples.push([city.lat + (random() - 0.5) * 0.4, city.lng + (random() - 0.5) * 0.4])
  }
  for (const [lat, lng] of samples) assertSameAsScan(lat, lng)
})

test('empty, non-finite and invalid city records behave like the linear scan', () => {
  assert.equal(createCityIndex([]).nearest(10, 20), null)
  assert.equal(createCityIndex([]).size, 0)
  assert.equal(nearestCityLinear([], 10, 20), null)
  for (const [lat, lng] of [
    [Number.NaN, 0],
    [0, Number.NaN],
    [Number.POSITIVE_INFINITY, 0],
    [0, Number.NEGATIVE_INFINITY],
  ] as Array<[number, number]>) {
    assert.equal(index.nearest(lat, lng), null)
    assert.equal(nearestCityLinear(cities, lat, lng), null)
  }
  const broken = [
    { city: 'Broken', province: '', country: '', iso2: '', lat: Number.NaN, lng: 0 },
    { city: 'Ok', province: '', country: '', iso2: '', lat: 10, lng: 10 },
  ]
  const brokenIndex = createCityIndex(broken)
  assert.equal(brokenIndex.size, 1)
  assert.equal(brokenIndex.nearest(10, 10), broken[1])
  assert.equal(brokenIndex.nearest(0, 0), broken[1])
})

test('ties keep the first city in source order like the linear scan', () => {
  const base = { province: '', country: '', iso2: '' }
  const forward = [
    { ...base, city: 'West', lat: 0, lng: -1 },
    { ...base, city: 'East', lat: 0, lng: 1 },
  ]
  const reverse = [...forward].reverse()
  // (0, 0) 到两城等距：旧扫描取数组里靠前的那个
  assert.equal(createCityIndex(forward).nearest(0, 0), forward[0])
  assert.equal(createCityIndex(reverse).nearest(0, 0), reverse[0])
  assert.equal(createCityIndex(forward).nearest(0, 0), nearestCityLinear(forward, 0, 0))
  // 同坐标重复城市同样取先出现者
  const duplicate = [
    { ...base, city: 'First', lat: 10, lng: 10 },
    { ...base, city: 'Second', lat: 10, lng: 10 },
  ]
  assert.equal(createCityIndex(duplicate).nearest(10, 10), duplicate[0])
  assert.equal(
    createCityIndex(duplicate).nearest(10.5, 10.5),
    nearestCityLinear(duplicate, 10.5, 10.5),
  )
})
