/** 资源卡右键菜单的纯判定：哪些场景可弹、弹出哪些动作。 */
export type ResourceMenuAction = 'open' | 'reveal' | 'edit' | 'trash' | 'restore' | 'purge'

export interface ResourceMenuContext {
  /** 合集卡不是资源，不进入资源动作。 */
  isCollection: boolean
  isTrash: boolean
  isPrivate: boolean
  batchMode: boolean
}

export interface ContextMenuItem {
  key: string
  label: string
  disabled?: boolean
  /** 破坏性动作使用危险色。 */
  danger?: boolean
}

/**
 * 批量模式沿用专用批量条，隐私库没有单条删除语义，二者都不接管右键。
 * 回收站只允许恢复与彻底删除；其他正常资源提供打开、定位、编辑、软删。
 */
export function resourceMenuActions(context: ResourceMenuContext): ResourceMenuAction[] {
  if (context.isCollection || context.isPrivate || context.batchMode) return []
  if (context.isTrash) return ['restore', 'purge']
  return ['open', 'reveal', 'edit', 'trash']
}

/** 右键未选中的卡片时先切换单选；已选中的卡片保持当前选择。 */
export function shouldSelectOnContextMenu(selectedId: number | null, targetId: number): boolean {
  return selectedId !== targetId
}
