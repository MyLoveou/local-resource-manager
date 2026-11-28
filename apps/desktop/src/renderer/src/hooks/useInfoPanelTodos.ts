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

export function useInfoPanelTodos(deps: {
  selectedId: Ref<number | null>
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
    const id = deps.selectedId.value
    const text = todoInput.value.trim()
    if (id === null || !text) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await addTodo(id, text)
      if (deps.selectedId.value !== id) return
      deps.resource.value = updated
      todoInput.value = ''
    } catch (error) {
      deps.errorMessage.value = t('4561215246f41bc5')
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function renameTodo(todo: ResourceTodo, content: string): Promise<void> {
    const id = deps.selectedId.value
    const text = content.trim()
    if (id === null || todo.id == null || !text || text === todo.content) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await patchTodo(id, todo.id, { content: text })
      if (deps.selectedId.value !== id) return
      deps.resource.value = updated
    } catch (error) {
      deps.errorMessage.value = t('c4141d3d7997af8e')
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function toggleTodo(todo: ResourceTodo, done: boolean): Promise<void> {
    const id = deps.selectedId.value
    if (id === null || todo.id == null) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await patchTodo(id, todo.id, { done })
      if (deps.selectedId.value !== id) return
      deps.resource.value = updated
    } catch (error) {
      deps.errorMessage.value = t('c4141d3d7997af8e')
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function removeTodoRow(todo: ResourceTodo): Promise<void> {
    const id = deps.selectedId.value
    if (id === null || todo.id == null) return
    todoBusy.value = true
    deps.errorMessage.value = ''
    try {
      const updated = await removeTodo(id, todo.id)
      if (deps.selectedId.value !== id) return
      deps.resource.value = updated
    } catch (error) {
      deps.errorMessage.value = t('6fe205bc1d6daefe')
      console.error(error)
    } finally {
      todoBusy.value = false
    }
  }

  async function addNote(): Promise<void> {
    const id = deps.resource.value?.id
    if (id == null || noteBusy.value) return
    if (!noteTitle.value.trim() && !noteContent.value.trim()) return
    noteBusy.value = true
    deps.errorMessage.value = ''
    try {
      deps.resource.value = await createWorkNote(id, noteTitle.value, noteContent.value)
      noteTitle.value = ''
      noteContent.value = ''
      library.invalidate({ resources: ['work_directory'], home: true })
    } catch (error) {
      deps.errorMessage.value = error instanceof Error ? error.message : t('85018b5ca3dc7daa')
    } finally {
      noteBusy.value = false
    }
  }

  async function removeNote(noteId: string): Promise<void> {
    const id = deps.resource.value?.id
    if (id == null || noteBusy.value) return
    noteBusy.value = true
    deps.errorMessage.value = ''
    try {
      deps.resource.value = await deleteWorkNote(id, noteId)
      library.invalidate({ resources: ['work_directory'], home: true })
    } catch (error) {
      deps.errorMessage.value = error instanceof Error ? error.message : t('97b0e0954b3f5e4b')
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
