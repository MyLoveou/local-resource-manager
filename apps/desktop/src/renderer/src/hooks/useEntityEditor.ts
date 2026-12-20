/**
 * 角色 / 扮演者编辑器的表单状态与保存逻辑。
 *
 * 两者同构（人物没有「所属作品」字段、新建提示文案不同），差异用 kind 分支；
 * HTTP 依赖收在 hooks 层，避免 components 直接依赖 infrastructure。
 */
import { computed, ref } from 'vue'
import { notify } from '@/application/notify'
import {
  createCharacter,
  createPerson,
  getResources,
  patchCharacter,
  patchPerson,
} from '@/infrastructure/http'
import { t } from '@/i18n'
import { isCollectionCard } from '@/domain/collection'
import type { Character, CharacterInput, Person, PersonInput, ResourcePageQuery } from '@/domain'

export type EntityKind = 'character' | 'person'

/** 角色 / 扮演者编辑器的共同字段 */
export interface EntityDraft {
  id?: number
  name?: string
  aliases?: string[]
  description?: string | null
  coverResourceId?: number | null
  workName?: string | null
}

/** 按 kind 分支的 i18n key 表 */
export const ENTITY_COPY = {
  character: {
    editTitle: 'editCharacter' /* i18n: 编辑角色 */,
    createTitle: 'newCharacter' /* i18n: 新建角色 */,
    name: 'characterName' /* i18n: 角色名 */,
    saved: 'characterSaved' /* i18n: 角色已保存 */,
    created: 'characterCreated' /* i18n: 角色已创建 */,
    error: 'saveCharacter' /* i18n: 保存角色 */,
  },
  person: {
    editTitle: 'editActor' /* i18n: 编辑扮演者 */,
    createTitle: 'newActor' /* i18n: 新建扮演者 */,
    name: 'actorName' /* i18n: 扮演者名称 */,
    saved: 'actorSaved' /* i18n: 扮演者已保存 */,
    created: 'actorCreated' /* i18n: 扮演者已创建 */,
    error: 'saveActor' /* i18n: 保存扮演者 */,
  },
} as const

export interface EntityEditorFormOptions {
  /** 静态类型（薄封装固定传入），不随 render 变化 */
  kind: EntityKind
  /** 当前编辑对象；用读取函数保证每次打开弹窗都拿到最新值 */
  entity?: () => EntityDraft | null
}

function splitAliases(value: string): string[] {
  return value
    .split(/[,，、]/)
    .map((item) => item.trim())
    .filter(Boolean)
}

export function useEntityEditorForm(options: EntityEditorFormOptions) {
  const kind = options.kind
  const copy = ENTITY_COPY[kind]
  const readEntity = (): EntityDraft | null => options.entity?.() ?? null

  const name = ref('')
  const workName = ref('')
  const aliasesText = ref('')
  const description = ref('')
  const coverResourceId = ref<number | null>(null)
  const coverOptions = ref<
    {
      label: string
      value: number
    }[]
  >([])
  const busy = ref(false)
  const isCharacter = kind === 'character'
  const isEditing = computed(() => Boolean(readEntity()))

  function reset(): void {
    const current = readEntity()
    name.value = current?.name ?? ''
    workName.value = current?.workName ?? ''
    aliasesText.value = (current?.aliases ?? []).join(', ')
    description.value = current?.description ?? ''
    coverResourceId.value = current?.coverResourceId ?? null
  }

  async function loadCoverOptions(): Promise<void> {
    const id = readEntity()?.id
    if (id === undefined) {
      coverOptions.value = []
      return
    }
    // 关联资源查询条件随实体类型切换，其余参数不变
    const scope: ResourcePageQuery = isCharacter ? { characterIds: [id] } : { personIds: [id] }
    try {
      const page = await getResources({
        ...scope,
        status: 'active',
        limit: 80,
      })
      coverOptions.value = page.items.flatMap((item) =>
        isCollectionCard(item) || item.id === undefined
          ? []
          : [
              {
                label:
                  item.title ||
                  t('resourceName1' /* i18n: 资源 {name1} */, {
                    name1: item.id,
                  }),
                value: item.id,
              },
            ],
      )
    } catch {
      coverOptions.value = []
    }
  }

  async function saveCharacter(title: string): Promise<Character> {
    const body: CharacterInput = {
      name: title,
      workName: workName.value.trim() || null,
      description: description.value.trim() || null,
      coverResourceId: coverResourceId.value,
      aliases: splitAliases(aliasesText.value),
    }
    const id = readEntity()?.id
    return id === undefined ? createCharacter(body) : patchCharacter(id, body)
  }

  async function savePerson(title: string): Promise<Person> {
    const body: PersonInput = {
      name: title,
      description: description.value.trim() || null,
      coverResourceId: coverResourceId.value,
      aliases: splitAliases(aliasesText.value),
    }
    const id = readEntity()?.id
    return id === undefined ? createPerson(body) : patchPerson(id, body)
  }

  /** 保存并返回新实体；名称为空或请求失败时返回 null（失败已弹提示） */
  async function save(): Promise<Character | Person | null> {
    const title = name.value.trim()
    if (!title) return null
    const editing = isEditing.value
    busy.value = true
    try {
      const saved = isCharacter ? await saveCharacter(title) : await savePerson(title)
      notify.toast.success(t(editing ? copy.saved : copy.created))
      return saved
    } catch (error) {
      notify.fromError(error, {
        context: t(copy.error),
      })
      return null
    } finally {
      busy.value = false
    }
  }

  return {
    name,
    workName,
    aliasesText,
    description,
    coverResourceId,
    coverOptions,
    busy,
    isCharacter,
    isEditing,
    reset,
    loadCoverOptions,
    save,
  }
}
