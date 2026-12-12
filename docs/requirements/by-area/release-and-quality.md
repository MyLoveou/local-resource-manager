# 发布与质量 · 跨类型需求

## 1. Windows 发布

已实现：

- `pnpm release:win`：typecheck → lint → pytest → 前端构建 → PyInstaller 后端 → ffprobe → electron-builder（NSIS + zip）→ verify。
- 后端冻结为 onedir，随包分发，不要求用户安装 Python。
- `verify-release` 检查产物清单（setup/zip/blockmap/latest.yml/app-update.yml）→ `tag ↔ apps/desktop/package.json` 版本 → 签名（`Get-AuthenticodeSignature`，未签为 warn）→ 静默安装 NSIS 到临时目录 → 启动一次 Electron 冒烟 → 安装后的后端 `--check-infra` 与 `/health` → 卸载并检查残留；`--backend-only` 只验冻结后端与 DB。证据与遗留见 `docs/product/facts.md` 证据表 F7 三行。
- GitHub Actions tag `v*` 发布 Release；仓库 public；资产含 setup/blockmap/zip/latest.yml/SHA256SUMS。
- 应用更新：electron-updater + GitHub Releases；更新说明纯文本、进度/速度/剩余时间、手动下载兜底。

未实现/限制：

| 能力 | 状态 | 说明 |
|------|------|------|
| 代码签名 | 未实现 | 未签名，Windows SmartScreen 可能提示 |
| 差分更新 | 未验证 | 有 blockmap；首次更新通常仍是全量 |
| macOS/Linux 包 | OUT | 当前仅 Windows x64 |
| 下载加速 | OUT | 默认 GitHub；无第三方镜像 |
| 自动回滚 | OUT | 只能发更高版本修复 |

## 2. 测试门禁

- 后端：`pytest`，当前 **885 passed / 1 skipped**（2026-12-12 全量，512 s；单文件与迁移用临时 DB + migrate，服务层优先）。
- CI 分层（`.github/workflows/check.yml`）：`desktop`（typecheck/lint/前端单测/openapi 契约/构建/Electron 导入冒烟）、`backend-contract`（信封/队列/迁移/HTTP 契约 + `preflight:ci`）、`backend-tests`（全量按文件名奇偶切 2 片）；e2e 与单进程全量在 `nightly.yml`；`release-windows.yml` 打包前跑 `preflight:ci`。
- 前端：`vue-tsc` + `tsc`、ESLint（含 Prettier 规则）、electron-vite build。
- 静态门禁：`pnpm check:file-size`、`pnpm check:sfc-blocks`（SFC 块外文本）、`pnpm check:i18n-usage`（i18n 边界）。
- 格式：`pnpm format` / `pnpm --filter desktop format:check`；发布前必须全绿。
- 发布后做冻结后端 health 冒烟（`verify-release --backend-only`）。
- 已知测试缺口：前端有 4 个 Playwright spec（`apps/desktop/e2e/{smoke,sidebar,visual,workspaces}.spec.ts`）但只在 nightly 跑、未在 `windows-latest` 实跑验证；组件级单测靠 `node --test`（无 jsdom/@vue/test-utils），键盘可达性等交互仍主要靠手工验收。

## 3. 安全与数据

- 后端默认绑定 `127.0.0.1`；token 由主进程随机生成。
- 动态 token 走 `additionalArguments`，不进 URL/localStorage。
- 不记录 token；HTTP 日志不打印敏感请求体。
- 数据库迁移只增不改；安装版数据在 `%APPDATA%/local-resource-manager`。
- 地图使用 OSM 在线瓦片会暴露视口；不上传照片/精确坐标字段。

## 4. 入口

- `scripts/release.mjs`、`scripts/verify-release.mjs`
- `.github/workflows/release-windows.yml`
- `apps/desktop/src/main/infrastructure/services/update.ts`
- `features/production-packaging/`、`features/app-update/`
- `docs/经验总结/23-GitHub-Releases与自动更新.md`、`26-发布构建与测试门禁.md`
