# 2026-12-17 功能审查：人脸识别 / 游戏备份 / 顶栏搜索入口 / 漫画 / 游戏路径面板

> 方式：只读代码审查 + 对照既有需求/决策/审查报告 + 实际启动 Electron 观察（f53a5b3 已修 `/library/:type` 运行时崩溃后）。
> 口径：只回答「现在是什么」；建议与「待确认」单列，不写成已拍板或已实现。
> 本轮不改业务代码（审查期间只做了已提交的 VirtualGrid 运行修复 f53a5b3），并按 `project-spec` 为第 3、5 项起草 L1 需求 + L2 设计（设计待确认，不进入 apply）。

## 结论速览

| # | 项 | 结论 |
|---|---|---|
| 1 | 图像「人脸识别」 | **没有人脸识别（身份识别）实现**。现有的是 **YOLOv8n 人数检测**（只数人框）+ Chinese-CLIP 语义向量/以图搜图 + dHash 重复图 + OCR/WD14/VLM 文案；人脸只在需求文档里作为 P2/P3（opt-in）候选 |
| 2 | 游戏存档备份 | 每游戏 zip 快照：手动备份、启动前自动备份（勾选后）、恢复前先自动保一份 pre-restore 备份；恢复/删除/列表 API 齐全。**缺口**：无保留策略/轮转、自动备份失败静默、逐文件 OSError 被吞、无进度/取消、声明大小当炸弹上限等 |
| 3 | AI / 搜索 / 命令同框 | **确认问题**：顶栏唯一输入框 placeholder 写「搜索资源、命令或 AI」，实际只做资源搜索（跳 `/search`）；命令面板从未实现，AI 另有独立入口。一个控件承诺三种心智模型 → 应按用户意见拆开（见 `topbar-entry-separation` 设计） |
| 4 | 漫画是否还有缺陷 | **无已知阻断级缺陷**（刚修掉一个影响所有资源库含漫画的 TDZ 崩溃 f53a5b3）。仍有 1 组低危 provider 边界缺陷（上次审计 L5/L6 至今未修）、E-Hentai 上游搜索 selector 失效、导入即自动搜索 3 个 18+ 站点、前后端消费方式漂移、CBR/RAR 依赖外部 UnRAR、自动拆章未做等 |
| 5 | 游戏元数据/配置面板路径输入 | **确认问题**：`GameSavePanel.vue` 的 存档目录（textarea）、工作目录（input）、启动项可执行文件（input）都是手输。全仓扫描后**仅这 3 处**仍为手输；工作目录添加弹窗、系统路径/监视目录设置、合集导出、AI 模型 exe 选择、字幕/封面文件选择都已用系统选择器。设计见 `game-path-picker` |

---

## 1. 图像「人脸识别」是基于什么实现的？

**答案：没有人脸识别。** 仓库里没有 face detection / face embedding / 人脸聚类代码（全仓无 `face_recognition`/`insightface`/`facenet`/`retinaface` 等实现；`requirements.txt` 也没有相关依赖）。

当前图像 AI 的实际组成（都是「人数/语义/文本」，不能认人）：

| 能力 | 实现 | 证据 |
|---|---|---|
| 图片语义向量 / 以图搜图 | Chinese-CLIP ViT-B/16（ONNX quantized，512 维，本地 `models/`） | `apps/backend/app/ai/infrastructure/model_store.py:14-32`（模型与下载地址）；`ai/application/search.py:38` 等 |
| **人数检测**（不是人脸） | `PersonDetector`：YOLOv8n 检测 ONNX（`person_detector.onnx`，COCO `_PERSON_CLASS = 0`），只输出 `count / width / height / confidence` | `ai/infrastructure/person_detector.py:1-16, 70-133`；`model_store.py:19-32`；索引入口 `ai/application/image_index.py:80,163`；作为 `person_count` 属性参与检索 `ai/application/query.py:68-88` |
| 重复图 | `image_hash.py` dHash | `ai/application/search.py:25` |
| 图片标签/文案/OCR | WD14（SmilingWolf）、RapidOCR、可配置 VLM/Ollama 文案 | `ai/infrastructure/anime_tagger.py`、`image_ocr.py`、`caption_provider.py`；facts.md:74 |

也就是说，如果你在界面上看到「人物/人数」相关的结果，那是 **YOLOv8n 数画面中有几个人**，不是识别是谁。

**人脸识别在需求里只是候选，未立项/未实现**：
- `todo.md:127`「P2 本地人脸识别与模型管理（参考 digiKam）」未勾选。
- `docs/requirements/features/image-similarity/设计.md:525-635`：人脸仅是 P3，且「opt-in 时补充」；默认不做人脸身份库。
- `docs/requirements/features/photo-management-next/需求.md:140-157`：R4 人脸识别与模型管理（P2）；提及候选技术（InsightFace SCRFD + ArcFace 等）但无实现。
- `docs/product/facts.md:105`：角色/人脸 R3/R4 仍写 OUT；facts 里也无任何已落地的人脸能力。

若后续要做，需先 L1/L2 设计（隐私敏感：本地、opt-in、可删除、只建议不自动命名）。**本轮不动。**

---

## 2. 游戏管理的备份是如何处理的？

### 现有机制

- 配置存在 `resource.extra["game"]`（`savePaths` 绝对路径数组 ≤10、`autoBackup`、`workingDirectory`、`launches[]`、`engine` 等），无新表：`apps/backend/app/library/api/game_saves.py:42-60, 113-127, 138-184`。
- **备份目录**：设置里的 `backup_dir`（`view.system.backup_dir`，即设置→系统路径里的备份目录）→ `…/game-saves/<resourceId>/`：`game_saves.py:187-189`。
- **手动备份** `POST /library/resources/{id}/game-saves/backup`：把配置的每个存档路径（文件或目录）递归压成 `YYYYMMDD-HHMMSS-ffffff.zip`；目录内写 `manifest.json`（路径索引→原路径、kind、resourceId、createdAt）；无文件则 422「存档目录不存在或没有文件」：`game_saves.py:192-221, 297-320`。
- **启动前自动备份**：`POST …/game-config/launch`，当 `autoBackup=true` 且有存在的存档路径时先 zip 成 `auto-<时间戳>.zip` 再 `subprocess.Popen` 启动第一个 launch 项；备份失败（OSError/0 文件）静默返回 `backup:null`，不阻止启动；随后 `start_game(source="launch")` 记会话：`game_saves.py:230-254, 257-283`；前端勾选框 `InfoPanel/GameSavePanel.vue:88-90`，提示 `useGameSaves.ts:77-93`。
- **列出** `GET …/game-saves` 按 mtime 倒序：`game_saves.py:286-294`。
- **恢复** `POST …/game-saves/{name}/restore`：游戏运行中 409；先对当前存档再做一份 `pre-restore-<时间戳>.zip`（有内容才保留），再按 manifest 回写；带路径穿越 `_safe_target` 防护、成员数 ≤20000、声明解压总量 ≤2GB：`game_restore.py:30-31, 79-132, 135-178`。
- **删除** `DELETE …/game-saves/{name}`：文件名只允许当前游戏备份目录内的 `*.zip`：`game_restore.py:45-58, 181-194`。

### 审查发现（建议，未改）

| 级别 | 发现 | 证据 |
|---|---|---|
| 中 | 无保留策略/轮转：每次启动都新增 `auto-*` zip，永远不清理；大存档长期会吃掉备份盘 | `game_saves.py:240-254`；无 prune 调用（仅前端逐条删除 `game_restore.py:181`） |
| 中 | 恢复的「2GB 炸弹上限」用的是 zip 中央目录声明的 `info.file_size`（可伪造），不是流式实际计数；且恢复直接覆盖原文件、无事务/回滚 | `game_restore.py:93-100, 128-130` |
| 中 | 自动备份失败静默（OSError / 0 文件均返回 None，启动照常），用户不知这次没备份上 | `game_saves.py:243-253` |
| 低 | `_zip_paths` 逐文件 `except OSError: continue` 吞错，备份可能缺文件但看起来成功；无 manifest 校验和 | `game_saves.py:212-219` |
| 低 | 备份/恢复只在 `asyncio.to_thread` 同步跑，无进度、无取消；大目录可能很久 | `game_saves.py:245-248, 311-316`；`game_restore.py:157-170` |
| 低 | 自动备份只在「启动游戏」时触发（且只对 `launches[0]`）；不覆盖手动启动的游戏，也没有退出后/定时备份 | `game_saves.py:257-283` |

结论：机制是 **本地 zip 快照（手动 + 启动前自动 + 恢复前自动）**，够用且非破坏式（恢复前会留后手）；上面是下一批可评估的缺口，不阻塞使用。

---

## 3. AI 功能：搜索资源、命令或 AI 不该在一个输入框里

**确认：这是真实的设计/文案问题，不只是观感。**

- 顶栏唯一输入框的 placeholder 就是 `searchResourcesCommandsOrAi`「搜索资源、命令或 AI」：`apps/desktop/src/renderer/src/ui/layouts/ToolBar/index.vue:3-11`（en: `Search resources, commands, or AI`，locales/en.ts:1390）。
- 但它的行为只有一种：`goGlobalSearch` 把非空串写到 `browse` 并 `router.push('/search?q=…')`：`ToolBar/index.vue:317-340`；`views/Search/index.vue:18-23` 只有 `<ResourceBrowser>`——**只搜资源**。
- 「命令」没有任何运行时实现：全仓无 command palette / Ctrl+K 处理；仅 `docs/requirements/features/ui-shell-redesign/设计.md:59,210` 写了「全局搜索常驻；Ctrl/Cmd+K 打开命令面板」「命令面板作为键盘入口」——属于未落地的设计稿。
- 「AI」也根本没走输入框：顶栏另一个 `AI` 下拉（`ToolBar/index.vue:20-22, 163-190`）进助手/中心/搜图/模型/任务/建议；AI 助手有自己的对话输入（`AssistantChatModal`）。所以现在这个输入框 **承诺了三件事、只做了一件**，用户无法预期会发生什么。

用户方向：**不要合并**。这与仓库 `ui-shell-redesign` 的原始设计（全局搜索与命令面板分开）一致。已起草：
- `docs/requirements/features/topbar-entry-separation/需求.md`（L1 草案）
- `docs/requirements/features/topbar-entry-separation/设计.md`（L2，设计待确认）
要点：搜索框只说「搜索资源」且只做资源搜索；命令面板独立入口（Ctrl/Cmd+K、可键盘操作）；AI 入口保持现有独立入口，不进搜索框。**本轮未改代码，待确认后再 apply。**

---

## 4. 漫画功能是否还存在缺陷？

审查依据：当前 `docs/requirements/by-type/comic.md`、`docs/reviews/2026-12-12-audit/07-feature-implementation.md`、`02-backend-correctness.md`，以及本轮对 `infra_comics.py`、`type_profile.py`、`consumeResource.ts` 的复核；实际启动 Electron 后逐区点击（含漫画页）无报错。

### 已确认且已修（不用再当缺陷）
路由双前缀导致 OCR/歌词 404（B1）、迁移无事务（B2）、隐私门、导入短事务、刮削超时、键盘可达、infra 依赖进包、文档漂移、对比度、chunk、i18n 等。**今天还修掉了 `VirtualGrid` 的 TDZ 崩溃（f53a5b3，之前所有 `/library/:type` 含漫画都会白屏错误边界）。**

### 仍存在的缺陷 / 待决（按优先级）

| 级别 | 问题 | 证据 |
|---|---|---|
| 中（策略待拍板） | **漫画导入即自动刮削** 会无提示向 3 个含 18+ 站点（jmcomic/ehentai/nhentai）发搜索；无按站点开关/确认。这是既有 `enqueue_after_import=True` 被 infra 扩面 | `scrape/application/providers/__init__.py:170`；`infra_comics.py:15`（PLATFORMS）；`docs/reviews/.../02` L7 |
| 低（provider 边界，上次审计 L5/L6 至今未修） | `hub = self._open()` 在 try 外（import/构造异常不被包装成 RuntimeError）；`payload.get(...)` 前无 `isinstance(payload, dict)`；`keyword` 无 200 字上限（超长漫画标题→上游 InvalidParamsError→整条渠道失败）；detail 只认 `item.title`（nhentai 英文题为空→「缺少标题」）；ehentai `raw.token` 缺失时仍产候选但 detail 必败 | `infra_comics.py:149, 157, 146, 211-213, 192-224`；`02-backend-correctness.md` §L5/L6 |
| 低（上游依赖） | **E-Hentai 搜索恒 0 条**：infra 规则 selector `table.itr` 与当前搜索页不符（返回 0 且无 error），暂无上游修复；provider 只在该平台报错且无其它命中时才提示，用户看到的是「没有候选」 | `infra-comics` 实测 & D-20261212-02 状态行 |
| 低（真源漂移） | 后端 `TypeProfile.COMIC.consume_kind = "shell-open"`，前端默认 `comic: 'embedded'`（内嵌阅读器）；文档说内嵌。谁读后端的 consume_kind 会得到相反答案（07 F-06 类型真源漂移未清） | `library/domain/type_profile.py` 的 `TypeProfile(ResourceType.COMIC … "shell-open" …)`；`application/consume/consumeResource.ts:26-35` |
| 低（已知限制） | CBR/RAR 依赖外部 UnRAR；缺失时明确报错并跳过（文档已写「部分」） | `by-type/comic.md:22-23` |
| 候选未实现 | 自动拆章（仅手动章节/卷）、页级笔记、卷封面、合集级连续阅读；ComicReader 741 行未抽 hook（05 M-05，可维护性） | `by-type/comic.md:19-20,25-30`；05 报告 |

**结论**：主流程（导入拆页、阅读器、进度、书签、手动章节/卷、MangaDex + infra + Bangumi 三源刮削/确认回填、封面、i18n、键盘可达）已修复且可用；**没有新的阻断级问题**。剩余是一批低危 provider 边界缺陷 + 一项需要你拍板的隐私策略（导入自动搜 18+ 站）+ 真源漂移。

**建议下一小批（S）**：修 `infra_comics.py` 的 5 个边界 + `TypeProfile.COMIC.consume_kind` 与前端对齐 + 漫画路由的自动刮削策略（需先定：保持自动 / 默认仅 MangaDex+Bangumi / 每次确认）。这些是 bug/策略类，若你确认后走 `project-spec-fix` 即可，不需要先设计新能力。

---

## 5. 游戏元数据面板：存档目录应通过选择而来；其他地方也有同类问题

**确认问题**。`apps/desktop/src/renderer/src/components/InfoPanel/GameSavePanel.vue`：

- `:39-49` 存档目录：`NInput type="textarea"`，placeholder「每行一个绝对路径，例如 …」，靠换行手工输入多个路径。
- `:54-56` 启动参数（本应手输，OK）；`:60-63` 工作目录：普通文本 input。
- `:77-81` 启动项「可执行文件路径」：文本 input，需手打 `C:\…\game.exe`。
- `:34-36, 220-226` 的「应用识别结果」把检测到的 savePaths **直接覆盖**到 textarea 文本里；`:211-218` 的识别只返回建议，没有逐条勾选。

### 「其他地方」全仓扫描结果

可用选择器：preload 已暴露 `selectDirectory()`（`apps/desktop/src/preload/index.ts:77-78`）、`selectFiles(filters)`（`:74-75`）。已在用选择器的地方：`SystemPathsPanel.vue`（备份/数据路径）、`WatchSettingsPanel.vue`（监视目录）、`WorkDirectoryModal/index.vue`（目录 + 手输二选一，已带「选择目录…」）、`useCollectionDetail.ts`（合集导出目录）、`AIModelsPanel.vue`（Ollama exe）、`useEpisodeMaintenance.ts` / `useInfoPanelActions.ts` / `useInfoPanelDraft.ts`（视频/字幕/封面文件）。

按 `v-model` 路径字段 + placeholder 全量扫描后，**仍未接系统选择器的只有 GameSavePanel 的 3 个字段**（存档目录 textarea、工作目录 input、启动项 exe input）。所以「其他地方」在本仓当前就是这同一面板里的另两处 + 识别结果的呈现；没有别的页面漏改。是否需要把「工作目录添加」的手输保留（它已提供选择）不在本次必要范围。

已起草：
- `docs/requirements/features/game-path-picker/需求.md`（L1 草案）
- `docs/requirements/features/game-path-picker/设计.md`（L2，设计待确认）
方向：存档目录改为「列表 + 添加目录（系统目录选择）」；工作目录加目录选择器 + 清空；启动项 exe 用文件选择器（过滤 `.exe/.bat/.cmd/.lnk`，与后端 `GAME_LAUNCH_EXTENSIONS` 一致）；识别结果的存档路径建议逐条「添加」而不是覆盖；手动输入保留为次级入口（是否保留待确认）。不改后端 API/校验。

---

## 6. 待用户确认 / 下一步

1. 是否按 `topbar-entry-separation` 的 L2 设计进入 L3/实现？（命令面板 MVP 命令集、快捷键范围见该文档「开放问题」）
2. 是否按 `game-path-picker` 的 L2 设计进入实现？（存档目录是否保留手动输入、识别结果是否逐条添加等待确认）
3. 漫画低危缺陷（L5/L6 + consume 漂移）是否直接走 fix 批？**漫画导入自动搜索 18+ 站点**要保留、限定渠道、还是改成手动确认？
4. 游戏备份缺口（保留策略、自动备份失败提示、恢复上限）是否排下一批？

> 按 `project-spec`：本轮到 L2 设计为止，**未写业务代码**；等你确认设计后我再写实现方案/L3、openspec change 与 tests.md，再 apply。
