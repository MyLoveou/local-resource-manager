<template>
  <main class="workspace-page">
    <h1>{{ t('webBookmarks' /* i18n: 书签管理 */) }}</h1>
    <n-space>
      <n-input
        v-model:value="query"
        clearable
        :placeholder="t('bookmarkSearch' /* i18n: 搜索标题、网址或分组 */)"
      />
      <n-select
        v-model:value="folder"
        style="min-width: 150px"
        clearable
        :options="folders"
        :placeholder="t('bookmarkGroups' /* i18n: 所有分组 */)"
      />
      <n-button type="primary" @click="edit()">
        {{ t('bookmarkAdd' /* i18n: 添加书签 */) }}
      </n-button>
    </n-space>
    <n-list v-if="filtered.length" bordered>
      <n-list-item v-for="item in filtered" :key="item.id">
        <strong>{{ item.title }}</strong>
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
  </main>
</template>
<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  NButton,
  NInput,
  NList,
  NListItem,
  NSpace,
  NTag,
  NSelect,
  NEmpty,
  NPopconfirm,
  NModal,
  useMessage,
} from 'naive-ui'
import { useBookmarks, type Bookmark } from '@/hooks/useBookmarks'
const { t } = useI18n(),
  message = useMessage()
const { query, folder, folders, filtered, refresh, save, remove } = useBookmarks()
const show = ref(false),
  busy = ref(false),
  id = ref<number | null>(null),
  title = ref(''),
  url = ref(''),
  group = ref('')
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
async function submit() {
  let valid = false
  try {
    const u = new URL(url.value)
    valid = u.protocol === 'https:' && !u.username && !u.password
  } catch {
    /* invalid URL */
  }
  if (!valid) {
    message.warning(t('bookmarkUrlRule' /* i18n: 请输入不含账号密码的 HTTPS 网址 */))
    return
  }
  await save(id.value, {
    title: title.value.trim(),
    url: url.value.trim(),
    folder: group.value.trim(),
  })
  show.value = false
}
onMounted(() => run(refresh))
</script>
<style src="../../assets/workspace-page.css"></style>
