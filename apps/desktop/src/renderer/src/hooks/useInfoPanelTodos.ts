/**
 * 信息栏的待办与工作目录备注。
 *
 * 从 InfoPanel 抽出：两者都围绕当前选中资源做局部更新，放在一起便于复用
 * 且避免主组件继续膨胀。
 */
import { computed, ref, type Ref } from 'vue'
import { useResourceHandle } from '@/hooks/useResourceHandle'
import { createWorkNote, deleteWorkNote } from '@/infrastructure/http/workbench'
import { useLibraryStore } from '@/application/stores/library'
import { t } from '@/i18n'
import type { Resource, ResourceTodo } from '@/domain'
import type { CaptureInfoPanelSelection } from './useInfoPanelSelection'

export function useInfoPanelTodos(deps: {
  captureSelection: CaptureInfoPanelSelection
  resource: Ref<Resource | null>
  errorMessage: Ref<string>
}) {
  const library = useLibraryStore()
  const { addTodo, patchTodo, removeTodo } = useResourceHandle()
  const todoInput = ref('')
  const todoBusy = ref(false)
  const noteTitle = ref('')
  const noteContent = ref('')
  const noteBusy = ref(false)

  const workNotes = computed(() => {
    const raw = deps.resource.value?.extra?.workNotes
    if (!Array.isArray(raw)) return []
    return raw.flatMap((item) => {
      if (!item || typeof item !== 'object') return []
      const row = item as { id?: unknown; title?: unknown; content?: unknown }
      if (typeof row.id !== 'string') return []
      return [{ id: row.id, title: String(row.title ?? ''), content: String(row.content ?? '') }]
    })
  })

  function onTodoAddEnter(event: KeyboardEvent): void {
    if (event.isComposing) return
    void submitTodo()
  }

  function onTodoRenameEnter(event: KeyboardEvent, todo: ResourceTodo): void {
    if (event.isComposing) return
    const el = event.target as HTMLInputElement | null
    if (el && typeof el.value === 'string') void renameTodo(todo, el.value)
  }

  function renameTodoFromEvent(todo: ResourceTodo, event: FocusEvent): void {
    const el = event.target as HTMLInputElement | null
    if (!el || typeof el.value !== 'string') return
    void renameTodo(todo, el.value)
  }

  async function submitTodo(): Promise<void> {
    const target = deps.captureSelection()
    const text = todoInput.value.trim()
    if (!target || !text) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await addTodo(target.id, text)
      if (!target.isCurrent()) return
      deps.resource.value = updated
      todoInput.value = ''
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('failedToAddToDo' /* i18n: 添加待办失败 */)
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function renameTodo(todo: ResourceTodo, content: string): Promise<void> {
    const target = deps.captureSelection()
    const text = content.trim()
    if (!target || todo.id == null || !text || text === todo.content) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await patchTodo(target.id, todo.id, { content: text })
      if (!target.isCurrent()) return
      deps.resource.value = updated
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('failedToUpdateToDo' /* i18n: 更新待办失败 */)
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function toggleTodo(todo: ResourceTodo, done: boolean): Promise<void> {
    const target = deps.captureSelection()
    if (!target || todo.id == null) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await patchTodo(target.id, todo.id, { done })
      if (!target.isCurrent()) return
      deps.resource.value = updated
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('failedToUpdateToDo' /* i18n: 更新待办失败 */)
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function removeTodoRow(todo: ResourceTodo): Promise<void> {
    const target = deps.captureSelection()
    if (!target || todo.id == null) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await removeTodo(target.id, todo.id)
      if (!target.isCurrent()) return
      deps.resource.value = updated
    } catch (error) {
      if (target.isCurrent())
        deps.errorMessage.value = t('failedToDeleteToDo' /* i18n: 删除待办失败 */)
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function addNote(): Promise<void> {
    const target = deps.captureSelection()
    if (!target || noteBusy.value) return
    if (!noteTitle.value.trim() && !noteContent.value.trim()) return
    noteBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await createWorkNote(target.id, noteTitle.value, noteContent.value)
      if (target.isCurrent()) {
        deps.resource.value = updated
        noteTitle.value = ''
        noteContent.value = ''
      }
      library.invalidate({ resources: ['work_directory'], home: true })
    } catch (error) {
      if (target.isCurrent()) {
        deps.errorMessage.value =
          error instanceof Error ? error.message : t('failedToSaveNote' /* i18n: 备注保存失败 */)
      }
    } finally {
      noteBusy.value = false
    }
  }

  async function removeNote(noteId: string): Promise<void> {
    const target = deps.captureSelection()
    if (!target || noteBusy.value) return
    noteBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await deleteWorkNote(target.id, noteId)
      if (target.isCurrent()) deps.resource.value = updated
      library.invalidate({ resources: ['work_directory'], home: true })
    } catch (error) {
      if (target.isCurrent()) {
        deps.errorMessage.value =
          error instanceof Error ? error.message : t('failedToDeleteNote' /* i18n: 备注删除失败 */)
      }
    } finally {
      noteBusy.value = false
    }
  }

  return {
    todoInput,
    todoBusy,
    noteTitle,
    noteContent,
    noteBusy,
    workNotes,
    onTodoAddEnter,
    onTodoRenameEnter,
    renameTodoFromEvent,
    submitTodo,
    renameTodo,
    toggleTodo,
    removeTodoRow,
    addNote,
    removeNote,
  }
}
