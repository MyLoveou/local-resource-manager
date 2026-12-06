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
        <n-space v-if="folder" vertical size="small">
          <n-button size="tiny" @click="startRenameGroup">
            {{ t('renameGroup' /* i18n: 重命名分组 */) }}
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
          <n-button :loading="sourceBusy" @click="openBrowserImport">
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
          <input
            ref="fileInput"
            type="file"
            accept=".html,.htm,.json,text/html,application/json"
            hidden
            @change="onFileChange"
          />
        </n-space>
        <n-list v-if="filtered.length" bordered>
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
    <n-modal
      v-model:show="browserOpen"
      preset="card"
      style="width: min(560px, 92vw)"
      :title="t('browserImport' /* i18n: 从浏览器导入 */)"
    >
      <p class="workspace-excerpt">
        {{
          t(
            'browserImportHint' /* i18n: 直接读取本机 Chrome、Edge、Firefox 的书签，不会修改浏览器数据。 */,
          )
        }}
      </p>
      <n-list v-if="browserSources.length" bordered>
        <n-list-item v-for="source in browserSources" :key="source.id">
          <strong>{{ source.browser }}</strong>
          <span class="workspace-excerpt"> · {{ source.profile }}</span>
          <template #suffix>
            <n-space>
              <span class="sm-hint">{{ source.count }}</span>
              <n-button
                size="small"
                type="primary"
                :loading="importingSource === source.id"
                @click="runBrowserImport(source.id)"
              >
                {{ t('import' /* i18n: 导入 */) }}
              </n-button>
            </n-space>
          </template>
        </n-list-item>
      </n-list>
      <n-empty
        v-else
        :description="t('browserImportEmpty' /* i18n: 没有找到可读取的浏览器书签 */)"
      />
    </n-modal>
  </main>
</template>
<script setup lang="ts">
import { computed, ref, watch, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  NButton,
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
const { t } = useI18n(),
  message = useMessage()
const {
  query,
  folder,
  folderTree,
  filtered,
  refresh,
  save,
  remove,
  removeMany,
  renameGroup,
  removeGroup,
  importMany,
  browserSources: loadBrowserSources,
  importFromBrowser,
} = useBookmarks()
const show = ref(false),
  busy = ref(false),
  id = ref<number | null>(null),
  title = ref(''),
  url = ref(''),
  group = ref(''),
  fileInput = ref<HTMLInputElement | null>(null)
const selected = ref<number[]>([])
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
const browserOpen = ref(false)
const browserSources = ref<{ id: string; browser: string; profile: string; count: number }[]>([])
const sourceBusy = ref(false)
const importingSource = ref('')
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
  sourceBusy.value = true
  try {
    browserSources.value = await loadBrowserSources()
  } catch (error) {
    message.error(
      error instanceof Error ? error.message : t('operationFailed' /* i18n: 操作失败 */),
    )
  } finally {
    sourceBusy.value = false
  }
}

async function runBrowserImport(sourceId: string): Promise<void> {
  if (importingSource.value) return
  importingSource.value = sourceId
  try {
    const result = await importFromBrowser(sourceId)
    message.success(
      t('bookmarkImported' /* i18n: 导入完成：新增 {added}，跳过 {skipped} */, {
        added: result.added,
        skipped: result.skipped,
      }),
    )
  } catch (error) {
    message.error(
      error instanceof Error ? error.message : t('operationFailed' /* i18n: 操作失败 */),
    )
  } finally {
    importingSource.value = ''
  }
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
</style>
