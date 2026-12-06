# ui-visual-refresh · handoff

状态：视觉待确认
分支：`design/style-refresh`
更新时间：2026-12-06

## 已做

- 从 master `11aa5eb` 切出 `design/style-refresh`，仅写设计文档，未改业务代码。
- 读完 `docs/UI/design-system.md`、`docs/UI/README.md`、`facts.md`、`decisions.md`，并检查 AppShell、MenuBar、ToolBar、ResourceBrowser、BrowseControls、App.vue、tokens.css、applyTheme.ts。
- 产出：
  - `需求.md`：范围、原则、V1–V8 验收、开放问题。
  - `设计.md`：3 个方向卡、推荐 A、组件规范、Naive 映射、迁移顺序、风险。
  - `方向预览.html`：同一套三栏骨架的 A/B/C 可视化对比，可在浏览器切换。

## 当前结论

- 推荐 **A · 编目台**：暖中性纸底 + 墨色文字 + 钴蓝索引；32/44/56 基线；细线分层；选中 2px 左缘 + 索引号。
- B · 暗房仪器、C · 纸本索引作为对比方向保留，不并行走三套实现。
- 方向未获用户确认，未进入 `project-spec-style`。

## 下一步

1. 用户确认 A（或指定修改/选择 B/C）。
2. 进入 `project-spec-style`：
   - `tokens.css` 补齐浅/深两套语义令牌；
   - 拆分 `ui/theme/` 的 common 与组件 overrides；
   - 新建少量壳层结构类；
   - 首页 → 资源库 → 信息栏 → 设置/导入 逐页落地；
   - 截图 + 键盘/对比度走查。
3. `pnpm check:desktop`、build，提交实施分支。

## 注意

- 方向预览是设计稿，不是产品页面；不要把它当业务代码。
- 现有 `docs/UI/design-system.md` 的五条原则继续有效；本次是细化，不是推翻。
- 设计文档里的参考色值来自公开拆解，落地前需以真实画面复核。
