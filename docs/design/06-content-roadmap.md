# 内容路线图（2026-12）

> 状态：方向已定稿，按阶段实现。技术选型优先复用项目已有能力，新增依赖须先在
> [decisions.md](../product/decisions.md) 记录理由。实现遵循
> [coding-conventions.md](../standards/coding-conventions.md)、设计令牌与门禁。

## 一、原则

1. **类型是能力表，不是分支**：新类型只登记 `TypeProfile` / `TypeCapability`，禁止再散落
   `if type == ...` 白名单；链路（导入、封面、刮削、消费、计数）从表派生。
2. **作品与文件分离**：资源是作品，`resource_files` 是物理文件；同一作品多文件用
   角色/版本表达，不复制资源行。
3. **系列是独立实体**：系列不绑定某一类型，用成员表把任意作品按顺序挂进来；番剧的
   季/集仍是作品内部结构，两者不混用。
4. **外部能力可缺席**：TMDB/豆瓣/RAW 解码等都可能没有 key 或依赖，必须优雅降级到手工输入
   或系统打开，不阻断导入与浏览。
5. **迁移只增不改**：结构变更一律新迁移；不在旧迁移上改。
6. **先本地、后联网**：能在本地解析的（LRC、EPUB、EXIF、主色）不依赖网络；联网只用于
   元数据补充，且可关闭。

## 二、阶段与依赖

### Phase 0 · 类型底座 + 电影（代码完成，待手验）

- 新增 `movie` 类型：单文件、`overlay-video` 消费、TMDB/Bilibili 刮削、支持合集与演员。
- 把 `movie` 纳入现有视频链路（导入、探测、封面、计数、AI 未种子类型），不引入新表；
  因 `resources.type` 有 CHECK 约束，新增迁移 `0053_resource_movie_type.sql` 重建表。
- 更新能力矩阵与侧栏；`/library/movie` 自动出现。
- 验收：导入一部电影、刮削、播放、加入合集、演员页可见；全量门禁绿。

### Phase 1 · 通用系列 + 同一作品多文件（已完成）

- 新表 `franchises`（id/name/description/cover_file_id）与 `franchise_items`
  （franchise_id/resource_id/position/note），迁移 0054；任意类型可入系列。
- 系列页展示有序成员；电影合集与番剧季不互相替代。
- 已实现：`GET/POST /library/franchises`、`GET/PATCH/DELETE /{id}`、成员增删与
  `PATCH /{id}/items/order`；前端 `/franchises` 与 `/franchises/:id`，入口在「组织」。
- 多文件：`episode_files`（episode_id/file_id/label/position）迁移 0055；
  `episodes.file_id` 仍是默认版本，同一集可添加备选并切换默认；删除默认版本先切默认。
  前端每集「更多 → 版本管理」。
- 验收：一部电影加入两个系列；同一集切换两个版本；删除主文件不丢其他版本。

### Phase 2 · 番剧/AV 第二刀

- 集映射编辑：改季/集、批量重排、合并/拆分季；已有 `episode_edit` 扩展批量接口。
  - 2026-12-05：批量改季/集号已落地（`POST /resources/{rid}/episodes/batch`，整批校验目标槽位，支持交换；前端每集「更多 → 批量调整集号」）。
  - 2026-12-05：同一集多版本已落地（`episode_files` + `GET/POST/DELETE /resources/{rid}/episodes/{eid}/files` 与设默认；前端每集「更多 → 版本管理」）。
  - 2026-12-05：本季文件规范命名（`POST /episodes/rename-files`，可预览）与整集转特典（`POST /episodes/to-extra`）已落地。
  - 2026-12-05：合并/拆分季已落地（`POST /seasons/merge`、`POST /seasons/split`，SeasonPanel 入口，拆分后集号连续）。
- 增删集：从文件选择器补集、删除集（保留文件或移入回收站）。
  - 2026-12-05：追加集已有；删除集走 Windows 回收站，删文件失败回滚 DB。
- 女优：AV 用 `persons` + `resource_persons.role`（女优/监督/厂牌），作者页复用。
  - 2026-12-05：AV 信息栏已可逐人标注角色（`PATCH /resources/{rid}/persons/{pid}`，`PersonBrief.role`），非 AV 不显示角色选择。
- 集封面：`episodes.cover_file_id` 已有，补 UI 上传/选择与列表角标。
  - 2026-12-05：每集「更多 → 换封面/恢复默认封面」与「补封面」已可用，列表显示封面角标。
- 特典：已有 `is_extra`，补批量标记与独立筛选。
- 验收：一个 AV 作品改映射、加两集、标女优、换集封面、移特典。

### Phase 3 · 音乐、图片、小说

- 音乐：`HTMLAudio` + Media Session API 做后台播放/系统媒体键；队列 store；LRC/VTT
  解析（本地纯函数，无新依赖）；歌词滚动与偏移；切歌/循环/随机。
  - 2026-12-05：后台播放/系统媒体键（Media Session）、自动下一首、列表/单曲循环、随机播放已落地；歌词 sidecar（LRC/VTT）解析、滚动高亮与点击 seek 已落地，手动偏移与内嵌标签未做。
- GIF：图片查看器支持动图暂停/播放（暂停冻结当前帧，继续从第一帧重播）；HEIC：先尝试原生解码，失败走 `shell.openPath`
  交给系统（不引入 ImageMagick）。
- 图片深度：Pillow 读 EXIF/ICC/主色（quantize），XMP 用可选 `exiftool`；按拍摄时间+感知
  hash 做堆叠；幻灯片与双图对比在渲染层；RAW 用可选 `rawpy` 取内嵌预览，缺依赖则外部打开。
  - 2026-12-05：ICC 描述、色彩空间、主色已随导入落库并在信息栏展示（`D-20261205-19`）；连拍堆叠、双图对比、RAW 未做。
- 小说：EPUB 用标准库 zipfile 解析 OPF/NCX（不引入 ebooklib）；TXT 用正则分章；PDF 用 pypdf 按页提取；MOBI 交给
  系统/Calibre；元数据刮削走 Google Books + Open Library（无需 key），作者取 infobox「作者/原作」，失败保留手工。
  - 2026-12-05：EPUB（zip+OPF/NCX）与 TXT（正则分章）已落地；阅读页完成原版/文本双模式（EPUB 用 epub.js、PDF 用 Chromium viewer）、全书搜索/替换/编辑持久化、阅读样式、清理规则集与进度保存（`D-20261205-21`/`D-20261205-22`）；元数据搜索与回填已落地（`providers/books.py`，`D-20261205-17`）；未做 MOBI/AZW3。
- 验收：播放一首歌锁屏可切歌；HEIC 能打开；同一秒三张连拍堆叠；EPUB 目录可跳章。

### Phase 4 · 游戏时长、AI 助手

- 游戏时长（已完成）：启动游戏时记录 `game_sessions`（resource_id/started_at/last_seen_at/ended_at/duration_seconds）；
  信息栏每 30 秒心跳，psutil 轮询启动文件/目录匹配进程，消失 90 秒后关闭；详情显示总时长/次数/最近游玩。
- AI 助手：复用现有 provider 抽象与流式接口；工具只读（搜索库、统计、找相似），
  破坏性操作需二次确认；对话落 `assistant_messages`；无 key 时隐藏入口。
  - 2026-12-05：基础对话已落地（`D-20261205-18`）：可配 Ollama/OpenAI 兼容、模型不可用时内置说明兜底；工具调用与对话持久化未做。
- 验收：启动游戏 10 分钟能在详情看到时长；助手能回答「上周加了哪些番」。

## 三、技术选型

| 能力 | 选择 | 理由 / 降级 |
| --- | --- | --- |
| 电影元数据 | TMDB v3（已有 `TmdbProvider`） | 已有 provider；无 key 时手工，Bilibili 兜底 |
| 通用系列 | 新 `series` + `series_items` | 不把系列塞进某一资源类型；成员可跨类型 |
| 多文件 | `episode_files` / `resource_files.role` | 复用现有文件表，避免复制资源 |
| 音乐播放 | HTMLAudio + Media Session | 零依赖、系统媒体键原生支持 |
| 歌词 | 自写 LRC/VTT 解析 | 格式简单，避免引入维护中的库 |
| GIF/HEIC | 原生 `<img>` / `shell.openPath` | 不引入解码依赖；系统 HEIF 扩展可选 |
| EXIF/主色 | Pillow（已有） | 已在依赖内；XMP 用 exiftool 可选 |
| RAW | `rawpy` 可选 extra | 体积大，缺失时外部打开 |
| EPUB | `ebooklib` + BeautifulSoup | 成熟、纯 Python；TXT 不依赖 |
| 游戏时长 | `psutil` | 跨平台进程树；不写驱动 |
| AI 助手 | 现有 OpenAI 兼容/Ollama provider | 复用设置与密钥；工具调用白名单 |

## 四、样式与代码规范

- 新页面用 `p-page` / `sm-page` 壳与设计令牌；不新增裸 hex/px，令牌门禁会拦。
- 组件 ≤500 行；逻辑进 hooks/domain；类型不进 `views`。
- 所有文案走 `t()`，新 key 同步 `zh-CN.ts` / `en.ts`；不新增哈希键。
- 后端新端点进 `library/api/*`，用例进 `application/*`，SQL 进 `infrastructure/*`；
  新表/列必须有迁移与测试。
- 每阶段结束跑 `pnpm check:desktop` + 目标 pytest；发布前 `pnpm release:win`。

## 五、验收顺序

1. Phase 0 电影：导入→刮削→播放→合集→演员。
2. Phase 1 系列/多文件：系列页、版本切换、删除保护。
3. Phase 2 番剧/AV：映射、增删集、女优、集封面、特典。
4. Phase 3 媒体：音乐后台、GIF/HEIC、图片深度、小说目录。
5. Phase 4 游戏/AI：时长统计、助手只读工具。
