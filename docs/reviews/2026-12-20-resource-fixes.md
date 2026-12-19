# 2026-12-20 资源管理五项修复（仅修复，不发版）

版本基线：v1.0.3（HEAD c6800ed）之后的未发布修复。

## 1) 无法批量对资源进行分类

- 根因：batch7 把「设置分类」菜单项按 `batchActionAvailability(batchTypes).categories` 门控（要求实际选中类型恰好 1 种）。该派生值在部分选择/筛选刷新时序下会变成多类型或空值，导致同类型图片也看不到入口；`onOrganizeSelect` 因此不会打开 `BatchModals`，日志中没有任何 batch 请求。
- 修复：`ToolBar/index.vue` 不再隐藏 categories 入口；`batchCategoryType` 优先取实际选中的首个类型，否则退回当前路由类型。`scrape` 的门控保留。后端 `batch add_categories/remove_categories` 原本可用（已有测试）。
- 验证：`tests/test_library_workspace.py::test_batch_add_and_remove_categories` 通过。

## 2) 手动修改分类后没有立即刷新

- 根因：`useInfoPanelDraft.persist()` 只 `invalidate({categories:[type], tags:true, home:true})`；列表 `resources` 未失效，`patchedResource` 只原地替换行 → 在「未分类 / 某分类」筛选下，已经不属于该筛选的资源仍留在列表里。
- 修复：保存前比较旧/新 categoryIds；只在分类发生变化时追加 `resources: [patched.type]`，触发 `useResourcePage` 重取当前第一页，其它编辑保持原地刷新、不闪烁。
- 验证：桌面 typecheck / tests 通过。

## 3) 游戏、AV 等没有开放导入

- 根因：`sectionVisibility` 默认 `hiddenTypes = ['av', 'game', 'model']`（并持久化到 localStorage）；`ImportWizard` 按 `isTypeVisible` 过滤类型卡片，所以默认导入向导不显示这些类型。日志显示用户已能进入 `/library/game`、`/library/av`（已手动开启这些区块）。
- 修复：默认 `hiddenTypes = []`、`reset()` 也恢复全部可见；增加 `visibilitySchema: 2` 迁移，旧持久化状态把旧默认隐藏过的 `av/game/model/comic` 放出来，用户隐藏的其他类型保留（`domain/visibility.ts` + 3 条单测）。
- 影响：游戏/AV 的类型卡片重新出现在导入向导；老用户 localStorage 在 store 水合前自动迁移，不需要手动清缓存。

## 4) AV 磁力字段（多条 + 复制）

- 后端：`ResourcePatch` 新增 `magnets: list[str] | None`，Pydantic 校验：每行 trim、忽略空行、去重、仅允许 `magnet:?` 前缀、单条 ≤4096、最多 100 条；写入 `Resource.extra["magnets"]`（无新表/无新接口）；仅允许 AV，其它类型 422。空/未变化的其它 PATCH 不会丢 extra 其他键。读回随 Resource.extra 返回。
- 前端：`MetadataDraft.magnetsText`（一行一条）+ `domain/avMagnets.ts` 纯函数；`AvMetadataPanel` 增加「磁力链接」区：编辑磁力 textarea、每条磁力独立「复制磁力」按钮（navigator.clipboard + copied/copyFailed toast）、空态提示。底部「保存」走既有 `persist()`，dirty 快照包含磁力文本。
- 验证：`tests/test_library_workspace.py::test_av_patch_saves_multiple_magnets_in_extra` 覆盖多磁力/空白/去重、普通 PATCH 保留、非 AV 422、非法链接 422；前端 `avMagnets.test.ts` 覆盖草稿规范化/extra 读取。

## 5) 元数据面板不能拖动调宽

- 根因：`.info-panel` 硬编码 `flex: 0 0 300px` + `max-width: 300px`，没有 handle。
- 修复：新增 `hooks/useInfoPanelWidth.ts`：左缘 6px handle 指针拖动（pointer capture）、方向键 ←/→ 每次 16px、Home/End 最小/最大、窗口 resize 重新夹取；宽度 localStorage `sm.infoPanelWidth` 记忆；夹在 260..720 且随视口给主区留 600px（`domain/infoPanelWidth.ts`）。`InfoPanel/index.vue` 的 aside 用内联 width/flexBasis + `role=separator` ARIA 属性。拆出 hook 保持文件 ≤500 行门禁。
- 验证：`infoPanelWidth.test.ts` 3 条；check:desktop 通过。

## 门禁

- `pnpm check:desktop` → **216 tests passed**；typecheck、lint、file-size、design-tokens、encoding、unverified、import-boundaries、i18n、openapi:check 全部通过。
- 后端 `pytest tests/test_library_workspace.py tests/test_av_metadata.py tests/test_batch_cross_type.py tests/test_db_migration_transaction.py -q` → **37 passed**；`compileall app` 通过；完整后端全量 → **1136 passed, 1 skipped, 154 subtests passed**（764s，16 warnings）。
- 验证限制：当前会话 Computer Use 权限申请超时，未在实机界面上手验拖动/复制/导入弹窗；以上为代码、单测与门禁验证。
- 按用户要求：**未 bump 版本、未打 tag、未发版**。
