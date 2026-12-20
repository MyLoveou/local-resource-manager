import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import ts from 'typescript'
import * as vue from 'vue'
import { useInfoPanelSelection } from '../src/renderer/src/hooks/useInfoPanelSelection.ts'

test('saving a draft skips mismatched selections and ignores late responses', async () => {
  const source = readFileSync(
    new URL('../src/renderer/src/hooks/useInfoPanelDraft.ts', import.meta.url),
    'utf8',
  )
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  })
  const requests = []
  const patchedRows = []
  const invalidations = []
  let completeRequest
  let patchRowThrows = false
  const editIntent = {
    pendingEditId: null,
    clearEdit() {},
    requestEdit() {},
  }
  const dependencies = {
    vue,
    '@/application/stores/library': {
      useLibraryStore: () => ({
        patchResourceRow: (row) => {
          if (patchRowThrows) throw new Error('local sync failed')
          patchedRows.push(row)
        },
        invalidate: (scope) => invalidations.push(scope),
      }),
    },
    '@/application/stores/resourceIntent': {
      useResourceEditIntentStore: () => editIntent,
    },
    '@/application/stores/selection': {
      useSelectionStore: () => ({
        get selectedId() {
          return selected.value
        },
      }),
    },
    '@/infrastructure/http': { resolveCardImageUrl: () => '' },
    '@/hooks/useResourceHandle': {
      useResourceHandle: () => ({
        patchResource(id, patch) {
          requests.push({ id, patch })
          return new Promise((resolve) => (completeRequest = resolve))
        },
      }),
    },
    '@/i18n': { t: (key) => key },
    '@/domain': {
      FILE_ROLE: { PRIMARY: 'primary' },
      takenAtToLocalInput: () => '',
      consumeKindOf: () => 'overlay-video',
    },
  }
  const fixture = { exports: {} }
  new Function('require', 'module', 'exports', outputText)(
    (id) => dependencies[id],
    fixture,
    fixture.exports,
  )

  const a = { id: 1, type: 'video', title: 'A', description: 'A 的说明' }
  const b = { id: 2, type: 'video', title: 'B', description: 'B 的说明' }
  const selected = vue.ref(a.id)
  const resource = vue.ref(a)
  const errorMessage = vue.ref('')
  const scope = vue.effectScope()
  try {
    const panel = scope.run(() =>
      fixture.exports.useInfoPanelDraft({
        captureSelection: useInfoPanelSelection(selected, resource),
        resource,
        errorMessage,
        categories: vue.ref([]),
      }),
    )
    panel.applyResourceToDraft(a)
    panel.draft.description = 'A 的草稿'
    selected.value = b.id
    await panel.savePanel()
    assert.equal(requests.length, 0)

    selected.value = a.id
    const saving = panel.savePanel()
    assert.equal(requests[0].id, a.id)
    assert.equal(requests[0].patch.description, 'A 的草稿')
    selected.value = b.id
    resource.value = b
    panel.applyResourceToDraft(b)
    completeRequest({ ...a, description: 'A 的草稿' })
    await saving
    assert.equal(resource.value.id, b.id)
    assert.equal(panel.draft.description, 'B 的说明')
    assert.equal(patchedRows.length, 1)
    assert.equal(patchedRows[0].id, a.id)
    assert.ok(invalidations.some((entry) => entry.tags === true && entry.home === true))
    assert.equal(
      invalidations.some((entry) => Array.isArray(entry.resources)),
      false,
    )

    selected.value = a.id
    resource.value = a
    panel.applyResourceToDraft(a)
    patchRowThrows = true
    panel.draft.description = 'A 的第二次'
    const savingAgain = panel.savePanel()
    completeRequest({ ...a, description: 'A 的第二次' })
    await savingAgain
    assert.equal(patchedRows.length, 1)
    assert.equal(errorMessage.value, '')
  } finally {
    scope.stop()
  }
})
