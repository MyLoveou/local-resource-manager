# 2026-12-19 批 7：F13 分层/巨型类 + F7 发布实跑 + 安全 Low + 性能残留 + 07 功能缺口

> 基线：`bcb9d4b`（批 6 已提交）。本批完成了审查遗留的 F13 两大部分（门禁/循环、巨型类拆分）、F7/F15 实跑、安全 Low 全部点名项、性能三项残留、07 报告 7 项缺口。

## 1. F13 后端分层 / 巨型类

### 门禁扩面与循环收敛
- 新增 `tests/architecture_rules.py`：动态扫描全后端模块（ai/library/prompts/scrape/settings/tasks_api/shared）分层违规；`architecture_baseline.json` 改结构（layering + shared_reverse_imports，旧格式兼容）。新基线 **106 文件 / 171 条**（api 38/50、application 67/120、domain 0、application fastapi 0、sqlalchemy 存量 41）。
- `update_architecture_baseline.py`：默认 dry-run，`--update-baseline` 只许收紧、新增条目 exit 2；`--allow-new` 用于评审过的拆分迁移。
- CI `.github/workflows/check.yml` backend-contract mandatory 明确加入 `test_architecture_boundaries.py`、`test_import_graph.py`。
- watch_bridge.py/watch_manager.py 从 `shared/utils` 迁 `library/application/`；`WatchManager.set_catch_up_hook / schedule_catch_up` 由 main 注入，解除 settings↔watch_bridge 环。shared→library **4 文件/15 条 → 2 文件/3 条**；全 import SCC **6 个/19 文件 → 5 个/13 文件**，watch_bridge 不在任何环；顶层 import 0 环。
- library.application 的 privacy/workbench/video_naming 不再直连 settings.infrastructure，改走 `settings/application/kv.py`。
- **未做**：file_watcher/file_event_handler 对 library.domain 的依赖（保留基线）、shared/db/db.py 延迟 import、api/application 的存量 infra/sqlalchemy 直连（只冻结）、前端 H5。

### 巨型类拆分
- `library/application/use_cases.py` 825 → 80 行（薄 barrel，68 个顶层名称全量 re-export 兼容）：`library_query_service.py` 353、`library_maintenance.py` 235、`saved_view_service.py` 79、`collection_service.py` 166。AST 对照 33 个方法/函数 body 全等。
- `ai/application/service.py` 1000 → 83 行（`AIService` 仍为 SearchMixin + 5 个 mixin，方法签名/60 个顶层导出兼容）：`service_status.py` 286、`service_runtime.py` 135、`service_jobs.py` 118、`service_indexing.py` 143、`service_batch.py` 383。
- `import_service.py` 820 行**未拆**（事务边界强耦合，风险大于收益）；`search.py`/`repositories_resources.py` 等未动。file-size：软目标文件 7→5。

## 2. F7/F15 发布实跑

- **本地 Playwright Electron E2E**：`pnpm --filter desktop test:e2e` 首跑 12 passed / 1 failed（`workspaces.spec.ts` 仍点 UI 重构前的 `.menu-bar` 隐私库入口）；修选择器为 `.tool-bar__privacy` 后全量 **13 passed / 0 failed exit 0**（47s）。4 个 spec 的 UNVERIFIED 注释已按实测更新，todo 统计 17→13 条。
- **`pnpm release:win` 全链路 exit 0，984.7s**：
  - check:desktop 39.6s（199 tests）；backend pytest **1130 passed / 1 skipped / 154 subtests / 19 warnings**（717.7s）
  - electron-vite build；PyInstaller 冻结后端 58.6s；`verify-release --backend-only` PASS（infra 5 模块可 import、/health 200、DB 976KB）
  - electron-builder 101.9s（Electron 44.0.0 x64）；verify-release 全量 58.8s PASS。
- **新产物 `release/`（gitignore）**：
  - `local-resource-manager-0.4.4-win-x64-setup.exe` 272,229,783 B，SHA256 `d5724125f0171f26559996e1948c458a1ee02401954463a6579ad4bb980def64`
  - `…win-x64.zip` 353,689,292 B，SHA256 `d31b336d0955b5f1b928d102c96dfa1ae29e37c4bb579099524e48e1361b4da5`
  - latest.yml sha512 与重算一致；blockmap 12,996 块全匹配；NSIS 静默安装/卸载 OK、安装后后端 `--check-infra` OK（vendored, editable false）、Electron 冒烟 OK。
- **签名仍缺**：setup/主程序/后端 exe/ffprobe/elevate 全部 NotSigned；`app-update.yml` 无 `publisherName`；安装版启动日志 confirmed「auto-update disabled 当前安装未配置更新签名发布者」——批 5 的 fail-closed 生效，需手动从发布页下载。**真实签名包/自动更新换版未验证**；CI windows-latest e2e 未实跑（本机实跑而已）；HEAD 无 tag（tag↔版本校验仅 warn）。
- 副作用：verify-release Electron 冒烟未隔离真实数据根 `D:\Data\SourceManager`，启动安装版时自动备份 `library-20261219-190202.db` 并连接/迁移真实库；该脚本隔离缺陷记录为后续项。

## 3. 安全 Low（03 报告）

- **L-1**：移除两个窗口 `additionalArguments` 的 backend url/token；preload 删除 argv/env 回退，只走 sendSync IPC；services/index 不再写 proc env；build 产物无 `--backend-token`。**残余**：renderer 主世界仍需 window.electron.backend.token 才能直连 HTTP，未改 main 代理（设计内残余）。
- **L-8**：两窗口 `sandbox: true`（contextIsolation true 保留）；electron-log/preload 改为打包内联（preload 只剩 require('electron')）；进程 `process.platform/versions` 是 sandbox 允许子集。
- **L-9**：renderer CSP 去掉 `'unsafe-eval'`，保留 `'wasm-unsafe-eval'`（libass wasm）与 worker blob；新增 6 条静态 securityHardening 测试；第三方 Function 文本（lodash/epubjs）需运行时确认未触发（本机 e2e 13 通过、无 CSP 报错记录）。
- **L-4**：GET export 默认 secrets={}；POST /settings/export {passphrase≥8} 用 PBKDF2-HMAC-SHA256(390k)+Fernet 加密入库信封 secretsEncrypted；导入兼容旧明文/新加密，错口令在任何写入前 400；顺带修 export→import 被 exportedAt/envLocked 拒绝 422；UI 新增加密导出弹窗与导入口令流程。
- **L-5**：`/scrape/proxy-image` 移出豁免（只认 Bearer）；前端 `fetchScrapeImage` axios blob + `ScrapeProxyImage.vue`（经 `useScrapeProxyImage` hook）object URL/revoke；ScrapeApplyFields/CandidateList 替换。
- **L-7**：`resolve_public_addresses` 全量校验 is_global；新增 `shared/utils/safe_http.py` PinnedPublicNetworkBackend（连接层重解析校验并只连已校验 IP，SNI/Host 不变）；接入 mikan 与图片抓取逐跳重定向；**残余**：有代理时退回 httpx 代理客户端无法固定 IP；其他直接 httpx 模块未接；依赖 httpx 0.28 内部字段 `_pool._network_backend`。

## 4. 性能残留（04 报告）

- **混排 keyset**：`mixed_page_stmt` 把 (ts,rid,kind) 游标下推两支、各自 LIMIT+offset 后归并；新增迁移 `0083_resource_listing_keyset_indexes.sql` 两条索引 `resources(status,created_at,id)`、`collections(updated_at,id)`。50k 同库：混排 keyset 下一页 **60.88 → 4.47ms（13.6×）**；解锁加索引 17.31→4.27ms；首页含 total 58.6→44.1ms。
- **派生排序统一预聚合**：新 `resource_sort.py preaggregated_sort` 覆盖 size/width/height/duration/bitrate/takenAt/pixelArea/resolution/pageCount/episodeCount（files GROUP BY / episodes JOIN seasons）；image width 124.6→90.7ms、duration 30.3→24.4ms、bitrate 44.7→30ms。
- **隐私过滤**：`apply_privacy` 从相关 CTE 改非相关 NOT IN + 隐藏分类一次物化；50k count 43.34→29.62ms，搜索端到端 60.3→59.7ms（搜索主要耗在 files LIKE 四路）。
- 新增 test_library_sort_derived.py（4 tests/40 subtests）等；相关 215 个测试通过。

## 5. 07 功能缺口（7 项）

- **F-05 双 OCR 栈收敛**：`library/application/ocr.py` 改调内置 RapidOCR（不再起 tesseract）；pdf_ocr 成兼容适配层；ocr_jobs 手动任务引擎 `rapidocr`（旧 tesseract 任务兼容读取映射）；novel_ocr /engine 改内置状态；前端 NovelReader 弹窗改 RapidOCR 文案、语言收窄 chi_sim/eng（jpn/kor/chi_tra 422）；docs/facts/api-inventory 更新。**未评估识别准确率/速度**。
- **F-06/F-13 类型门控一致性**：修实际漂移（后端 route_icon anime/av；前端 COMIC_ARCHIVE_EXTENSIONS 补全 zip/cbt/tar/cb7/7z/cbr/rar）；新 `test_type_profile_contract.py` 对 11 类全字段 + capabilities 10 类 key + photoViewScope 对照；`consumeKind` 有意差异（后端 embedded vs 前端展示 shell-open）被测试锁定并注释。
- **F-14 UNVERIFIED**：新 `scripts/check-unverified.mjs`（接 check:desktop）要求标记+说明；当前 13 条（backend=10 全部真实联网刮削、desktop-src=3 手验/签名更新/手动OCR）；e2e 4 条已因本机实跑更新掉；todo 同步。
- **F-08 首启种子**：新 `POST /library/seed/demo`（复用 seed_demo_if_empty，count_all 判空、per-loop 锁，200图+80视本地 SVG）；首页空态「导入示例素材」+「从本机目录导入图片」（`sm:open-import` 事件，ToolBar 监听打开 ImportWizard options）；不改启动自动 seed。测试 test_seed_demo.py。
- **F-09 AV 批量**：`av_recognition.py` 抽单条共用 `apply_local_av_metadata`；新 `POST /library/resources/av-metadata/batch`（ids≤200、去重、逐条独立、ResourceBatchResult）；前端 `useAvBatchRecognition` + BatchBar AV「批量识别番号」+ `domain/avBatch.ts`（chunk200、聚合/格式化失败原因）+ toast/消息；未做导入后自动开关。
- **批量条/失败原因（F-11）/剧集级恢复**：新 `domain/batchActions.ts` `batchActionAvailability(types)` 按类型门控（分类仅同类型显示；workdir 隐藏隐私；无 scrape 能力隐藏获取元数据）；shellBatch 记录 selectedTypes/pageType，混排不再固定 image；`domain/batchFailures.ts` `buildBatchFailureReport` 前3条+按原因聚合，ResourceBrowser/emptyTrash 用报告并把 ResourceBrowser 的提示拆成 `BatchFailureNotice.vue` + `useSelectedTypes.ts` 保持 file-size；BatchModals 改 setMessage。**剧集级恢复**：查证需求明确「每集回收站卡片」不做；资源软删恢复后季/集/特典完整保留（新增 test_batch_cross_type 3 条证明），未改单集硬删契约。
- 前端 locale 多 agent 并行追加、需复查 keys（check:desktop 已通过 i18n 门禁）。

## 6. 集成验证

- `pnpm check:desktop` exit 0：**199 tests passed**、typecheck/lint、file-size、design-tokens、encoding、check:unverified（13）、import-boundaries（38 文件/83 条）、sfc、i18n-usage、i18n:auto、openapi:check OK（**18,268 行**）。
- 后端全量（release 期间）：**1130 passed / 1 skipped / 154 subtests / 19 warnings**。
- Playwright Electron e2e：**13 passed**。
- `pnpm release:win` 全链路 exit 0（984.7s），见 §2。
- 未重启 Electron 做 UI 手验（本批测试/静态门禁 + e2e 覆盖；sandbox/CSP 需实机确认，e2e 13 passed 说明应用可启动）。

## 7. 仍未做 / 残余

- 签名证书/真实签名自动更新全链路；CI windows-latest e2e 未实跑；verify-release 冒烟真实数据根隔离缺陷。
- 架构：import_service 未拆；api/application 存量 infra/sqlalchemy 直连只冻结；file_watcher/file_event_handler 的 shared→library 依赖仍在；完整 5 个 SCC 仍存。
- 安全：L-1 renderer 内存 token（需 HTTP 全经 main 才能隔离）；代理时无法 IP 固定；其他 httpx 模块未接 Pinned backend。
- 性能：派生排序极端 q/tag/category 重过滤可进一步下推；隐私每语句物化（非跨语句缓存）。
- 功能：F-10 中 AV 自动识别开关未做（做了批量按钮）；F-12 右键菜单/标签管理未动（非点名）；分页后批量仍按页收集 etc。
