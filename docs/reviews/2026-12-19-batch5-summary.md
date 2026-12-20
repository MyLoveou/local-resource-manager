# 2026-12-19 批 5：全面审查「大头」修复汇总

> 基线：批 4 提交 `1a43383`（backend）、`f2c8026`（desktop）、`d5be6fa`（docs）。
> 范围：2026-12-12 审查仍未修的 Medium 主体（安全、后端正确性、搜索/启动/地图性能、前端质量）。
> 未含：F13 后端分层大重构、F7 新安装包重出与签名、下文「仍未做」列出的项。

## 1. 安全（03 报告）

| 项 | 结果 |
|---|---|
| M-3 mikan 可配置 base URL 可 SSRF | `mikan.py` 每次请求前 `validate_http_url(mikan_base_url())`，自建 client `follow_redirects=False`，手动跟随最多 5 跳且每跳重新校验；设置保存/导入 `_assert_http_url` 走同一校验；`ssrf._blocked_ip` 改为 `not ip.is_global`；书签图标 `_is_public_host` 同步。新 `tests/test_mikan_ssrf.py`（4）与 `test_ssrf.py` |
| M-4 更新通道缺签名校验 | 新增 `main/infrastructure/services/updatePolicy.ts`：`UPDATE_FEED_URL` 仅 https、禁 URL 账号、需 `UPDATE_FEED_URL_ALLOW_CUSTOM=1`；安装版启动/检查时读 `resourcesPath/app-update.yml`，无 `publisherName` → fail-closed，不配置/不调用 autoUpdater 并提示手动下载；`electron-builder.yml` 加 `win.verifyUpdateCodeSignature: true`。未写死 publisherName（证书主体未配；签好后由 builder 自动写）。7 个 updatePolicy 单测 |
| L-3 数据目录迁移丢 `.secrets.key` | `settings/application/relocate.py` 的 `DATA_FILES` 加入 `.secrets.key`（复制并计入字节）+ 回归测试 |
| 其余 Low | 未做：L-1 token 可见于渲染进程、L-4 导出明文凭证、L-5 proxy-image 鉴权、L-8 sandbox:false、L-9 CSP unsafe-eval；DNS rebinding/TOCTOU 未处理 |

**注意**：无签名证书时，新安装包缺 `publisherName` 会停用自动更新（UI 提示手动从发布页下载）——有意的 fail-closed；配好证书后 builder 自动写 `publisherName`，需用真实安装包验证一次。本轮未跑 electron-builder。

## 2. 后端正确性（02 报告 M1–M7）

- M1 `scrape/application/jobs.py` `finish_search` 异常分支：先 rollback 并重读 job，仅仍非终态才 fail/save（不再 InvalidStateError）。
- M2 `shared/tasks.py` `_set_terminal`：finish/fail/cancel 统一 `WHERE state IN ('queued','running')`，rowcount≠1 rollback+warning；取消边界写 cancelled，晚到 finish 不覆盖。
- M3 复查：批次 1 的 `_discard_failed` 已清理，补「重试 4 次 OperationalError 后 package.root/staging 空、资源 0」回归测试。
- M4 `settings/application/restore.py`：`_extract_all` 逐成员流式读、按实际写出字节累计（伪造 file_size 不生效，超限 SettingsError 413 并清 pending）；回滚用 `library_started/moved_library/db_started` 判定清理半拷贝目录；`_update_library_setting` 提前到 copytree 之前。**未动**已批 4 修过的 `game_restore.py`。
- M5 新迁移 `shared/db/migrations/0081_game_sessions_open_unique.sql`：关掉老库重复开放会话（保留 id 最大）后建部分唯一索引；`start_game` / `_detect_external` 捕获 IntegrityError 回滚并复用开放会话。
- M6 `scrape/application/queue.py` `_worker_main`：worker 启动先 `recover_unfinished()` 再进循环（补捞冷启动窗口落库的 queued）。
- M7 删除 `KIND_COVER`；`recover_on_startup` 不再补 cover，历史 cover queued/running/interrupted 置 cancelled。

全量：**1003 passed, 1 skipped, 90 subtests passed**（594.77s；含下面性能/安全的改动）。

## 3. 性能（04 报告）

### M1 搜索集合化（`resource_query.py`, `repositories_resources.py` → 抽 `repositories_resource_listing.py`）
- `_search_filter` 改为 `resources.id IN (_search_hit_ids(q))`；`_search_hit_ids` = FTS文本 / 分类 / 标签 / 文件 四路 `UNION ALL`，一次求值。短词仍 LIKE，语义逐条保留。
- 50k 合成库：搜索 `keyword` 仅分页 **1490 → 58.8ms（25.4×）**；含 total 1757 → 123.5ms；类型过滤 image+q 59ms。
- 新 `tests/test_search_equivalence.py`：40 查询对照旧语义（id 集合/count/keyset 顺序/隐私/回收站）。

### M2 列表（`useResourcePage.ts`, `ResourceBrowser`）
- 首屏/刷新固定 `includeTotal:false`；渲染后用独立 AbortController + 单独 `totalGeneration` 延迟取 total；空态条件改为 `!loading && items.length===0 && (total===0 || !hasMore)`。后端默认不变。
- `sort=size` 改为 `GROUP BY resource_id` 一次预聚合 LEFT JOIN（不再 3 次相关 SUM 子查询）；**顺带修数值排序 keyset**：rating/size/width/height/duration/bitrate/pixelArea/resolution/pageCount/episodeCount 的字符串游标比较前转数字（否则 SQLite 存储类顺序会重复页）。
- type=image 首屏 153 → 84.8ms；`sort=size` 159.5 → 141.5ms。未加 size_bytes 冗余列/无迁移。
- 残留：混排 keyset 仍 union_all 全量排序（~0.5s）；仅 size 做了预聚合；隐私 CTE 仍逐命中行相关子查询。

### M4 冷启动加载页（`main/index.ts`, `mainWindow.ts`, `startup/splash.ts`, `services/health.ts`, preload）
- whenReady 后立刻开窗显示自包含 data: 加载页（`show:false` + ready-to-show），后台 `startServices()` 完成后再同一窗口 `loadRenderer`；启动失败/超时在窗口内 `role=alert` 可读错误 + 重试按钮（`app:startup-retry` 仅 failed 态接受）。
- 连接信息改为 preload `sendSync('app:get-backend-connection')` 取当前 {baseUrl,token}（原 argv 占位地址切页后失效的问题）；webPreferences 未动。
- 健康检查 100→200→300ms 退避（`BACKEND_HEALTH_INITIAL_INTERVAL` 可调），总 15s；`will-quit` 提前注册，启动期 abort 会 kill uvicorn。
- 新测试：splash 4 + health 4。残留：无迁移进度细分；restartServices 未接 AbortController。

### M7 城市索引（`domain/cityIndex.ts`, `PhotoMap`）
- 8° 经纬网格 + 逐圈方环扩张 + 精确下界剪枝；等价旧线性扫描（严格 `<`、order tie、NaN/极地/越界回退线性）。5 个等价测试（7,329 真实城市，0 mismatch）。
- 基准 5k 全球随机 428→52ms（8.3×），5k 城市附近 475→6.4ms（75×）；索引构建 2.3ms。PhotoMap Vue 875→855 行。

## 4. 前端质量（05 报告）

- **M-01 i18n 整句化**：`visionModelHint` / `mergeCharacterIntoHint` / `mergeCosplayerIntoHint` 整句带参数（zh/en），`itemCount` 合并重复 key；删 13 个旧片段 key；`i18nSentences.test.ts` 3 条（旧拼接结果一致）。
- **M-07 弹窗宽度三档**：tokens 新增 `--sm-dialog-width-sm/md/lg`（480/640/800）+ 全局 `.sm-dialog--sm/md/lg`；全量 45 个 n-modal（实测 16 种旧宽度）改 class（27 sm / 12 md / 6 lg，0 个内联宽度）；`docs/UI/design-system.md` 更新；`scripts/modal-widths.test.mjs` 2 条 AST 校验。
- **M-04 InfoPanel 契约**：新增 `ui/layouts/InfoPanel/types.ts` 分组 state/actions；三子面板 45 props/38 emits → 11 props/0 emits，Detail/Relation 补 `:key=resource.id`。
- **M-05 ComicReader**：抽 `hooks/useComicReader.ts`（294 行）+ `domain/comicReader.ts`（82）+ 6 单测；`views/ComicReader/index.vue` 741→524 行（check:file-size 253），模板不变只换两处赋值方法。
- **M-10 SettingsModal**：758→160 行；拆 `SettingsNav.vue`、`settingsSections.ts`（9 section 用 defineAsyncComponent）、`settingsNavigation.ts`（4 单测）、`ParseSettingsPanel.vue`、`UpdateSettingsPanel.vue`，逻辑入 `useSettingsSave/useSettingsUpdate/useSettingsView`；按 activeTab 动态渲染 + KeepAlive（非活动不实例化，9 个独立 chunk）；import-boundaries 基线收紧（SettingsModal 旧条目删除）。

## 5. 集成验证

- `pnpm check:desktop` exit 0：**165 tests / 165 pass**、typecheck/lint、encoding、i18n-usage、design-tokens、file-size、openapi check 17,512 行。
- `pnpm -C apps/desktop build` exit 0。
- 后端全量（集成后）**1003 passed / 1 skipped / 90 subtests / 16 warnings**（594.77s）。
- file-size 曾因 `repositories_resources.py` 1310>1279 失败：把 `list_with_sort_keys` 抽成 `ResourceListingMixin`（新 `repositories_resource_listing.py` 105 行；原文件 1226 行）后 `check:file-size` OK；相关 13 测试通过（包含在全量 1003 中）。
- Electron 运行时冒烟（2026-12-19 01:13）：应用正常启动（新启动流程）；Ctrl+K → 输入「设置」→ Enter → 设置弹窗打开（新设置导航/异步面板正常）；Esc 关闭；点侧栏「游戏」→ 选中 Sample Game 2026 → InfoPanel「存档与启动」正常渲染（空态 +「添加存档目录…」+ 折叠「手动输入」+ 工作目录选择器）。日志无 renderer error。未跑 Playwright e2e（新 smoke 仍未实跑）。

## 6. 仍未做（下一批候选）

- **F13 后端分层债**（library/api 直连 infra 的 33 文件、shared↔library 环、巨型类）——本轮未动。
- **F7/F15 发布**：electron-builder 新安装包未重出、签名未配、verify-release 全链路未对含 infra 新包实跑、e2e 未在 windows-latest 实跑。
- 安全 Low（见 §1）；更新通道真实签名安装包验证。
- 性能残留（见 §3 M1/M2）；PhotoTimeline 未拆。
- 原 07 报告里的功能缺口（F-05 两套 OCR 栈、F-08 首启种子、F-09 AV 批量、F-10 批量条、F-11 剧集级恢复、F-13 类型元数据门控一致性、F-14 UNVERIFIED 标记）未动。
- 候选功能（漫画自动拆章/页笔记等、游戏备份 staging 回滚/进度等）未动。
