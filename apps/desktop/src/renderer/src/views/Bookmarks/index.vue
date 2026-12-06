<template>
  <main class="workspace-page">
    <h1>{{ t('webBookmarks' /* i18n: 书签管理 */) }}</h1>
    <div class="bookmarks-layout">
      <aside class="bookmarks-side">
        <n-button
          size="small"
          :type="folder === null ? 'primary' : 'default'"
          @click="folder = null"
        >
          {{ t('allGroups' /* i18n: 全部 */) }}
        </n-button>
        <n-button size="tiny" dashed @click="openCreateGroup">
          {{ t('newGroup' /* i18n: 新建分组 */) }}
        </n-button>
        <n-space v-if="folder" vertical size="small">
          <n-button size="tiny" @click="startRenameGroup">
            {{ t('renameGroup' /* i18n: 重命名分组 */) }}
          </n-button>
          <n-button size="tiny" @click="openMoveGroup">
            {{ t('moveGroup' /* i18n: 移动分组 */) }}
          </n-button>
          <n-popconfirm @positive-click="deleteGroup">
            <template #trigger>
              <n-button size="tiny" type="error" ghost>
                {{ t('deleteGroup' /* i18n: 删除分组 */) }}
              </n-button>
            </template>
            {{ t('deleteGroupHint' /* i18n: 只删除分组，组内书签会移到未分组 */) }}
          </n-popconfirm>
        </n-space>
        <n-tree
          v-if="folderTree.length"
          block-line
          selectable
          default-expand-all
          :data="folderTree"
          :selected-keys="folder ? [folder] : []"
          :render-label="renderTreeLabel"
          @update:selected-keys="onFolderSelect"
        />
      </aside>
      <div class="bookmarks-main">
        <n-space>
          <n-input
            v-model:value="query"
            clearable
            :placeholder="t('bookmarkSearch' /* i18n: 搜索标题、网址或分组 */)"
          />
          <n-button type="primary" @click="edit()">
            {{ t('bookmarkAdd' /* i18n: 添加书签 */) }}
          </n-button>
          <n-button :loading="busy" @click="pickImport">
            {{ t('bookmarkImport' /* i18n: 导入 */) }}
          </n-button>
          <n-button @click="openBrowserImport">
            {{ t('browserImport' /* i18n: 从浏览器导入 */) }}
          </n-button>
          <n-dropdown :options="exportOptions" trigger="click" @select="exportAs">
            <n-button :disabled="!filtered.length">
              {{ t('bookmarkExport' /* i18n: 导出 */) }}
            </n-button>
          </n-dropdown>
          <n-checkbox
            v-if="filtered.length"
            :checked="allSelected"
            :indeterminate="someSelected && !allSelected"
            @update:checked="toggleAll"
          >
            {{ t('selectAll' /* i18n: 全选 */) }}
          </n-checkbox>
          <n-popconfirm @positive-click="removeSelected">
            <template #trigger>
              <n-button :disabled="!selected.length" type="error" ghost>
                {{ t('deleteSelected' /* i18n: 删除选中 */) }} ({{ selected.length }})
              </n-button>
            </template>
            {{
              t('bookmarkBatchRemove' /* i18n: 删除选中的 {count} 个书签？ */, {
                count: selected.length,
              })
            }}
          </n-popconfirm>
          <n-button :disabled="!selected.length" @click="openMoveSelected">
            {{ t('moveToGroup' /* i18n: 移动到分组 */) }} ({{ selected.length }})
          </n-button>
          <n-button-group size="small">
            <n-button
              :type="viewMode === 'cards' ? 'primary' : 'default'"
              @click="setView('cards')"
            >
              {{ t('viewCards' /* i18n: 卡片 */) }}
            </n-button>
            <n-button :type="viewMode === 'list' ? 'primary' : 'default'" @click="setView('list')">
              {{ t('viewList' /* i18n: 列表 */) }}
            </n-button>
          </n-button-group>
          <input
            ref="fileInput"
            type="file"
            accept=".html,.htm,.json,text/html,application/json"
            hidden
            @change="onFileChange"
          />
        </n-space>
        <BookmarkGrid
          v-if="filtered.length && viewMode === 'cards'"
          :items="filtered"
          :selected="selected"
          @toggle="toggle"
          @open="visit"
          @edit="edit"
          @remove="(id) => run(() => remove(id))"
        />
        <n-list v-else-if="filtered.length" bordered>
          <n-list-item v-for="item in filtered" :key="item.id">
            <n-checkbox
              class="bookmark-select"
              :checked="selected.includes(item.id)"
              @update:checked="(checked) => toggle(item.id, checked)"
            />
            <strong class="bookmarks-row__title">
              <BookmarkIcon :id="item.id" :title="item.title" />
              {{ item.title }}
            </strong>
            <p class="workspace-excerpt">{{ item.url }}</p>
            <n-tag v-if="item.folder" size="small">{{ item.folder }}</n-tag>
            <template #suffix>
              <n-space>
                <n-button size="small" @click="visit(item.url)">
                  {{ t('open' /* i18n: 打开 */) }}
                </n-button>
                <n-button size="small" @click="edit(item)">
                  {{ t('edit' /* i18n: 编辑 */) }}
                </n-button>
                <n-popconfirm @positive-click="run(() => remove(item.id))">
                  <template #trigger>
                    <n-button size="small">{{ t('delete' /* i18n: 删除 */) }}</n-button>
                  </template>
                  {{ t('bookmarkRemove' /* i18n: 删除此书签？ */) }}
                </n-popconfirm>
              </n-space>
            </template>
          </n-list-item>
        </n-list>
        <n-empty v-else-if="!busy" :description="t('bookmarkEmpty' /* i18n: 没有匹配的书签 */)" />
      </div>
    </div>
    <n-modal
      v-model:show="show"
      preset="card"
      style="width: min(480px, 90vw)"
      :title="id === null ? t('bookmarkAdd' /* i18n: 添加书签 */) : t('edit' /* i18n: 编辑 */)"
    >
      <form class="workspace-form" @submit.prevent="run(submit)">
        <n-input v-model:value="title" maxlength="300" :placeholder="t('title' /* i18n: 标题 */)" />
        <n-input v-model:value="url" placeholder="https://…" />
        <n-input
          v-model:value="group"
          maxlength="100"
          :placeholder="t('bookmarkFolder' /* i18n: 分组（可选） */)"
        />
        <n-button
          type="primary"
          attr-type="submit"
          :disabled="!title.trim() || !url.trim()"
          :loading="busy"
        >
          {{ t('save' /* i18n: 保存 */) }}
        </n-button>
      </form>
    </n-modal>
    <n-modal
      v-model:show="groupRenameOpen"
      preset="card"
      style="width: min(420px, 90vw)"
      :title="t('renameGroup' /* i18n: 重命名分组 */)"
    >
      <n-input
        v-model:value="groupRenameName"
        maxlength="100"
        :placeholder="t('groupName' /* i18n: 分组名称 */)"
      />
      <template #footer>
        <n-space justify="end">
          <n-button @click="groupRenameOpen = false">{{ t('cancel' /* i18n: 取消 */) }}</n-button>
          <n-button
            type="primary"
            :disabled="!groupRenameName.trim()"
            :loading="busy"
            @click="submitRenameGroup"
          >
            {{ t('save' /* i18n: 保存 */) }}
          </n-button>
        </n-space>
      </template>
    </n-modal>
    <BookmarkMoveDialogs
      v-model:create-open="groupCreateOpen"
      v-model:move-open="groupMoveOpen"
      v-model:bookmark-open="bookmarkMoveOpen"
      v-model:create-name="groupCreateName"
      v-model:move-parent="groupMoveParent"
      v-model:bookmark-target="bookmarkMoveTarget"
      :parent-options="parentOptions"
      :target-options="targetOptions"
      :busy="busy"
      @submit-create="submitCreateGroup"
      @submit-move="submitMoveGroup"
      @submit-bookmarks="submitMoveSelected"
    />
    <BookmarkBrowserImport v-model:show="browserOpen" @imported="refresh" />
  </main>
</template>
<script setup lang="ts">
import { computed, h, ref, watch, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  NButton,
  NButtonGroup,
  NCheckbox,
  NInput,
  NList,
  NListItem,
  NSpace,
  NTag,
  NTree,
  NEmpty,
  NPopconfirm,
  NModal,
  NDropdown,
  useMessage,
} from 'naive-ui'
import { useBookmarks, type Bookmark } from '@/hooks/useBookmarks'
import { parseBookmarkFile, toBookmarkJson, toNetscapeHtml } from '@/domain/bookmarks'
import BookmarkIcon from '@/components/Bookmarks/BookmarkIcon.vue'
import BookmarkGrid from '@/components/Bookmarks/BookmarkGrid.vue'
import BookmarkMoveDialogs from '@/components/Bookmarks/BookmarkMoveDialogs.vue'
import BookmarkBrowserImport from '@/components/Bookmarks/BookmarkBrowserImport.vue'
const { t } = useI18n(),
  message = useMessage()
const {
  query,
  folder,
  folders,
  folderTree,
  filtered,
  refresh,
  save,
  remove,
  removeMany,
  createGroup,
  renameGroup,
  moveGroup,
  removeGroup,
  moveMany,
  importMany,
} = useBookmarks()
const show = ref(false),
  busy = ref(false),
  id = ref<number | null>(null),
  title = ref(''),
  url = ref(''),
  group = ref(''),
  fileInput = ref<HTMLInputElement | null>(null)
const selected = ref<number[]>([])
const viewMode = ref<'cards' | 'list'>(
  localStorage.getItem('bookmarks:view') === 'list' ? 'list' : 'cards',
)
function setView(mode: 'cards' | 'list'): void {
  viewMode.value = mode
  localStorage.setItem('bookmarks:view', mode)
}
function renderTreeLabel({ option }: { option: { label?: unknown } }): ReturnType<typeof h> {
  const label = String(option.label ?? '')
  const icon = label === t('allGroups' /* i18n: 全部 */) ? '📚' : '📁'
  return h('span', { class: 'bookmarks-tree-label' }, [
    h('span', { class: 'bookmarks-tree-icon', 'aria-hidden': 'true' }, icon),
    h('span', { class: 'bookmarks-tree-text' }, label),
  ])
}
const allSelected = computed(
  () =>
    filtered.value.length > 0 && filtered.value.every((item) => selected.value.includes(item.id)),
)
const someSelected = computed(() => selected.value.length > 0)
function toggleAll(checked: boolean) {
  selected.value = checked ? filtered.value.map((item) => item.id) : []
}
function toggle(id: number, checked: boolean) {
  if (checked) {
    if (!selected.value.includes(id)) selected.value = [...selected.value, id]
  } else {
    selected.value = selected.value.filter((item) => item !== id)
  }
}
watch(filtered, () => {
  const visible = new Set(filtered.value.map((item) => item.id))
  selected.value = selected.value.filter((item) => visible.has(item))
})
async function removeSelected() {
  const ids = [...selected.value]
  if (!ids.length) return
  await run(async () => {
    const removed = await removeMany(ids)
    selected.value = []
    message.success(t('bookmarkDeleted' /* i18n: 已删除 {count} 个书签 */, { count: removed }))
  })
}
const groupRenameOpen = ref(false)
const groupRenameName = ref('')
function startRenameGroup() {
  if (!folder.value) return
  groupRenameName.value = folder.value.split('/').pop() ?? folder.value
  groupRenameOpen.value = true
}
async function submitRenameGroup() {
  const path = folder.value
  const name = groupRenameName.value.trim()
  if (!path || !name || name.includes('/')) {
    message.warning(t('invalidGroupName' /* i18n: 分组名不能为空且不能包含斜杠 */))
    return
  }
  await run(async () => {
    const affected = await renameGroup(path, name)
    groupRenameOpen.value = false
    message.success(t('groupRenamed' /* i18n: 已重命名 {count} 个书签 */, { count: affected }))
  })
}
async function deleteGroup() {
  const path = folder.value
  if (!path) return
  await run(async () => {
    const affected = await removeGroup(path)
    message.success(
      t('groupDeleted' /* i18n: 已删除分组，{count} 个书签移到未分组 */, { count: affected }),
    )
  })
}
const groupCreateOpen = ref(false)
const groupCreateName = ref('')
function openCreateGroup() {
  groupCreateName.value = ''
  groupCreateOpen.value = true
}
async function submitCreateGroup() {
  const name = groupCreateName.value.trim()
  if (!name || name.includes('/')) {
    message.warning(t('invalidGroupName' /* i18n: 分组名不能为空且不能包含斜杠 */))
    return
  }
  await run(async () => {
    await createGroup(name)
    groupCreateOpen.value = false
    message.success(t('groupCreated' /* i18n: 分组已创建 */))
  })
}
const groupMoveOpen = ref(false)
const groupMoveParent = ref('')
const parentOptions = computed(() =>
  folders.value
    .filter((item) => item.value !== folder.value && !item.value.startsWith(`${folder.value}/`))
    .map((item) => ({ label: item.value, value: item.value })),
)
const targetOptions = computed(() => [
  { label: t('ungrouped' /* i18n: 未分组 */), value: '' },
  ...folders.value.map((item) => ({ label: item.value, value: item.value })),
])
function openMoveGroup() {
  groupMoveParent.value = folder.value?.includes('/')
    ? folder.value.slice(0, folder.value.lastIndexOf('/'))
    : ''
  groupMoveOpen.value = true
}
async function submitMoveGroup() {
  const path = folder.value
  if (!path) return
  await run(async () => {
    await moveGroup(path, groupMoveParent.value)
    groupMoveOpen.value = false
    message.success(t('groupMoved' /* i18n: 分组已移动 */))
  })
}
const bookmarkMoveOpen = ref(false)
const bookmarkMoveTarget = ref('')
function openMoveSelected() {
  bookmarkMoveTarget.value = folder.value ?? ''
  bookmarkMoveOpen.value = true
}
async function submitMoveSelected() {
  const ids = [...selected.value]
  if (!ids.length) return
  await run(async () => {
    const moved = await moveMany(ids, bookmarkMoveTarget.value)
    bookmarkMoveOpen.value = false
    selected.value = []
    message.success(t('bookmarkMoved' /* i18n: 已移动 {count} 个书签 */, { count: moved }))
  })
}
const browserOpen = ref(false)
const exportOptions = [
  { label: t('bookmarkExportHtml' /* i18n: 导出 HTML（浏览器通用） */), key: 'html' },
  { label: t('bookmarkExportJson' /* i18n: 导出 JSON */), key: 'json' },
]
function onFolderSelect(keys: Array<string | number>): void {
  folder.value = keys.length ? String(keys[0]) : null
}
function edit(item?: Bookmark) {
  id.value = item?.id ?? null
  title.value = item?.title ?? ''
  url.value = item?.url ?? ''
  group.value = item?.folder ?? folder.value ?? ''
  show.value = true
}
async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  try {
    await action()
  } catch (e) {
    message.error(e instanceof Error ? e.message : t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
async function visit(link: string) {
  await run(async () => {
    const result = await window.electron.openExternal(link)
    if (!result.ok) throw new Error(result.message)
  })
}
function pickImport() {
  fileInput.value?.click()
}
async function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  await run(async () => {
    const text = await file.text()
    const items = parseBookmarkFile(text, file.name)
    if (!items.length) {
      message.warning(t('bookmarkImportEmpty' /* i18n: 没有找到可导入的书签 */))
      return
    }
    const result = await importMany(items)
    message.success(
      t('bookmarkImported' /* i18n: 导入完成：新增 {added}，跳过 {skipped} */, {
        added: result.added,
        skipped: result.skipped,
      }),
    )
    await refresh()
  })
}
function exportAs(kind: string) {
  const rows = filtered.value.map((item) => ({
    title: item.title,
    url: item.url,
    folder: item.folder,
  }))
  const content = kind === 'json' ? toBookmarkJson(rows) : toNetscapeHtml(rows)
  const type = kind === 'json' ? 'application/json' : 'text/html'
  const blob = new Blob([content], { type: `${type};charset=utf-8` })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = kind === 'json' ? 'bookmarks.json' : 'bookmarks.html'
  link.click()
  URL.revokeObjectURL(link.href)
}
async function submit() {
  let valid = false
  try {
    const u = new URL(url.value)
    valid = (u.protocol === 'https:' || u.protocol === 'http:') && !u.username && !u.password
  } catch {
    /* invalid URL */
  }
  if (!valid) {
    message.warning(t('bookmarkUrlRule' /* i18n: 请输入不含账号密码的 HTTP(S) 网址 */))
    return
  }
  await save(id.value, {
    title: title.value.trim(),
    url: url.value.trim(),
    folder: group.value.trim(),
  })
  show.value = false
}
async function openBrowserImport(): Promise<void> {
  browserOpen.value = true
}

onMounted(() => run(refresh))
</script>
<style src="../../assets/workspace-page.css"></style>
<style scoped lang="less">
.bookmarks-layout {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.bookmarks-side {
  display: flex;
  flex-direction: column;
  gap: 8px;
  position: sticky;
  top: 12px;
}
.bookmarks-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bookmark-select {
  margin-right: 8px;
}

.bookmarks-row__title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.bookmarks-tree-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.bookmarks-tree-icon {
  width: 16px;
  text-align: center;
  font-size: var(--sm-font-sm);
  line-height: 1;
}

.bookmarks-tree-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
