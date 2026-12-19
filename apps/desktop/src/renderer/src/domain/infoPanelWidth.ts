/** 元数据（信息）面板宽度约束；纯函数便于测试。 */
export const INFO_PANEL_DEFAULT_WIDTH = 300
export const INFO_PANEL_MIN_WIDTH = 260
export const INFO_PANEL_MAX_WIDTH = 720
export const INFO_PANEL_KEYBOARD_STEP = 16
/** 给侧栏 + 主内容区预留的最小空间。 */
export const INFO_PANEL_RESERVED_WIDTH = 600

export function infoPanelMaxWidth(viewportWidth: number): number {
  if (!Number.isFinite(viewportWidth)) return INFO_PANEL_MAX_WIDTH
  return Math.max(
    INFO_PANEL_MIN_WIDTH,
    Math.min(INFO_PANEL_MAX_WIDTH, Math.floor(viewportWidth - INFO_PANEL_RESERVED_WIDTH)),
  )
}

export function clampInfoPanelWidth(width: number, viewportWidth: number): number {
  const max = infoPanelMaxWidth(viewportWidth)
  if (!Number.isFinite(width))
    return Math.max(INFO_PANEL_MIN_WIDTH, Math.min(INFO_PANEL_DEFAULT_WIDTH, max))
  return Math.min(Math.max(Math.round(width), INFO_PANEL_MIN_WIDTH), max)
}
