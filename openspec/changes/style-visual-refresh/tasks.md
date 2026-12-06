# Tasks

## 1. 基础令牌与主题

- [x] 1.1 在 `tokens.css`、`ui/themes/default.css`、`ui/themes/dark.css` 建立编目台浅/深语义色、hover/pressed、阴影与 22px 标题字号
- [x] 1.2 扩展 `ui/theme/applyTheme.ts` 的 common 与高频组件 Naive overrides
- [x] 1.3 新增 `ui/styles/components.css` 并在 `main.ts` 引入；同步 `global.css` 字体、焦点与页标题

## 2. 代表界面

- [x] 2.1 AppShell、ToolBar、MenuBar 按 48/200 基线与选中左缘调整
- [x] 2.2 BrowseControls、LibraryWorkspace、ResourceBrowser、VirtualGrid 按筛选条 44 与 5 列网格调整
- [x] 2.3 Card 改为自绘按钮：1px 边框、3:4 封面、选中左缘 + primary-soft、键盘焦点
- [x] 2.4 InfoPanel 300px、tabs 34、正文 12/1.5；Detail tab 分区标题与元数据行对齐

## 3. 文档与门禁

- [x] 3.1 重写 `docs/UI/design-system.md`，记录决策 `D-20261206-05`
- [x] 3.2 更新 `需求.md`、`设计.md`、`handoff.md` 状态
- [ ] 3.3 真实窗口截图与浅/深色、1280×800 走查（当前环境无法启动 Electron，待补）
- [ ] 3.4 运行 `pnpm check:desktop`，修复 lint/i18n/import-boundaries 与测试
- [ ] 3.5 运行 `pnpm --filter desktop build` 并提交实施分支
