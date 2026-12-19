# AV（av） · 需求

> 类型配置：`series` 目录导入、`owned` 存储、系列播放器；结构同番剧，但元数据/演员维度独立。
> 默认分区可见；可在 `domain/visibility.ts` 隐藏。

## 1. 已实现

- 目录导入为作品，季/集/花絮结构可承载多文件作品。
- 内置播放器、合集/详情打开、封面与标签/分类。
- 通用合集、批量、回收站、搜索；作品卡可按集数排序。
- 元数据字段可手动编辑；抓取走通用候选确认框架，AV 已注册本地 `avcode` 与 JavBus 来源。
- 本地番号识别：导入/详情可识别 FC2-PPV、HEYZO、标准 `ABC-123` 等番号，补齐标题、发行日期、片商到 `catalog`；不发起外部请求。AV 资源库的批量选择栏提供「批量识别番号」（`POST /library/resources/av-metadata/batch`，每批 ≤200，逐条返回成功 id 与失败原因，前端按成功/失败计数 + 原因聚合展示）；仍不发起外部请求，也不自动刮削。
- JavBus 元数据刮削：确认候选后读取番号详情页，补齐标题、发行日期、片商、导演、类别、演员与封面；只取公开元数据，不抓取内容，失败时保留本地番号结果。
- 资源-人物角色（女优/监督/厂牌等）可记录；类型能力已标记 `ready`。

## 2. 部分实现 / 未实现

| 能力 | 状态 | 说明 |
|------|------|------|
| 专属站点刮削 | 已实现（JavBus） | 只取公开元数据/封面/演员，不抓内容；网络不可达时回退本地番号 |
| 演员页/双列表 | 未实现 | 已可记录 resource_persons，缺演员维度页与双列表 |
| 多演员/角色 | 部分 | 每位演员可记录角色（resource_persons.character）；缺演员顺序编排 |
| 自动识别番号/标题 | 已实现（本地） | 从目录名/标题识别；无外部查询；批量选择后一键识别，不提供导入后自动开关（默认关的自动开关未做） |
| 封面/剧照批量管理 | 部分 | 通用封面能力可用，AV 专属剧照流程未做 |

## 3. 候选

- 演员页、双列表、作品关联。
- 刮削 provider 插件化：音乐/小说/漫画按平台逐插件适配；AV 保持内置 JavBus，可选成人站点插件默认不启用。
- 与 R3 角色模型的关系：AV 的“演员”是现实人物，不应和虚构角色混表。

## 4. 明确不做

- 在线播放/分享。
- 自动抓取未确认的站点内容并写入。
- 抓取站点正文/图集/视频流；只读取公开元数据与封面。
- 把 AV 合并进 anime 类型。

## 5. 入口

- `apps/backend/app/library/domain/av_metadata.py`
- `apps/backend/app/library/api/resources.py` 的 `POST /{resource_id}/av-metadata`
- `apps/backend/app/library/api/resources.py` 的 `POST /av-metadata/batch`（批量本地识别）
- `apps/backend/app/library/application/av_recognition.py`（单条/批量共用的识别与失败原因）
- `apps/desktop/src/renderer/src/hooks/useAvBatchRecognition.ts`、`components/ToolBar/BatchBar.vue`（AV 资源库批量选择栏）
- `apps/backend/app/scrape/application/providers/avcode.py`
- `apps/backend/app/scrape/application/providers/javbus.py`
- `features/anime-av-types/`（系列结构）
- `features/metadata-scrape/`（通用抓取框架）
