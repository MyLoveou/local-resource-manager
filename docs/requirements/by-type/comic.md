# 漫画（comic） · 需求

> 类型配置：`package` 目录导入、`owned` 存储、内置阅读器、默认显示；扩展名包含图片与 `cbz/zip/cbt/tar/cb7/7z/cbr/rar`。

## 1. 已实现

- 目录/图片包导入；`cbz/zip/cbt/tar/cb7/7z/cbr/rar` 及图片文件可形成漫画 Resource，导入时自动拆页。
- 压缩包只读取图片成员，跳过隐藏文件/`__MACOSX`/非图片，按自然序输出为 `001.png` 等页文件；空包或损坏包按跳过计数，不建立空资源。
- 导入时把每一页登记为 `files`（第 0 页 `role=primary`，其余 `role=page`），按导入自然序即阅读顺序。
- 内置阅读器：`#/read/comic/:id`，支持单页、双页、纵向连续；适应页面/宽度/高度；从左往右/从右往左；缩略图侧栏、全屏、页码滑杆、键盘翻页、预加载与单页加载失败重试。
- 阅读进度：资源级 `comic_progress`，翻页防抖保存，进入时恢复并提示；可从头开始或清除进度。
- 章节/卷：可手动建章节页范围与卷号；导入保存原始页相对名（压缩包为成员名），章节面板「自动拆章」按 `第X话/話/章/回/卷`、`Chapter/Ch./EP`、`Vol.`、纯数字目录识别并生成章节；幂等、跳过与已有章节重叠的范围；识别失败可按「每 N 页」等分兜底（见 `comic-reading-depth`）。
- 页级笔记：每页书签可带 200 字以内笔记，阅读器当前页可编辑/保存/清空；书签列表展示 note 并支持行内编辑；`PATCH …/bookmarks/{id}` 更新笔记，省略 note 的 POST 不再清空已有笔记。
- 卷封面：章节面板按卷分组显示封面，默认取该卷首章起始页；可把当前页设为该卷封面或恢复默认（独立表，不改资源主封面）。
- 合集连续阅读：合集详情「连续阅读漫画（N）」按成员顺序只取漫画进入阅读器；`?collection=id` 携带上下文，顶部显示第 i/N 本、下一本入口与返回合集。
- 消费渠道 `comic` 默认 `embedded`；仍可在设置中改为系统程序或自定义命令。
- 类型能力已标记 `ready`，默认出现在侧栏；封面、`pageCount` 排序、分类、标签、合集、批量、回收站、搜索沿用通用能力。

## 2. 未实现 / 待确认

| 能力 | 状态 | 说明 |
|------|------|------|
| 漫画章/卷结构化 | 已实现（手动 + 自动拆章） | 手动章节页范围与卷号（0070/0071）；自动拆章按原始页名识别规则，缺名时可每 N 页兜底（0082） |
| 逐页书签/笔记 | 已实现 | 0073_comic_bookmarks 的 note 字段 + PATCH 更新；当前页笔记编辑与书签行内编辑；卷封面独立表（0082） |
| 漫画元数据刮削 | 已实现（专用源 + 通用源） | 首选 MangaDex（标题/作者/标签/封面/简介/状态，无需 key），第二源为 infra（禁漫/E-Hentai/nhentai 的本地元数据，只读搜索与详情），Bangumi 兜底；导入后自动入队，确认后写入。发布口径：infra 需随包（`apps/backend/vendor/infra/*.whl`），旧 0.4.4 安装包实测缺渠道，见 [facts.md](../../product/facts.md) 证据表 F7 |
| 压缩包自动拆页 | 已实现 | CBZ/ZIP、CBT/TAR、CB7/7Z 内置；CBR/RAR 依赖外部 UnRAR，缺失时明确报错并跳过 |
| CBR 支持 | 部分 | 需要 py7zr/rarfile 与外部 UnRAR；单元测试覆盖损坏包与 7z，真实 RAR 需环境具备 UnRAR |

## 3. 候选

- 页级截图、章节/卷重命名与拖动排序。
- 封面批量重选。

## 4. 明确不做

- 在线漫画源。
- 图片编辑器/嵌字/翻译。
- 把多张图片目录直接混入 image 类型当漫画。

## 5. 入口

- 后端：`apps/backend/app/library/api/comics.py`、`comics_depth.py`、`app/library/application/comic_chapters.py`、`app/library/application/ingest/comic_archive.py` / `comic_import.py`、`shared/db/migrations/0063_comic_progress.sql`、`0070/0071/0073/0082`
- 前端：`apps/desktop/src/renderer/src/views/ComicReader/`、`views/CollectionDetail/`、`components/ComicChapterPanel/`、`components/ComicBookmarkPanel/`、`hooks/useComic*.ts`、`domain/comicReading.ts` / `comicCollection.ts`
- 导入：`apps/backend/app/library/application/import_service.py` 的 `_ingest_comic`
- `features/library-covers-complete/`
- `features/library-type-platform/`
- `features/comic-reading-depth/`
