import assert from 'node:assert/strict'
import { test } from 'node:test'
import { effectScope, ref } from 'vue'
import type { Resource } from '@/domain/resource'
import { useInfoPanelSelection } from './useInfoPanelSelection.ts'

test('panel operations require loaded data from the same selection generation', () => {
  const effects = effectScope()
  const a: Resource = { id: 1, type: 'image', title: 'A', status: 'active' }
  const b: Resource = { id: 2, type: 'image', title: 'B', status: 'active' }
  const selected = ref<number | null>(1)
  const resource = ref<Resource | null>(a)
  const capture = effects.run(() => useInfoPanelSelection(selected, resource))!
  try {
    const first = capture()!
    assert.equal(first.id, 1)
    selected.value = 2
    assert.equal(capture(), undefined)
    assert.equal(first.isCurrent(), false)
    resource.value = b
    const second = capture()!
    assert.equal(second.id, 2)
    selected.value = 1
    resource.value = a
    assert.equal(second.isCurrent(), false)
    assert.equal(first.isCurrent(), false)
    assert.equal(capture()?.isCurrent(), true)
  } finally {
    effects.stop()
  }
})
