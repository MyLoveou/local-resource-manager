# 元数据与抓取 · 跨类型需求

> 抓取是“候选 → 用户确认 → 回填”，不是自动静默覆盖。

## 1. 已实现

- `ScrapeJob` / `Candidate` 任务模型；`/scrape/jobs`、候选列表、预览、确认。
- 视频/番剧：TMDB、B站（按现有适配器）。
- 番剧：Bangumi。
- 漫画：MangaDex（首选，标题/作者/标签/封面/简介/状态）+ infra 三源（禁漫/E-Hentai/nhentai，本地元数据，只读）+ Bangumi 兜底。
  - 发布口径（2026-12-12）：infra 渠道随包依赖 `apps/backend/vendor/infra/*.whl`；用源码/冻结后端的 `--check-infra` 与 `scripts/verify-release.mjs` 判定是否真的在包里（证据见 [facts.md](../../product/facts.md) 证据表 F7）。设置页目前只列渠道文案（`SettingsModal/ScrapeSettingsPanel.vue:89`），**不区分该渠道在本包是否可用**——包内缺失时渠道静默消失，属残留风险。
- 通用：Open Graph 页面抓取、封面/简介/作者等字段候选。
- 抓取结果可在确认时选择应用哪些字段；封面可单独选择。
- 失败/无候选有状态与错误信息，不阻塞其他资源。

## 2. 部分实现 / 缺口

| 能力 | 状态 | 说明 |
|------|------|------|
| 图片站点刮削 | 不做 | 产品上无必要；图片专用适配器不再开发，已决定移除（D-20261129-01） |
| AV 专属站点 | 已实现 | JavBus 公开页刮削 + 本地番号兜底；网络失败保留本地识别（D-20261209-01） |
| 多站点字段合并 | 已实现 | 空值不覆盖旧值；infobox 按 key、别名/图片并集（`catalog_merge.py`） |
| 角色/演员结构化 | 部分 | 已有 resource_persons 女优/监督/厂牌等角色；多站点字段合并未扩展到人物 |
| 自动重试/批量抓取策略 | 部分 | 有任务队列；复杂退避/批量策略未收口 |
| XMP/sidecar | 未实现 | 远期；与库内副本真源冲突 |

## 3. 明确边界

- 不自动应用候选；用户确认后才写 Resource。
- 不把站点 HTML 直接存为富文本/脚本。
- 抓取失败不能把资源标成“已刮削成功”。
- 下载不在此模块；下载统一委托第三方（D-20261007-01）。

## 4. 入口

- `apps/backend/app/scrape/`
- `apps/desktop/src/renderer/src/components/ScrapeConfirmQueue`
- `features/metadata-scrape/`、`features/bilibili-scrape/`、`features/scrape-confirm-ux/`
- `features/image-library-depth/`（N9：图片浏览与 EXIF；图片刮削已移除，D-20261129-01）
