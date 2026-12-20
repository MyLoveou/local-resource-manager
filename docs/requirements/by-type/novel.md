# 小说（novel） · 需求

> 类型配置：`file` 导入、`owned` 存储、内置阅读器；扩展名 `epub/pdf/txt/html/htm/mobi/azw3`。
> 当前定位是“内置阅读器 + 可选系统程序”；EPUB/PDF/TXT 可直接阅读。
> infra 渠道依赖本地可编辑安装的 `myloveou-infra-*`，未安装时只影响该渠道。

## 1. 已实现

- EPUB/PDF/TXT 等文件导入，复制入库、sha256 去重。
- 内置阅读器 `#/read/:id`：目录/章节、滚动预加载、字号/行距/主题、原版与文本双模式、独立窗口与内嵌入口。
- 阅读进度、书签导入、跨章节搜索与替换、章节文本编辑持久化。
- 文件名解析规则集与多级正则、自动归类；EPUB 目录/章节解析与 TOC 回填。
- MOBI/AZW3 解析；PDF 扫描版无文字层时自动用**内置 RapidOCR** 逐页识别（后台任务 + sha256 缓存）。
- 阅读器「提取文本」与自动阅读走同一套内置 RapidOCR（`ai/infrastructure/image_ocr.py` → `library/application/ocr.py`）；支持 `chi_sim` / `eng`，无需安装 Tesseract 或语言包；`psm` 参数仅为旧 API 兼容保留、不再影响识别。
- PDF 页批注：按页记录备注，存入数据库，不改原 PDF；阅读器顶部可查看/新增/删除。
- EPUB 原生模式使用 epub.js CFI 作为 locator 持久化，章节定位可回填。
- 系统程序打开仍保留；合集/详情统一消费入口。
- 分类、标签、合集、批量、回收站、搜索。
- 在线元数据渠道（infra）：番茄小说、起点中文网、刺猬猫；只取书名/作者/简介/封面/标签/字数，不下载目录或正文。

## 2. 未实现 / 待确认

| 能力 | 状态 | 说明 |
|------|------|------|
| 跨章节批量替换 | 未实现 | 仅单章节 |
| 原生模式搜索/替换 | 未实现 | 文本模式可用 |
| 更多网文平台 | 待适配 | 通过 infra adapter 增加，不在应用内直连 |

## 3. 候选

- 作者/系列/出版社结构化字段。
- 与工作目录的“待读/在读”状态结合。

## 4. 明确不做

- 在线小说站正文下载/书源；元数据查询不算。
- 排版编辑器/格式转换。
- 把漫画/小说合并成同一类型。

## 5. 入口

- `apps/backend/app/library/api/novels.py`
- `apps/backend/app/scrape/application/providers/infra_novels.py`
- `apps/desktop/src/renderer/src/views/NovelReader/`
- `apps/desktop/src/renderer/src/hooks/useNovel.ts`
- `apps/backend/app/library/application/novel_*`
