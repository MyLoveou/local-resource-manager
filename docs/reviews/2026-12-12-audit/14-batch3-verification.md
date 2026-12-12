# 批 3 独立验收（t34–t40）

> 独立复核员：verifier。本文件只写验收结论与证据，不改源码、不 commit、不重写成员报告。
> 时间：2026-12-12（Asia/Shanghai）。范围：批 3 七项（t34–t40）+ 全量门禁 + 越界核查。

## 1. 复核方法

- **不采信自述**：每项都读实际 diff（`git diff -- <path>`），并用与成员测试文件**独立的脚本**复算关键不变量（混排分页、Esc 栈、轮询预算、命令解析、i18n 键对齐）。
- **门禁按队长清单逐条跑**：后端全量 `pytest`、`pnpm check:desktop`（typecheck/file-size/design-tokens/encoding/import-boundaries/sfc-blocks/i18n-usage/i18n:auto/lint/test/openapi:check）、`pnpm --filter desktop build`、`pnpm preflight:ci`、`openapi:check`、定向 3 个后端测试文件。
- **门禁"能挡住"也要证**：t37 的分层门禁我用**临时造一次 `domain → infrastructure` 违规**验证它会 FAIL、且 `--update-baseline` 拒绝把 domain 违规写进基线，随后删除临时文件并确认恢复 exit 0（工作树未留痕）。
- 时间盒：Electron 运行时未启动（与既有约束一致），故 t36/t38 的"运行期行为"标注为未覆盖，逻辑层结论以单测 + 我方探针为准。

## 2. 总门禁结果

| # | 命令 | 退出码 | 关键数字 | 耗时 |
|---|------|:--:|------|---|
| G1 | `cd apps/backend && ./.venv/Scripts/python.exe -m pytest -q` | **0** | **954 passed, 1 skipped, 15 warnings, 25 subtests passed**（与队长期望 954 一致） | 624.94s |
| G2 | `pytest -q tests/test_ocr_job_persistence.py tests/test_collection_export_api.py tests/test_library_mixed_paging.py` | **0** | 18 passed | 18.16s |
| G3 | `pnpm check:desktop` | **0** | 桌面 test **107 pass / 0 fail / 6 suites**；openapi:check「类型声明与后端一致（17510 行）」 | ~3.8s（test 3778ms） |
| G4 | `pnpm --filter desktop build` | **0** | 入口 `index-DYz9Mun7.js` = **1,204.98 kB**；`index-*.css` = **85,010 B** | 2.07s |
| G5 | `pnpm preflight:ci` | **0** | 「CI 预检通过」（含 CRLF / 提示词种子 / backend.spec / SUBST 路径敏感 6 文件） | 44.99s |
| G6 | `pnpm --filter desktop openapi:check`（= `gen-api-types.mjs --check`） | **0** | 类型声明与后端一致（17510 行） | — |
| G7 | 分层门禁违规注入：`node apps/desktop/scripts/check-import-boundaries.mjs`（临时文件 `domain/__verify_violation.ts` import `@/infrastructure/http/client`） | **1** | 报 `FAIL：检测到新增跨层依赖 … [domain 层] @/infrastructure/http/client` | — |
| G8 | 同上 `--update-baseline` | **1** | 报 `FAIL：domain / infrastructure 层的违规不能写入基线，请先清零` | — |
| G9 | 删除临时文件后复跑 | **0** | 恢复通过；`git status` 无该文件 | — |

> 说明：队长要求里的 `gen-api-types --check` 在桌面包内的真实脚本名是 `openapi:check`（`gen-api-types.mjs --check`），已按 G6 逐字跑并记录；`packages/*` 下无同名脚本，`pnpm --filter desktop gen-api-types` 会报 `ERR_PNPM_RECURSIVE_RUN_NO_SCRIPT`（非缺陷，是脚本命名差异）。

## 3. 逐项验收

### t34 混排（资源+合集）游标分页 —— **PASS**

改动：`app/library/application/list_query.py`（`MIXED_CURSOR_SEP="|"`、`format_mixed_cursor`、`parse_mixed_cursor`）、`app/library/infrastructure/resource_query.py`（`mixed_page_stmt` 按 `ts DESC, rid DESC, kind DESC` 做 keyset）、`repositories_resources.list_mixed` 返回 `(items,total,has_more,cursor)`、`use_cases.list_page` 混排分支（`next_key`/`next_id` 仅 has_more 时下发）；前端 `hooks/useResourcePage.ts`（无游标时 `offset=items.length` 兜底 + `appendUniqueItems` 去重）、`domain/resourcePageItems.ts`（`mixedItemKey` 按 `(kind,id)`）。

独立证据（我方脚本 `%TEMP%/verify-t41/mixed_paging_probe.py`，与成员测试无关）：40 资源 + 26 合集、**仅 5 个时间戳**制造大量并列、页大小 7 →
- 10 页 sizes `[7,7,7,7,7,7,7,7,7,3]`，共 **66 条，无重复、无遗漏**；
- 顺序与"一次取全量"逐条一致；
- `id=5` 同时存在 resource 与 collection 两条，均只出现一次（去重键含 kind）；
- 非混排 `after_key` 回落普通 keyset（无合集卡、不等于第一页）；
- 游标页返回 `offset=0 / total=None`；末页 `has_more=False` 且无游标。

残留：无（E2E 未覆盖"加载更多"真实点击，已有单测兜底）。

### t35 i18n 收尾（词条/硬编码/日期） —— **PASS**

独立证据：
- 动态 import `zh-CN.ts` / `en.ts` 比对：**zh 1760 键、en 1760 键、only-zh 0、only-en 0、en 值含汉字 0 条**；
- 硬编码中文复扫（剥离 `<!-- -->`、`/* i18n:… */`、`//` 注释后）：命中仅剩 JSDoc 注释体、`SettingsModal/index.vue:302-350` 的 9 条 keywords、`useInfoPanelDraft.ts:178` console.warn、`infoPanelFormat.ts:7` INFOBOX 数据键——**无用户可见硬编码中文**；
- `domain/datetime.ts` 新增 `formatLocaleDate/DateTime/Time` 均以 `currentLocale()`（`i18n.global.locale.value`）为 locale 调 `toLocale*`，全仓 `toLocale*` 仅此 3 处；
- 门禁 `check:i18n-usage`、`i18n:auto --check` 均 exit 0（G3）。

残留：`i18n.ts` 仍写死 `zh-CN` 且无语言切换入口（既有 F20，未在本批范围，不重复计）。

### t36 覆盖层 Esc 栈 + 详情骨架 —— **PASS（逻辑层）/ 运行期未覆盖**

改动：新增 `application/stores/overlayLayers.ts`（层栈 + 纯决策 `decideEscape`）、`hooks/useOverlayEscape.ts` 改为 `watch(visible,{immediate})` 注册/注销、4 个覆盖层接入、`useSeriesDetail` 页面级 Esc 让位（`layerDepth()>0` 直接返回）、新增 `components/DetailPlaceholder/`（骨架 + 错误态重试）接入 `CharacterDetail/PersonDetail/CollectionDetail`。

独立证据（我方 `%TEMP%/verify-t41/overlay_probe.mjs`，`node --experimental-strip-types` 直跑 TS 源）：3 层 → **一次 Esc 只关 C**、深度 2、`top=B`；弹窗/输入框/naive 气泡三类上下文全 ignore；`beforeClose`→handled；全屏→exit-fullscreen；注销幂等、空栈 false、重复 id 不入栈两次 → **ALL PASS**。
串机关联核查：`ImageViewerOverlay` 仍保留自己的 keydown，但首行 `if (!visible.value || event.key === 'Escape') return` → 不会双关；`VideoPlayer` 的 keydown 不处理 Escape。

残留：未在 Electron 运行时实测（无渲染环境）；`ComicReader`（页面级阅读器，Esc 为其内部翻页键）未接入栈，属既有行为，未回归。

### t37 前端分层门禁收口 —— **PASS**

改动：`scripts/check-import-boundaries.mjs` 扩为三向规则（ui→infra/stores、**domain→infrastructure/application**、**infrastructure→application/stores**），domain/infrastructure 违规**不得进基线**；`domain/prompts/transfer.ts` 改为注入端口、删除 `domain/prompts/settings.ts`、`infrastructure/consume/*` 迁到 `application/consume/`、基线收紧 6 条；`docs/architecture/api-inventory.md`、经验总结文档同步。

独立证据：G7/G8/G9 —— 人为违规被 FAIL 拦住（exit 1），`--update-baseline` 拒绝合法化 domain 违规（exit 1），还原后 exit 0 且工作树无残留。当前工作树 `node apps/desktop/scripts/check-import-boundaries.mjs` exit 0。

残留：`hooks/` 仍是刻意保留的收口层（不在规则内，符合设计）；后端 `test_architecture_boundaries.py` 的覆盖缺口属批 1 结论，未在本批范围。

### t38 video.js 退出首屏 + 轮询降频 —— **PASS（构建产物）/ 运行期未覆盖**

改动：`main.ts` 去掉 video.js/vue-video-player 全局注册（播放器改为按需动态加载）、新增 `domain/watchPoll.ts` 纯状态机（20s + 0–5s 抖动，隐藏即挂起）、`hooks/useWatchAutoRefresh.ts` 接入、`package.json` 依赖保留（避免动 lock）。

独立证据：
- 构建产物 `index-DYz9Mun7.js` = **1,204.98 kB**（成员自述 2,961.42→1,204.98 精确吻合）；`grep -rl videojs apps/desktop/out` **无命中**；`grep -rn "videojs\|vue-video-player" apps/desktop/src` **无命中**；
- 我方对 `watchPoll.ts` 的独立探针：可见 → `currentDelay=22500ms` 且仅 1 个定时器；隐藏 → `null` 且定时器清零；恢复可见 → 立即补拉并续排；`stop()` → `null`；`watchPollDelayMs` 边界 `20000 / 25000 / null` —— 与"3s 常驻 ≈1200 req/h"相比降为 **144–180 req/h**。
- 桌面 test 107 通过（含 `watchPoll.test.ts`、`overlayLayers.test.ts`、`check-import-boundaries.test.mjs`）。

残留：video.js 依赖仍在 `devDependencies`（`@videojs/html 10.0.0-rc.2`、`video.js ^8.24.0`、`vue-video-player ^6.0.0`），`pnpm-lock` 仍解析（25 处）——**遗留，非回归**，建议下批删依赖 + 更新 lock。运行期未验证（未启动 Electron/未起打包产物）。

### t39 F8 任务原因持久化 + 409 契约 —— **PARTIAL**

改动：`app/shared/tasks.py`（`note_error` 只写原因不改状态、`INTERRUPTED_REASON`/`SUPERSEDED_REASON`、`recover_on_startup` 用 `COALESCE(error,:reason)`）、`ocr_jobs.py`（硬失败写 `type(exc).__name__: exc`、部分页失败写「部分页识别失败：n/总 页（第 … 页）」）、`tasks_api/router.py`（OCR retry 分支、`_to_out` retryable 分支）、`use_cases.py` 修 `except ExportInProgress` NameError；测试 `test_ocr_job_persistence.py`、`test_collection_export_api.py`。

已确认：
- 409 旧缺陷属实且已修：`use_cases.py` 原 `except ExportInProgress:`（未 import）→ NameError→500；现 `except export_progress.ExportInProgress:`；`test_collection_export_api.py` 3 例断言 `data.code=='export_running'`、`message=='export already running'`（**不再被压成 "error"**）、`export_not_running`，独立复跑通过（G2 18 passed）。
- 重启后原因仍在：`test_ocr_job_persistence.py` 用"清内存 + 新会话"模拟重启，断言 FAILED 任务 `error` 仍在、`retryable=True`、重试后 `error` 清空；独立复跑通过。

**发现不一致（Medium，需修）**：`job_state()` 的 retryable 定义为 `state in {failed,interrupted,cancelled} or bool(error)`，但 `retry_job()` → `tasks.requeue()` 的 WHERE 只含 `state IN (failed,cancelled,interrupted)`，**不含 done**。我方探针（`%TEMP%/verify-t41`，真实 ORM/DB）：
```
job_state: state=done retryable=True error='部分页识别失败：1/3 页（第 2 页）'
retry_job -> None            # → 接口 409「任务不可重试」
failed: retryable=True ; failed retry_job -> queued
```
即"部分页失败但整体 done"的任务在 `GET /novel-library/ocr/tasks/{id}` 上 `retryable=True`（`NovelReader/index.vue:101` 据此显示重试按钮），点下去必得 409 —— **可重试承诺不闭环**。同时任务中心 `/tasks` 的 `_to_out` 对 OCR 只按 state 判 retryable（DONE → False），**两个端点对同一任务给出相反的 retryable**。成员测试 `test_ocr_job_persistence.py` 只断言 `restarted.retryable=True`，未覆盖 DONE+error 的重试闭环；`test_collection_export_api.py::test_done_task_with_partial_failure_is_retryable` 名字暗示但未断言 `retryable` 字段。
**最小修复建议**：`requeue()` 增加 `or (state='done' and error is not null)` 分支（或让 `job_state.retryable` 与 `_to_out` 共用同一函数），并补一条"DONE+error → retry 200 → error 清空"的测试。

残留：Electron/前端未实测按钮点击链路（代码路径已静态贯通）。

### t40 runCommand 报错可读性 —— **PASS（含 1 条非回归小瑕疵）**

改动：新增 `apps/desktop/src/main/infrastructure/commandAllowlist.ts` 的 `splitCommand()`（引号感知拆分、`quoteUnclosed`、未加引号的盘符/UNC 路径含空格 → `pathHasSpaces`、引号后必须空白）、`shellOpen.ts` 映射两个新错误码、zh-CN/en 词条补齐。

独立证据（我方 `%TEMP%/verify-t41/cmd_probe.mjs`，12 例）：
| 模板 | 期望 | 实测 |
|---|---|---|
| `"C:\Program Files\mpv\mpv.exe" --play {path}` | ok | ok（exe 路径完整、args=`[--play,{path}]`）|
| `C:\Program Files\mpv\mpv.exe --play {path}` | pathHasSpaces | pathHasSpaces |
| `"C:\Program Files\mpv\mpv.exe --play {path}` | quoteUnclosed | quoteUnclosed |
| `"C:\Program Files\7-Zip\7z.exe" x {path}` | notAllowed | notAllowed（白名单未放宽）|
| `"C:\Windows\..\mpv.exe"` | notAllowed | notAllowed |
| `mpv --play {path}` / `"mpv" --play {path}` | ok | ok |
| `mpv --play` （缺 {path}） | missingPlaceholder | missingPlaceholder |
| `"…mpv.exe"x --play {path}` | badArgument | badArgument |
| `mpv {path}; rm -rf /` | badArgument | badArgument |
| `--play "{path}"` | （期望去引号） | **ok，但 arg 保留字面引号** |

**小瑕疵（Low，非本次回归）**：占位符分支先 `continue` 再校验 `ARG_TOKEN`，所以 `"{path}"` 的打包引号不会被剥掉，播放器会收到带引号的路径而打不开文件。旧实现同样如此，记为遗留 papercut，建议占位符分支也走一次 token 校验。词条 `commandPathHasSpaces`（zh-CN:154、en:164）、`commandQuoteUnclosed`（zh-CN:156、en:166）存在，`check:i18n-usage` exit 0。

## 4. 越界与污染核查

- `git status --porcelain`：**77 项 = 59 M / 15 ?? / 3 D**，全部可归属到 t34–t40（含两份成员报告 `14-batch3-m02-m03-i18n.md`、`15-batch3-m5-m6-videojs-polling.md`），**未见与本批无关的文件**。
- 删除项 3 个均为 t37 的分层迁移（`domain/prompts/settings.ts`、`infrastructure/consume/consumeResource.ts`、`infrastructure/consume/players.ts`），对应新增 `application/consume/`。
- 我方验证未留痕：违规注入的临时文件已删，`git status` 无 `__verify_violation.ts`；两份 baseline 的改动均来自成员/队长（见下）。
- **队长基线改动核实**：`git show HEAD:apps/desktop/src/renderer/src/views/CollectionDetail/index.vue | grep -cE "font-size:\s*[0-9.]+px"` = **5**，基线原记 4、现为 5 —— 属**元数据纠错**（HEAD 本身就有 5 处），未改代码，`check:design-tokens` 通过（G3/G5）。
- `import-boundaries-baseline.json` 净减 6 条（`infrastructure/consume/consumeResource`、`players`、`application/stores/selection` 等），是 t37 迁移后收紧，方向正确（基线只减不增）。

## 5. 整批结论

| 项 | 判定 | 一句话 |
|---|---|---|
| t34 混排游标分页 | **PASS** | 66 条 10 页无重复无遗漏、顺序稳定、无游标兜底与去重齐备 |
| t35 i18n 收尾 | **PASS** | 1760/1760 键对齐、en 无中文、无用户可见硬编码、日期走统一 locale |
| t36 Esc 栈 + 骨架 | **PASS** | 一次 Esc 只关顶层（探针实证）、串关隐患消除、详情骨架统一；运行期未实测 |
| t37 分层门禁 | **PASS** | 三向规则生效，人为违规被拦、`--update-baseline` 拒绝合法化，基线净减 6 条 |
| t38 video.js/轮询 | **PASS** | 入口 2,961→1,205 kB、产物无 videojs、轮询 1200→~150 req/h；依赖残留属遗留 |
| t39 F8 持久化 + 409 | **PARTIAL** | 409 与"原因落库"均成立且测试过；**但 DONE+部分失败时 retryable=True 而重试必 409**（Medium），两端点 retryable 相反 |
| t40 runCommand 文案 | **PASS** | 空格路径/未闭合引号给出可读错误、白名单未放宽；`"{path}"` 字面引号属旧瑕疵 |

**整批门禁**：后端 954 passed / 桌面 107 passed / 全部门禁与 build、preflight:ci、openapi:check 全 exit 0，**无 FAIL**。批 3 可以合入，但建议**先修 t39 的 retryable 不闭环**（1 个函数改动 + 1 条测试，S），并把 video.js 依赖删除与 `"{path}"` 占位符校验排进下一批。

## 6. 未覆盖

1. Electron 运行时：覆盖层 Esc 实际按键、video.js 播放器按需加载、详情骨架首屏观感（无渲染环境）。
2. 真实大库混排分页：仅用 66 条小样本 + 单测，未在 5 万资源上测游标分页耗时。
3. `recover_on_startup` 的"进程真被杀"路径：用"清内存 + 新会话"模拟，未做真实 SIGKILL。
4. 桌面打包产物（NSIS/asar）内的 video.js 缺席：仅验证 Vite 产物，未解包安装包。
