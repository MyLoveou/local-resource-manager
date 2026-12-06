# 漫画（comic） · 需求

> 类型配置：`package` 目录导入、`owned` 存储、内置阅读器、默认显示；扩展名包含图片与 `cbz/cbr`。

## 1. 已实现

- 目录/图片包导入；`cbz/cbr` 及图片文件可形成漫画 Resource。
- 导入时把每一页登记为 `files`（第 0 页 `role=primary`，其余 `role=page`），按导入自然序即阅读顺序。
- 内置阅读器：`#/read/comic/:id`，支持单页、双页、纵向连续；适应页面/宽度/高度；从左往右/从右往左；缩略图侧栏、全屏、页码滑杆、键盘翻页、预加载与单页加载失败重试。
- 阅读进度：资源级 `comic_progress`，翻页防抖保存，进入时恢复并提示；可从头开始或清除进度。
- 消费渠道 `comic` 默认 `embedded`；仍可在设置中改为系统程序或自定义命令。
- 类型能力已标记 `ready`，默认出现在侧栏；封面、`pageCount` 排序、分类、标签、合集、批量、回收站、搜索沿用通用能力。

## 2. 未实现 / 待确认

| 能力 | 状态 | 说明 |
|------|------|------|
| 漫画章/卷结构化 | 已实现（手动） | 可手动建章节页范围与卷号（0070/0071）；自动拆章未做 |
| 逐页书签/笔记 | 书签已实现，笔记未做 | 0067_comic_bookmarks；页级书签面板 |
| 漫画元数据刮削 | 已实现（通用来源） | 漫画路由到 Bangumi 条目搜索，手动确认；无漫画专用站点 |
| CBR 支持 | 部分 | 依赖系统/解压能力，未单独验收 |

## 3. 候选

- 自动拆章、卷封面与合集级连续阅读。
- 页级备注与截图。
- 封面批量重选。

## 4. 明确不做

- 在线漫画源。
- 图片编辑器/嵌字/翻译。
- 把多张图片目录直接混入 image 类型当漫画。

## 5. 入口

- 后端：`apps/backend/app/library/api/comics.py`、`apps/backend/app/shared/db/migrations/0063_comic_progress.sql`
- 前端：`apps/desktop/src/renderer/src/views/ComicReader/`、`apps/desktop/src/renderer/src/hooks/useComic.ts`
- 导入：`apps/backend/app/library/application/import_service.py` 的 `_ingest_comic`
- `features/library-covers-complete/`
- `features/library-type-platform/`
