# 编码约定（存量）

> 从已落地代码与 `docs/经验总结/01-架构全景.md` 抽出。新约定先入 `decisions.md` 再改本文。

## 分层

- 桌面 renderer：`ui` / `views` / `components` → `hooks` + `application/stores` → `domain` → `infrastructure`
- 后端每域：`api`（薄路由）→ `application`（用例 + DTO）→ `infrastructure`（仓储）；实体规则在 domain / `shared/models`
- 禁止 domain 依赖 HTTP、Vue、SQLAlchemy Session 细节

## 分层边界

- `views/`、`components/` 与 `ui/` 属于 UI 层，只依赖 `hooks`、`application` 用例（非 stores）与 `domain`；**不得新增**对 `infrastructure` 或 `application/stores` 的依赖（含 `import type` 与动态 `import()`）。
- 存量违规记录在 `apps/desktop/scripts/import-boundaries-baseline.json`（文件 → 命中模块）；门禁只拦截基线之外的新增违规，基线内条目允许但会输出计数。
- 基线**只减不增**：重构掉一条就顺手收紧；确需新增时必须在当次评审 / PR 中说明理由，并单独提交基线变更，禁止在功能改动里顺手扩大基线。
- 检查：`pnpm --filter desktop check:import-boundaries`（或在 `apps/desktop` 下 `pnpm check:import-boundaries`）。只有确认存量变更后才运行 `node scripts/check-import-boundaries.mjs --update-baseline`。
- 门禁解析 Vue 脚本及 TypeScript/JavaScript 的导入语法，将别名和相对路径统一为同一条依赖。清掉依赖后要同步删除对应的基线条目。PR 校验还会比较目标分支的基线，拦截放宽例外的变更。

## 命名与契约

- TS / JSON：camelCase；Python / SQL：snake_case
- 资源集合路径：`/library/resources`、`/library/resources/{id}`
- 列表：分页信封 `items/total/limit/offset/hasMore`，再包进统一 API 信封
- 统一 JSON 信封：`{ code, status, message, data }`。成功 `code=0` `status=success`；失败 `code` 对齐 HTTP 状态、`status=error`。文件流与 `/docs` `/openapi.json` 不包。前端 axios 拦截器解开 `data`，业务代码不感知信封。
- 更新：PATCH 部分字段；删除：软删

## 前端

- 后台任务、下载和安装的进度展示遵循 [桌面任务进度与本地 AI 工程规范](task-progress-and-ai-runtime.md)。

- HTTP 只放 `infrastructure/http`；组件不直接拼 URL
- **API 类型由后端 OpenAPI 生成**到 `domain/api-schema.d.ts`（`pnpm --filter desktop openapi:types`）。资源分页与更新使用生成的传输类型，空值归一化在 HTTP 层完成。`pnpm check:desktop` 供 PR 和发布共用，包含 OpenAPI、分层、i18n、lint、类型检查和桌面端测试。
- **格式单一来源：Prettier**（`.prettierrc.json`：无分号、单引号、printWidth 100、LF）。改完文件跑 `pnpm --filter desktop format`（或 `lint:fix`），不要手工调换行
- **SFC 的 CSS 必须写在 `<style>` 块内**：写在块外会被 Vue 编译器静默忽略，构建不报错但样式不生效（门禁 `pnpm check:sfc-blocks`）
- **样式优先用令牌**：颜色/字号/圆角/间距/层级从 `ui/styles/tokens.css` 取；不要在组件里写裸 hex 或 `font-size: Npx`（媒体遮罩等少数例外进 `scripts/design-tokens-baseline.json`）。不要给已有令牌加过期 fallback（如 `var(--sm-color-primary, #2080f0)`）。门禁 `pnpm check:design-tokens`，已纳入 `check:desktop`。
- **i18n 边界**：组件用 `useI18n()`（只在 `<script setup>` 顶层）；非组件模块从 `@/i18n` 导入 `t`；主进程用 `src/main/i18n.ts` 的 `t`。禁止在 `.ts` 模块顶层或 `defineProps` 默认值里调 `useI18n()`/`t()`（门禁 `pnpm check:i18n-usage`，清单见 `apps/desktop/i18n-auto.config.mjs`）
- **i18n 原文注释**：在仓库根目录运行 `pnpm --filter desktop i18n:auto`，脚本会按 `zh-CN.ts` 同步调用处的 `t('save' /* i18n: 保存 */)` 注释，也会将 `t('保存')` 这类调用转换成对应的键。新增文案先添加中英词条。动态键表可在键值后放 `/* i18n: */`，脚本会填入和同步原文。需要转换组件已有的纯文本和 `title`、`placeholder` 等文案属性时，在命令后传入相对于 `apps/desktop` 的 `.vue` 路径。运行 `pnpm --filter desktop i18n:auto --check` 可检查待同步的文件。
- 跨页选中用 Pinia，不把 InfoPanel 嵌进列表组件
- 用户可感知错误最终走 Notify（设计已定、**实现未落地**）；过渡期不要再吞成 `null` 且不提示
- **类型分支用映射**。桌面端的导航、浏览布局、时间线、地图和刮削入口查 `domain/capabilities.ts`，扩展名、导入与消费策略查 `domain/libraryTypes.ts`。后端的资源类型规则放在 `app/library/domain/type_profile.py`，刮削渠道与导入后入队策略放在 `app/scrape/application/providers/__init__.py`。
- **导入来源**：`SourceKind.FILE` / `DIRECTORY`（`domain/constants.ts` 与 `shared/constants.py`）；隐藏项用 `HIDDEN_NAME_PREFIX` / `is_hidden_fs_name`，禁止比较 `"file"` / `"."` 字面量
- **不变量集中**：字符串、扩展名、超时、阈值、角色名等到 `domain/constants.ts` / `domain/mediaTypes.ts` / `domain/mediaLabels.ts`（后端 `shared/constants.py` / `shared/media_types.py` / `shared/media_labels.py`），业务代码只引用，不散落字面量

## 文件规模

- 手写生产代码单文件目标 **≤500 行**；超过 500 行视为拆分信号。
- 生产代码硬上限 **800 行**；新增文件超过 500 行直接失败。
- 测试文件目标 **≤700 行**，硬上限 **1000 行**。
- Vue 只统计 `<script>` + `<template>`，不把 `<style>` 计入。
- 生成代码、migrations、lock 文件、静态数据、第三方代码不纳入检查。
- 存量超标文件写入 `scripts/file-size-baseline.json` 作为基线；基线文件不得继续增长，大改时必须顺手拆分，新增文件不得加入基线。
- 行数只是拆分信号，不替代职责单一、函数长度和依赖方向审查。

检查命令：`pnpm check:file-size`；仅在明确拆分后更新基线时使用 `node scripts/check-file-size.mjs --update-baseline`。

## 后端

- 新路由挂对应域 `APIRouter`，由 `main.py` `include_router`
- 迁移：`apps/backend/app/shared/db/migrations/`
- 不把 seed 做成公开 POST
- **`async def` 里不得直接调用同步阻塞 IO**（`os.walk` / `iterdir` / `shutil.*` / `subprocess.run` / `PIL.Image.open` 等）；必须 `await asyncio.to_thread(...)`。单进程单事件循环，一处阻塞会拖住同一进程的 `/health` 与列表请求（D-20260927-06、`platform-performance`）
- 鉴权豁免清单集中在 `shared/constants.py` 的 `AUTH_EXEMPT_*` + `is_auth_exempt()`；不得在路由里写路径条件

## 换行符与 CI 一致性

- 仓库根 `.gitattributes` 固定 `* text=auto eol=lf`；脚本类 `*.ps1/*.bat/*.cmd` 用 CRLF，二进制文件标记 binary。
- Windows CI（GitHub Actions）默认 `core.autocrlf=true`，checkout 会把 LF 转成 CRLF，导致 Prettier `Delete ␍` 全量失败；workflow 在 checkout 后增加「Normalize line endings」步骤（`core.autocrlf=false` + `git checkout-index -a -f`）。
- 本地提交前跑 `pnpm --filter desktop format:check` 不能替代 CI 检查；发布流水线必须保留 lint 作为门禁。

## CI 预检

- 推 tag 前跑 `pnpm preflight:ci`：检查 index 是否有 CRLF、`app/prompts/data` 是否被 git 跟踪、`backend.spec` 是否打包提示词数据，并用 `subst` 盘符模拟 runner 的短路径跑 6 个路径敏感测试。
- 打包数据必须入库：`apps/backend/app/prompts/data/*.json` 由 `.gitignore` 的 `!` 例外保留，CI checkout 才有种子数据；新增运行时数据目录时同步 `backend.spec` 的 `datas`。
- 发版前先在 GitHub Actions 手动触发 `Release Windows`（`workflow_dispatch`，不建 tag）做 dry-run；只有手动运行通过后才打 tag 走正式发布。`workflow_dispatch` 不会执行 `Publish GitHub Release`，因为该步骤只对 `refs/tags/v*` 生效。

