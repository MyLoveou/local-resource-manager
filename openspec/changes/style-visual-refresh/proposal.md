# 界面视觉与组件样式刷新

## Why

当前界面已有语义令牌和三栏骨架，但高频控件仍大量沿用 Naive UI 默认外观：按钮、输入、下拉、菜单、标签、弹窗、卡片之间缺少统一的尺寸、层级和状态语言，长时间浏览时显得像一组默认组件拼在一起。方向 A「编目台」希望让内容像被一束安静的光照着，工具像桌边的编目卡。

## What Changes

- 在现有 `tokens.css` 与 `ui/theme/` 上建立「编目台」浅色/深色语义令牌：暖中性纸底、墨色文字、钴蓝索引、细线分层。
- 扩展 Naive `themeOverrides`，统一 common、Button、Input、Select、Menu、Tabs、Card、Modal、Popover、Tag、Checkbox、Pagination、Tree、Empty、Alert 的高度、圆角、色阶与状态。
- 新增少量壳层结构类（工具行、筛选条、信息栏、索引号），不引入 UI kit。
- 调整 AppShell、ToolBar、MenuBar、BrowseControls、ResourceBrowser、Card、InfoPanel 等代表界面。
- 保留现有三栏结构、路由与业务行为；不改信息架构。

## Capabilities

### New Capabilities

- `ui.visual-language`：编目台浅/深语义令牌、字体/间距/圆角基线与 Naive 组件映射。
- `ui.resource-card`：资源卡片的封面比例、信息区、选中/悬停/焦点状态与索引号。
- `ui.shell-chrome`：工具行、筛选条、导航、信息栏的统一高度与分层。

### Modified Capabilities

无。

## Impact

- 前端样式与展示层组件；无后端、无数据迁移、无新依赖。
- 风险：暗色对比度、卡片信息区高度与虚拟网格估算、信息栏 300px 下长文本换行。
- 验证：`pnpm --filter desktop typecheck`、`build`、`pnpm check:desktop`；真实窗口视觉走查需在可启动 Electron GUI 的环境补做。
