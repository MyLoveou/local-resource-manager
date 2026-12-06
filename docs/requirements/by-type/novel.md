# 小说（novel） · 需求

> 类型配置：`file` 导入、`owned` 存储、内置阅读器；扩展名 `epub/pdf/txt/html/htm/mobi/azw3`。
> 当前定位是“内置阅读器 + 可选系统程序”；EPUB/PDF/TXT 可直接阅读。

## 1. 已实现

- EPUB/PDF/TXT 等文件导入，复制入库、sha256 去重。
- 内置阅读器 `#/read/:id`：目录/章节、滚动预加载、字号/行距/主题、原版与文本双模式、独立窗口与内嵌入口。
- 阅读进度、书签导入、跨章节搜索与替换、章节文本编辑持久化。
- 文件名解析规则集与多级正则、自动归类；EPUB 目录/章节解析与 TOC 回填。
- MOBI/AZW3 解析；PDF 扫描版无文字层时自动用本地 OCR 逐页识别。
- PDF 页批注：按页记录备注，存入数据库，不改原 PDF；阅读器顶部可查看/新增/删除。
- 系统程序打开仍保留；合集/详情统一消费入口。
- 分类、标签、合集、批量、回收站、搜索。

## 2. 未实现 / 待确认

| 能力 | 状态 | 说明 |
|------|------|------|
| MOBI/AZW3 解析 | 已实现 | `mobi` 解包：KF8 走 EPUB、MOBI7 走 HTML 分章；文本模式阅读 |
| PDF 扫描版 OCR | 已实现 | 无文字层时 pypdfium2 渲染 + RapidOCR，最多 200 页；首次打开较慢 |
| PDF 批注 | 已实现 | 页级备注，`pdf_annotations` 表；不改原文件 |
| EPUB CFI 精确回填 | 已实现 | epub.js CFI 作为原生模式 locator 持久化 |
| 跨章节批量替换 | 未实现 | 仅单章节 |
| 原生模式搜索/替换 | 未实现 | 文本模式可用 |

## 3. 候选

- 作者/系列/出版社结构化字段。
- 与工作目录的“待读/在读”状态结合。

## 4. 明确不做

- 在线小说站/书源。
- 排版编辑器/格式转换。
- 把漫画/小说合并成同一类型。

## 5. 入口

- `apps/backend/app/library/api/novels.py`
- `apps/desktop/src/renderer/src/views/NovelReader/`
- `apps/desktop/src/renderer/src/hooks/useNovel.ts`
- `apps/backend/app/library/application/novel_*`
