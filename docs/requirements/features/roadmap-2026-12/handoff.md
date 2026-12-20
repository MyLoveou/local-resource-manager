# roadmap-2026-12 handoff

- 状态：L1/L2/L3 已完成；等待 Wave 0 开工（未改业务代码）
- 日期：2026-12-06
- 基线：v0.4.3，master 干净；`feat/content-depth` 已同步

## 已完成

- [需求.md](需求.md)：范围、OUT、通用/分项验收、约束；7 项已拍板（OCR 只探测本机并提供下载按钮，其余按默认）。
- [设计.md](设计.md)：§4.1–4.11；状态改为「设计已确认」。
- [实现方案.md](实现方案.md)：Wave 0–3 的任务、文件、测试、合并顺序与发布步骤。
- 电影样本：`temp/movie-sample/`（合成 MP4/NFO/海报/README）。
- 分支：`feat/ai-job-queue`、`feat/bookmarks-library` 等见 L3。

## 下一步

1. `feat/roadmap-2026-12` 已建，文档提交 `631b716`；`pnpm check:desktop` 基线已绿（59 tests）。
2. 全量后端基线运行中（`temp/pytest-wave0.log`）。
3. 电影/游戏手验写记录；失败另开 `fix/*`。
4. 按 Wave 1 → 3 开功能分支，每个分支定向测试 + `check:desktop`，合并后统一跑全量。
5. 最后 bump 0.4.4、`preflight:ci`、`release:win`、tag/push。

## 不要做

- 功能分支不碰共享文件（router/capabilities/locales/api-schema）。
- 不在验证分支顺手改功能。
