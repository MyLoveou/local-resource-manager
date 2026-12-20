# ui-visual-refresh · handoff

状态：方向 A 实施中（基础层与代表界面已落地）
分支：`design/style-refresh`
更新时间：2026-12-06

## 已做

- 从 master `11aa5eb` 切出 `design/style-refresh`。
- 读完 `docs/UI/design-system.md`、`docs/UI/README.md`、`facts.md`、`decisions.md`，并检查 AppShell、MenuBar、ToolBar、ResourceBrowser、BrowseControls、App.vue、tokens.css、applyTheme.ts。
- 产出：
  - `需求.md`：范围、原则、V1–V8 验收、开放问题。
  - `设计.md`：3 个方向卡、推荐 A、组件规范、Naive 映射、迁移顺序、风险。
  - `方向预览.html`：同一套三栏骨架的 A/B/C 可视化对比，可在浏览器切换。
- 方向 A 已确认，完成第一轮实施：
  - `tokens.css` / 默认与深色主题补齐 A 语义色、hover/pressed、阴影、22px 标题字号。
  - `applyTheme.ts` 扩展 common 与 Button/Input/Select/Menu/Tabs/Card/Modal/Popover/Tooltip/Tag/Checkbox/Pagination/Tree/Empty/Alert overrides。
  - 新增 `ui/styles/components.css` 结构类；`global.css` 字体/焦点/页标题同步。
  - AppShell、ToolBar、MenuBar、BrowseControls、LibraryWorkspace、ResourceBrowser、Card、VirtualGrid、CategoryTreePanel、InfoPanel、InfoPanelDetailTab 已按 A 调整。
  - `docs/UI/design-system.md` 重写为编目台规范；`decisions.md` 增加 D-20261206-05。

## 当前结论

- 采用 **A · 编目台**：暖中性纸底 + 墨色文字 + 钴蓝索引；48/44/300/200 基线；细线分层；选中 2px 左缘 + 索引号。
- B · 暗房仪器、C · 纸本索引作为对比方向保留，不并行走三套实现。
- `pnpm --filter desktop typecheck`、`build` 通过；`check:design-tokens`、`check:file-size`、`check:sfc-blocks` 通过。

## 未完成 / 风险

- 未能取得真实窗口截图：本会话启动 Electron GUI 进程被环境拦截（`electron.exe --version` 也直接退出），Playwright `_electron.launch` 报 `Process failed to launch!`。当前以 `方向预览.html` 与构建结果作为视觉证据，需在有桌面会话的环境补 `impl-home.png` / `impl-library.png`。
- 仍需跑完整 `pnpm check:desktop`，确认 lint/i18n/import-boundaries/测试全绿后提交。

## 下一步

1. 跑 `pnpm check:desktop`，修剩余门禁。
2. 有桌面会话时启动应用，按 `设计.md` 的走查项检查首页、资源库、信息栏、设置。
3. 提交实施分支；后续按 `设计.md` 迁移顺序覆盖设置、导入、监控页。
