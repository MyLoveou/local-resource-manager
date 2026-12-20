/**
 * 信息栏子面板的 props 契约：状态收进对象、动作收进回调。
 *
 * 组合根只传少量对象，不再把草稿/忙碌/错误逐项展开成几十个 prop 和 emit；
 * 子面板只读状态，所有写入都经由 actions 回到 hooks 里完成。
 */
import type { DropdownOption } from 'naive-ui'
import type { MetadataDraft, PersonBrief, ResourceTodo } from '@/domain'

export type InfoPanelOption = {
  label: string
  value: number
}

/** 待办与备注的输入/忙碌态；notes 来自 resource.extra.workNotes。 */
export interface InfoPanelTodosState {
  input: string
  busy: boolean
  noteTitle: string
  noteContent: string
  noteBusy: boolean
  notes: { id: string; title: string; content: string }[]
}

export interface InfoPanelDetailState {
  timelineBusy: boolean
  mapBusy: boolean
  audioTrackCount: number
  avBusy: boolean
}

export interface InfoPanelDetailActions {
  refresh: () => void
  recognizeAv: () => void
  setMagnets: (value: string) => void
  selectSeason: (value: number) => void
  setSynopsis: (value: string) => void
  setDescription: (value: string) => void
  setAuthor: (value: string) => void
  setTakenAtLocal: (value: string) => void
  openViewer: () => void
  toggleTimeline: (value: boolean) => void
  toggleMap: (value: boolean) => void
  setTodoInput: (value: string) => void
  todoAddEnter: (event: KeyboardEvent) => void
  todoRenameEnter: (event: KeyboardEvent, todo: ResourceTodo) => void
  todoRenameBlur: (todo: ResourceTodo, event: FocusEvent) => void
  toggleTodo: (todo: ResourceTodo, done: boolean) => void
  removeTodo: (todo: ResourceTodo) => void
  setNoteTitle: (value: string) => void
  setNoteContent: (value: string) => void
  addNote: () => void
  removeNote: (id: string) => void
}

export interface InfoPanelRelationState {
  categoryOptions: InfoPanelOption[]
  characterOptions: InfoPanelOption[]
  characterIds: number[]
  characterBusy: boolean
  personOptions: InfoPanelOption[]
  personIds: number[]
  personBusy: boolean
  personRoles: PersonBrief[]
  roleBusy: boolean
  resourceType?: string
}

export interface InfoPanelRelationActions {
  setRating: (value: number) => void
  setCategoryIds: (value: number[]) => void
  setTagInput: (value: string) => void
  removeTag: (name: string) => void
  commitTag: () => void
  updateCharacters: (value: number[]) => void
  updatePersons: (value: number[]) => void
  setRole: (personId: number, role: string | null) => void
  setCharacter: (personId: number, character: string | null) => void
}

export interface InfoPanelFooterState {
  saving: boolean
  dirty: boolean
  canRebuildThumbnail: boolean
  thumbnailBusy: boolean
  needsScrapeQuery: boolean
  scrapeQueryPlaceholder: string
  scrapeQuery: string
  isShellOpen: boolean
  canShellOpen: boolean
  shellBusy: boolean
  shellActionLabel: string
  moreOptions: DropdownOption[]
  deleting: boolean
  resourceStatus: string
  errorMessage: string
}

export interface InfoPanelFooterActions {
  save: () => void
  rebuildThumbnail: () => void
  updateScrapeQuery: (value: string) => void
  openDefault: () => void
  edit: () => void
  more: (key: string | number) => void
  delete: () => void
  restore: () => void
  purge: () => void
}

/** 草稿对象引用（reactive）由组合根持有，子面板只读；写操作走各自的 actions。 */
export type InfoPanelDraft = MetadataDraft
