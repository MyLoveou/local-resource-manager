# 架构与模块边界审查

> 审查日期：2026-12-12 · 审查员：arch-auditor（任务 t1）· 只读审查，未修改源码/测试/配置
> 仓库：`D:\Project\资源管理器`（Electron + Vue3 + TS 桌面端，FastAPI + SQLAlchemy async + SQLite 后端）

## 1. 审查范围与方法

**范围**

- 后端 `apps/backend/app`：301 个 `.py` / 41,954 行；模块 `library`(167 文件)、`ai`(40)、`shared`(34)、`scrape`(30)、`settings`(19)、`prompts`(8)、`tasks_api`(2)。
- 迁移：`apps/backend/app/shared/db/migrations/*.sql` 实测 **76 个**（`apps/backend/dist` 内另有 75 个打包副本；任务简报中的 151 应为两者之和，见 §4）。
- 前端 `apps/desktop/src`：399 文件 / 74,270 行；`renderer/src` 下 `hooks` 85、`components` 109、`infrastructure` 51、`domain` 42、`views` 36、`application` 21、`ui` 16。
- 关键门禁：`apps/backend/tests/test_architecture_boundaries.py` + `architecture_baseline.json`（54 文件 / 73 条例外）、`apps/desktop/scripts/check-import-boundaries.mjs` + 基线（41 文件 / 93 条）、`scripts/check-file-size.mjs` + 基线（7 条）。

**方法（全部只读）**

1. 统计各层文件数、>500/800 行文件、跨模块 import 矩阵（`grep -rn "from app.<module>"`）。
2. 用 `ast` 门禁的实际规则反推覆盖盲区；逐条核对基线是否仍命中、是否允许新增。
3. 前端按目录抽样阅读组合根（`views/LibraryWorkspace/index.vue`）、数据层（`infrastructure/http`）、`infrastructure/consume`、preload/main IPC 两侧 channel 对照。
4. 文档抽查：`docs/经验总结/01-架构全景.md`、`docs/product/module-map.md` 与 `docs/product/facts.md`。
5. 实际执行的校验命令：
   - `node scripts/check-file-size.mjs` → `OK: 7 个文件超过软目标，但未超过基线`
   - `node apps/desktop/scripts/check-import-boundaries.mjs` → `OK：41 个文件 / 93 条命中，均在基线内`
   - `apps/backend/.venv/Scripts/python -m pytest tests/test_architecture_boundaries.py -q` → `1 passed`
   - 未运行全量测试（任务约束），未联网，未做运行时动态分析。

**正向观察（避免只列问题）**：后端 `domain/` 无 IO/框架依赖（仅 `shared.models`/`shared.errors`）；`openapi:check` 已进 `check:desktop`；preload 的 `ElectronApi` 由 `typeof api` 推导（`preload/index.ts:152`），类型单一来源；`LibraryWorkspace/index.vue` 仅 114 行，是合格组合根；25 个 preload channel 实测全部有 main handler。

---

## 2. 发现

### Blocker

**无。** 未发现会立即导致数据损坏或不可运行的架构缺陷；分层门禁当前为绿（见 §1），存量债务被基线冻结。以下 High 项是"持续恶化型"风险，不是当前故障。

### High

#### H1 后端分层门禁不在 CI，且只覆盖 `library` 一个模块

- 证据：`.github/workflows/check.yml:46-55` 的后端测试清单只跑了 12 个业务测试文件，**没有** `tests/test_architecture_boundaries.py`；该门禁的规则也只扫描 `library`：`apps/backend/tests/test_architecture_boundaries.py:14-18`（`LIBRARY = .../library`，`FORBIDDEN` 仅 `app.library.infrastructure` / `app.library.api`）。
- 现状量化：`library/application` 21/84 文件、`library/api` 33/49 文件直连本模块 infrastructure；同类违规在门禁外自由存在——`ai/application` 9/24、`scrape/application` 3/22、`settings/application` 2/11（如 `ai/application/service.py:34-37`、`ai/application/image_actions.py:21-24`）。
- 影响：门禁只防 `library` 的新增违规；`ai`/`scrape`/`settings` 的新代码可任意跨层，且 CI 不跑该测试，本地绕过也不会被拦。存量 54 文件 / 73 条债务没有"只减不增"的强制力。
- 建议：把该测试加入 `check.yml`；`FORBIDDEN` 扩展到 `ai/scrape/settings/tasks_api/prompts`；额外加两条规则：`application` 禁 `fastapi`/`sqlalchemy`，`domain` 禁 `infrastructure`/`fastapi`/`sqlalchemy`（见 H6）。
- 置信度：高（规则与 CI 文件均逐行核对）。

#### H2 `library/api` 大面积直连 infrastructure，"薄路由"名存实亡

- 证据：49 个 API 模块中 33 个直接 import `app.library.infrastructure`（基线全量记录，`apps/backend/tests/architecture_baseline.json`）；典型 `apps/backend/app/library/api/resources.py:9-20` 同时 import `application.packages.resource_package`、`application.use_cases`，并在 API 内实现 `_library_file_or_404` 路径策略（`resources.py:35-45`）；`library/api/health.py:399-402` 在 API 层直接编排 scrape 的 job/queue/provider。
- 影响：HTTP 契约层与 SQL/文件系统耦合，用例无法在没有 FastAPI 的场景复用（后台任务、脚本、测试）；路径安全策略分散在 API，任何新入口都要复制一遍；`api` 与 `application` 的职责边界事实上消失。
- 建议：把 `_library_file_or_404`、存储解析、job 编排下沉为用例/领域服务；API 只保留参数校验和响应组装。用"每模块 API 直连文件配额"递减迁移（先冻结新增）。
- 置信度：高（import 与代码位置已核对）。

#### H3 `shared` 反向依赖业务，与 `library` 形成环；`library ↔ settings ↔ scrape` 亦成环

- 证据：`apps/backend/app/shared/utils/watch_bridge.py:17-24` 直接 import `library.application.import_service` / `import_rules` / `ingest.*` / `packages.*`；`shared/utils/file_watcher.py:15-23`、`shared/utils/file_event_handler.py:18` import `library.domain`。反向 `library → shared` 有 85 个文件，构成 `shared ↔ library` 环。
- 模块矩阵（import 文件数）：`library → settings:4`、`settings → library:10`（含 `settings/application/service.py:17-24`）；`library → scrape:4`、`scrape → library:17`（`scrape/application/apply.py:12-15`）；`library/application/privacy.py:20`、`video_naming.py:11`、`workbench.py:16` 直接 import `settings.infrastructure.settings_repo`；`pdf_ocr.py:7`、`series_plan_ai.py:136` 直接 import `ai.infrastructure`。
- 影响：`shared` 从"通用基础设施"退化为业务编排层（大杂烩），任何 `library` 改动都可能牵动 `shared`；跨模块直接 import 对方 infrastructure 绕过端口，使模块无法独立测试/替换；环会让 import 顺序、启动副作用变得脆弱。
- 建议：`shared` 拆为 `shared/kernel`（models/errors/time，零业务依赖）与 `shared/infra`（db/fs/middleware）；`watch_bridge` 下沉到 `library/application`（或 desktop 侧 watch service）；`settings`/`ai`/`scrape` 对外暴露 `application/ports.py`（Protocol），`library/application` 只依赖端口。
- 置信度：高（环由双向 import 计数确认）；"环导致的具体故障"未复现，故影响为结构性判断。

#### H4 `AIService` 是上帝类，单文件 1001 行 / 单类 34+ 方法，混合 5 类职责

- 证据：`apps/backend/app/ai/application/service.py:80` `class AIService(SearchMixin)` 起至文件末尾约 920 行；方法覆盖状态/模型信息（`:87`）、任务与建议（`:149`、`:180`）、Ollama 运行时（`:335-374`）、性能设置（`:382-429`）、模型安装（`:461-471`、`:600-617`）、索引构建（`:480-598`）、图片分析批处理（`:648-840`）；同文件顶部 `:34-37` 直接 import 4 个 infrastructure 模块。
- 同类：`apps/backend/app/library/application/use_cases.py` 868 行塞了 3 个互不相关的服务（`LibraryQueryService:71`、`SavedViewService:586`、`CollectionService:659`）；`library/infrastructure/repositories_resources.py` 1279 行；`library/application/import_service.py` 853 行。
- 影响：AI 功能的任何改动都触碰同一巨型类，评审/测试粒度只能是"整个 AI"；安装/索引/批处理并发与错误处理共享同一实例状态，难以单测；`library` 的三个服务同文件导致模块内聚性差。
- 建议：按职责拆 `ai/application/{status,model_runtime,indexing,batch_analysis,search}.py`；`use_cases.py` 按 3 个服务拆文件；`import_service` 抽 `watch_ingest`/`ai_enrich`/`series_plan` 管线步骤。
- 置信度：高（行数与方法清单已核对）。

#### H5 前端分层门禁只扫 UI 层，两个方向的依赖反转都不受控

- 证据：`apps/desktop/scripts/check-import-boundaries.mjs:23` `SCAN_DIRS = ['views','components','ui']`，`:29` 只禁 `infrastructure` 与 `application/stores`。因此：
  - `domain → infrastructure`：`renderer/src/domain/prompts/settings.ts:2`、`domain/prompts/transfer.ts:8` 直接 import `@/infrastructure/http/prompts`，与 `docs/经验总结/01-架构全景.md:61` "domain 不依赖 axios" 冲突。
  - `infrastructure → application/stores`：`renderer/src/infrastructure/consume/players.ts:1-4`、`consumeResource.ts:6-8` import 4 个 Pinia store，基础设施反向依赖业务状态。
- 存量：32 个 `views/components/ui` 文件直接 import `@/infrastructure/http`（44 处），14 个文件直接使用 `window.electron`（如 `views/Bookmarks/index.vue:422`、`components/WorkDirectoryTree/index.vue`）；这些都被基线"合法化"。
- 影响：门禁给了"分层已受控"的假象；domain 一旦引 IO 就不再是可移植的纯规则层；`infrastructure/consume` 反向依赖 store 使播放器无法脱离 Pinia 复用。
- 建议：`SCAN_DIRS` 扩到 `domain`/`infrastructure`/`hooks`，并加反向规则（domain 禁 infrastructure/application；infrastructure 禁 application 除显式白名单）；把 `consume/players.ts` 的 store 依赖改为注入的 pager 接口。
- 置信度：高。

#### H6 `application` 层用 FastAPI 异常表达业务错误（框架泄漏）

- 证据：`apps/backend/app/library/application/use_cases.py:6`、`category_service.py:5`、`collection_export.py:9`、`collection_smart.py:5`、`privacy.py:14`、`timeline_notes.py:4` 均为 `from fastapi import HTTPException`。
- 影响：业务层绑定 Web 框架，非 HTTP 调用方（后台任务、迁移脚本、桌面侧直接调用）拿不到可判别的业务错误类型；`shared/errors.py` 已存在却未被使用，错误语义碎片化；单测需构造 HTTP 异常。
- 建议：定义领域错误（`shared/errors.py` 或模块 `application/errors.py`），API 层统一映射为 HTTP 状态；将这两条加入 H1 的门禁规则。
- 置信度：高。

### Medium

#### M1 renderer 存在两套并行的"业务层"：`hooks` 与 `application/stores`，无选择规则

- 证据：`renderer/src/hooks` 85 个文件，其中 66 个直接 import `@/infrastructure/http`；`application/stores` 21 个文件中 5 个也直接 import http（`stores/ai.ts:30`、`categoryTree.ts:9`、`privacy.ts:15`、`shellBatch.ts:4`）；views 同时消费两者（`views/AI/index.vue:260-261` 直接 import http，`components/AI/AIJobsPanel.vue` 走 store）。
- 影响：同一类取数/编排有两处落点，页面组装方式因作者而异；状态缓存与请求去重策略不统一，容易出现 store 与 hook 各自维护 loading/error。
- 建议：明确"hooks = 页面编排，stores = 跨页共享状态"的分工，并在边界脚本中加入"hooks 不得写 store 内部状态、store 不得直接发请求"的规则（或反向统一）。
- 置信度：中（模式判断，非缺陷复现）。

#### M2 IPC 契约无单一来源：channel 字符串双写，renderer 还会"猜" API

- 证据：同一 channel 在两侧各写一遍，如 `preload/index.ts:79` `ipcRenderer.invoke('app:open-reader', id)` 与 `main/index.ts:335` `ipcMain.handle('app:open-reader', ...)`；`preload/index.ts:93` / `main/index.ts:277` 的 `app:restart-backend` 同理。实测 25 个 channel 全部有 handler，但类型系统不保证这一点。
- 已发生的漂移：`hooks/useNovelAnnotations.ts:111-114` 把 `window.electron` 强转为带 `shell.openExternal` 的类型并可选调用；但 preload 的外链方法是**顶层** `openExternal`（`preload/index.ts:110-113`），`api` 对象（`preload/index.ts:58` 起）中并没有 `shell` 命名空间。该调用是静默 no-op——OCR 引擎下载按钮点了没反应，且无任何报错。
- 影响：改名/漏注册只能运行时发现；renderer 侧对不存在 API 的"猜测调用"不会编译失败（强转），也不会抛错（可选链），属于最难排查的一类缺陷。
- 建议：抽 `apps/desktop/src/shared/ipc-channels.ts`（main/preload 共用常量与 payload 类型），preload 的 `ElectronApi` 作为唯一类型来源并禁止 renderer 强转；为 `shell.openExternal` 补正式方法或在 `useNovelAnnotations` 改用现有 API。
- 置信度：高（channel 对照与调用点均已核对）。

#### M3 `main/index.ts` 429 行，10 个 inline handler，窗口配置重复，注释过期

- 证据：`apps/desktop/src/main/index.ts` 共 429 行，其中 10 个 `ipcMain.handle`（`:146`、`:167`、`:198`、`:209`、`:214`、`:249`、`:250`、`:251`、`:276`、`:335`，dialog/app/desktop/shell/theme/update 混在一起）；`createReaderWindow`（`:312-333`）与 `createWindow`（`:341-357`）各自重复一份 `webPreferences`（preload 路径、`sandbox:false`、`contextIsolation`、`additionalArguments`）；`:305-308` 注释仍写"进程编排（拉起抓取/下载服务）"，下载模块已按 D-20261007-01 移除。
- 影响：主进程入口同时承担窗口/后端拉起/IPC/主题/更新，改一处要读全文件；重复的 webPreferences 是安全配置漂移的高风险点（改一处漏一处）；过期注释误导后来者。
- 建议：把 IPC 注册按域移到 `main/infrastructure/ipc/{dialog,shell,update,app}.ts`；抽 `createBrowserWindow(options)` 统一 webPreferences；更新注释。
- 置信度：高。

#### M4 scrape "provider 插件化"名不副实：注册表硬编码、manifest 手写、契约过窄

- 证据：契约只有两个方法（`apps/backend/app/scrape/application/providers/base.py:29-35` 的 `search`/`detail`），无 `close`/`cancel`/错误分类/限速；注册表 `providers/__init__.py:6-18` import 全部 11 家实现、`:20-33` 手写 `_PROVIDERS`、`:34-125` 手写 11 份 `ProviderManifest`，新增站点必须改本文件；`manifest.py:1-6` 自认"外部插件宿主尚未实现"；`ProviderManifest.api_version` 只声明不校验；implementations 放在 `application` 层却直接持有 httpx/代理（`providers` 下 7/13 文件 import httpx 或 `app.shared.proxy`）。
- 影响：站点扩展是三处同步修改（import、`_PROVIDERS`、`_MANIFESTS`），漏一处即路由不到；manifest 与实现可能不一致（无测试强制两者同源，`tests/test_provider_manifests.py` 存在但只覆盖部分）；"可扩展"是文档承诺而非结构保证。
- 建议：改 `register(manifest, factory)` 自注册 + 启动时加载；manifest 由 provider 类声明派生；补 `api_version` 兼容检查；provider 实现移入 `scrape/infrastructure/providers/`，application 只保留编排与路由。
- 置信度：高（结构）/ 中（扩展成本判断）。

#### M5 类型能力目录前后端双份，无一致性校验

- 证据：后端 `apps/backend/app/library/domain/type_profile.py` 337 行（扩展名集合、ingest/consume kind、路由）；前端 `apps/desktop/src/renderer/src/domain/libraryTypes.ts` 293 行 + `capabilities.ts` 137 行重建同一套能力。扩展名约定还不同：后端带点（`.mp4`，`type_profile.py:49-50`），前端不带点（`'mp4'`，`libraryTypes.ts:37`）。
- 影响：新增/调整媒体类型需改两处，漏改会出现"后端可导入、前端对话框不显示"或反之；两份常量无 parity 测试（`grep` 未发现对比测试）。
- 建议：以后端 `type_profile` 为唯一源，生成前端常量（复用 `gen-api-types.mjs` 的 `--check` 机制），或在 `check:desktop` 加一条 parity 断言。
- 置信度：高（两份文件并存且无校验）；实际漂移未逐项比对，故影响为风险判断。

#### M6 文件规模阈值对存量文件永久豁免，且基线可无守护地抬高

- 证据：`scripts/check-file-size.mjs:99` 硬上限判定带 `allowed === undefined`，即**只有未入基线的文件**才受 800 行硬限制；7 个存量文件（如 `repositories_resources.py` 1279、`ai/application/service.py` 1001、`search.py` 925、`use_cases.py` 868、`import_service.py` 853）永远不会因"过大"失败，只能在超过基线时报错。`:83-88` 的 `--update-baseline` 会直接重写基线，无评审钩子。
- 影响：阈值对最需要约束的文件失效；任何人可用 `--update-baseline` 把 1279 抬到 1300，CI 依旧绿。
- 建议：对已入基线的文件也执行"超过硬上限必须带 `file-size-exempt.json` 理由与拆分计划"；`--update-baseline` 在 CI 中禁止（仅本地显式执行并在 PR 说明）。
- 置信度：高。

#### M7 文档与代码不一致（抽查 2 处，均影响新人对边界的判断）

- 证据 A：`docs/product/module-map.md:34`、`:37` 写"阅读器另立项"，`:59` 写"下载器 HTTP 直链第一刀已编码待手验；磁力未做"，`:76` 写"小说/漫画内置阅读器：另立项"；而 `docs/product/facts.md:24` 明确"下载：已移除（D-20261007-01）"，同文件列出的已实现能力包含小说/漫画阅读器。module-map 头部标注 2026-09 草案，未标注被取代。
- 证据 B：`docs/经验总结/01-架构全景.md:61` "domain 不依赖 Vue、axios、FastAPI、SQLAlchemy" 与 H5 的 `domain/prompts/*.ts` 事实不符；同文档 `:46-58` 的"统一四层"对 `ai`（无 domain）、`prompts`（无 domain）、`tasks_api`（仅 2 文件，无分层）不成立。
- 影响：同一 `docs/product` 下两份文档给出相反结论（下载/阅读器），排期与验收会按错的那份走；架构文档声称的规则与门禁实际覆盖范围不一致，读者会高估约束强度。
- 建议：module-map 顶部加"本文件已被 facts.md 取代/仅历史参考"；01 文档补"例外模块"小节，并把 H1/H5 的门禁范围写进文档。
- 置信度：高。

### Low

#### L1 时间戳工具重复实现，本地时间与 UTC 两种约定并存

- 证据：`apps/backend/app/shared/utils/time.py:1-4` 声称"单一转换点，避免各仓储重复实现 `_now/_ts`"，`db_now()` 返回**本地**时间（`:14`）；但仍有 4 处自写 `_now`：`shared/tasks.py:34-35`、`prompts/infrastructure/repo.py:15-16`、`prompts/application/transfer.py:22-23`、`library/infrastructure/privacy_gate.py:20-21`，全部用 **UTC**；`tasks.py:221` 的过期清理也用 UTC。另有十余处裸 `datetime.now()`（`scrape/domain/models.py:50-66` 等）。
- 影响：同一 SQLite 库中本地时间与 UTC 文本混存；跨表比较（如隐私锁时间 vs 资源更新时间）存在 8 小时偏差风险。是否已造成错误需后端正确性角度复核。
- 建议：统一 `shared/utils/time.py`（明确 UTC 存储、展示层转本地），删除自写 `_now`；加 lint 规则禁裸 `datetime.now()` 写库。
- 置信度：中（重复与约定差异确认；实际比较错误未验证）。

#### L2 重复的 SHA-256 实现与死代码

- 证据：`apps/backend/app/shared/utils/calculateSHA256.py:1-47`（两段式 API、异常吞掉返回 None）与 `library/application/ingest/fingerprint.py:7-17` `hash_file()`（1MiB 流式、返回 `(digest,size)`、异常上抛）并存；前者仍被 `shared/utils/file_event_handler.py:11,158` 使用。前端 `renderer/src/utils/EnumMap.ts:1-14` 无任何引用，且字段名拼写为 `forword`。
- 影响：同一哈希语义两种失败行为（None vs 抛错），调用方需分别处理；死文件增加检索噪声。
- 建议：合并为一个流式实现，删除 `EnumMap.ts`（或修正拼写并接入使用）。
- 置信度：高。

#### L3 `tasks_api` 不是领域模块，而是跨模块只读 BFF，边界与所有权模糊

- 证据：`apps/backend/app/tasks_api/router.py:177` 行，`:13-22` 直接 import `library.infrastructure.import_job_store`、`library.application.schemas`、`scrape.application.queue`、`scrape.application.task_recovery`、`settings.application.relocate`、`shared.tasks`；模块仅 2 个文件，无 application/domain 层；kind→取消/重试动作的映射硬编码在路由内。
- 影响：新增任务类型要改 `tasks_api`，而任务实现分散在 4 个模块；任务中心与各模块的契约没有类型化（`TaskOut` 在路由内定义），后续做任务 UI 时容易重复拼装字段。
- 建议：定义 `shared/tasks` 的任务描述协议（kind → cancel/retry 端口），各模块注册处理器，`tasks_api` 只做读取与转发；或明确标注其为 presentation-only 聚合层并加注释。
- 置信度：中。

#### L4 前端兼容再导出层残留

- 证据：`renderer/src/domain/mediaTypes.ts:1-5` 注释"本文件再导出兼容旧 import"，实际把 `libraryTypes.ts` 的常量整组转出；同类 `domain` 内聚被拆成两个入口。
- 影响：新代码可能继续从旧入口 import，形成两套引用路径；重构 `libraryTypes` 时兼容层增加遗漏点。
- 建议：统计剩余引用，迁移后删除该文件（或用 codemod 一次替换）。
- 置信度：中。

---

## 3. 结构性改进建议（按收益/成本排序）

1. **把分层门禁做成 CI 强制 + 全模块（成本低、收益最大）**
   - `test_architecture_boundaries.py` 加入 `.github/workflows/check.yml`；`FORBIDDEN` 扩到 `ai/scrape/settings/tasks_api/prompts`；新增 `application` 禁 `fastapi`/`sqlalchemy`、`domain` 禁 `infrastructure`。
   - 前端 `check-import-boundaries.mjs` 的 `SCAN_DIRS` 扩到 `domain`/`infrastructure`/`hooks`，并加反向规则。
   - 预期：一次性把 H1/H5/H6 变成不可回退的约束，后续新增违规在 PR 阶段被拦。

2. **用端口切断 `shared ↔ library` 与 `library ↔ settings/scrape` 环（中等成本）**
   - `shared` 拆 kernel/infra；`watch_bridge` 下沉；`SettingsRepository`、`scrape.enqueue`、`ai.complete` 改为模块对外端口（Protocol + 依赖注入）。
   - 预期：消除 3 组环，模块可独立测试；为后续把 scrape/ai 拆进程或独立包留出空间。

3. **拆上帝模块，并让规模阈值对存量生效（中等成本）**
   - `AIService` → status/model_runtime/indexing/batch_analysis/search；`use_cases.py` → 3 文件；`import_service` → 管线步骤。
   - `check-file-size.mjs` 对存量文件执行硬上限 + 豁免清单（带拆分计划），CI 禁止 `--update-baseline`。
   - 预期：把"最大 5 个文件"从不可维护变为可增量拆分。

4. **收紧 API 层：配额递减迁移（中等成本，需排期）**
   - 以"每模块 API 直连 infrastructure 文件数只能减少"为规则，先把 `library/api` 从 33/49 压到 <20；路径校验/存储解析/job 编排下沉用例。
   - 预期：API 回到契约层，安全策略单点化（与安全审查的路径校验结论可互相印证）。

5. **前端统一编排层与 IPC 契约单一来源（低成本，先做 M2）**
   - `shared/ipc-channels.ts` 统一 channel + payload 类型；禁止 renderer 强转 `window.electron`；修复 `useNovelAnnotations` 的 `shell.openExternal` 静默失效。
   - 明确 hooks/stores 分工并写入门禁；逐步消化 32 个 UI 直连 http 的基线。
   - 预期：消灭最难排查的"静默 no-op"类缺陷，页面组装方式收敛。

---

## 4. 未覆盖/存疑

- **未运行全量后端测试**（约束要求，全量约 28 分钟），仅定向运行 `test_architecture_boundaries.py`（通过）；未做运行时/性能/并发验证。
- **迁移数量与任务简报不符**：实测 `app/shared/db/migrations/*.sql` 为 76 个，另有 75 个在 `apps/backend/dist/source-manager-backend/_internal/...`（打包副本），合计 151。若以"151 个迁移"评估维护成本，应排除 dist 副本；请队长核对。
- **动态依赖未分析**：仅静态 import 扫描；函数内延迟 import（如 `import_service.py:361,593`、`series_plan_ai.py:136`）已计入，但 `importlib`/字符串注册未覆盖，环可能被低估。
- **scrape 外部站点行为未验证**（需网络）：provider 的可扩展性结论基于接口与注册结构，未实测新增一个 provider 的完整链路。
- **前端未跑 e2e/浏览器验证**：`views` 直连 http 的实际影响（缓存、错误处理）未逐页检查。
- **L1 的时间语义是否已造成逻辑错误**（隐私锁/任务清理跨表比较）需后端正确性角度复核，本报告只确认约定分裂。
- 未审查 `apps/desktop/src/main/infrastructure/services/` 的后端进程生命周期细节（属工程质量/运行时角度）。

---

## 5. 本角度总体结论

1. 整体分层意识强（domain 纯净、组合根薄、门禁与基线机制齐全），但**门禁只覆盖 `library` 与 UI 层，且后端门禁不在 CI**，导致"规则存在、约束不生效"。
2. 主要结构性债务是三类：`shared` 反向依赖业务形成的环、`library/api` 2/3 文件直连 infrastructure、`ai` 的 1001 行上帝类；均属可增量收敛，不需要重写。
3. 前端问题集中在"两套业务层 + IPC 契约无单一来源"，已产生一个静默失效的真实缺陷（OCR 下载按钮）。
4. 文档层面 `module-map.md` 与 `facts.md` 对下载/阅读器给出相反结论，`01-架构全景.md` 的"统一四层/domain 无 axios"与代码不符，建议优先修正以免误导排期。
5. 无 Blocker；建议队长把 H1/H5（门禁入 CI 与扩围）作为本角度第一优先修复项，成本最低、能锁住其余 High 项不再扩散。
