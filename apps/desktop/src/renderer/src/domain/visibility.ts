/**
 * 分区可见性纯函数。隐藏清单来自 sectionVisibility store（设置 → 界面可改）。
 * 规则：命中菜单/路由/导入/首页；只影响入口，不改资源与 API。
 * 首页 `/` 不可隐藏；未知 path 忽略。
 */

/** 路由 path 是否命中隐藏分区（精确命中或子路径前缀）。 */
export function isSectionHidden(path: string, hiddenSections: readonly string[]): boolean {
  if (!path || path === '/') return false
  const candidate = path.startsWith('/library/') ? `/${path.split('/')[2] ?? ''}` : path
  return hiddenSections.some((key) => {
    if (!key || key === '/') return false
    const section = key.endsWith('/') ? key.slice(0, -1) : key
    return candidate === section || candidate.startsWith(`${section}/`)
  })
}
