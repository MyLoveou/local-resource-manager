# 游戏（game）· 需求

> 类型配置：`package` 目录导入、默认 `indexed`（只登记路径，可选手动复制）、系统启动。
> 游戏不是“下载器”，也不默认托管大体积文件。

## 1. 已实现

- 目录登记、启动项/可执行文件识别（exe/bat/cmd/lnk）。
- 启动/打开；合集、详情统一消费入口。
- 封面：exe 图标、lnk、用户封面等通用能力。
- 分类、标签、合集、批量、回收站、搜索。
- 游戏库“最近启动”按最近一次成功启动排序；统计启动次数与游玩时长（`game_sessions` 心跳）。
- 存档管理：配置多个绝对存档目录、一键 ZIP 备份、按时间列出备份、打开备份目录；支持从备份恢复（覆盖前自动再备份一次）与删除备份，游戏运行中禁止恢复。
- 启动配置：启动参数、工作目录、多启动项（名称/路径/参数），可从详情页直接启动。
- 启动前自动备份：可开启“启动前自动备份存档”，启动时先写一份 `auto-*.zip`，再拉起游戏。
- 引擎识别：导入时与详情页“识别引擎”会识别 Ren'Py、RPG Maker（MV/MZ/RGSS）、AliceSoft、BGI/Ethornell、Majiro、YU-RIS、RealLive、CMVS、AdvHD、KiriKiri、Wolf、NScripter、CatSystem2、Artemis、Unity、Godot、GameMaker，并建议启动项与存档目录；识别结果需用户确认后保存。
- 元数据刮削：游戏类型路由到 Bangumi 条目搜索，手动确认候选；无 IGDB 专用源。
- 存储可选 `indexed`/`owned`；默认只登记，避免复制整个游戏。

## 2. 未实现 / 待确认

| 能力 | 状态 | 说明 |
|------|------|------|
| 游戏元数据刮削 | 已实现（通用来源） | Bangumi 条目搜索 + 手动确认；无 IGDB 专用源 |
| 安装/卸载管理 | OUT | 只登记与启动，不接管安装 |
| 存档自动发现 | 已实现（启发式） | 识别常见引擎的存档目录；未命中时回退手动配置 |
| 云存档同步 | 未实现 | 不做云盘同步 |
| 多启动项默认选择 | 部分 | 当前详情页启动第一项；可在配置中调整顺序 |

## 3. 候选

- 游戏库视图（封面墙、最近游玩）。
- 兼容层（Proton/Wine）配置。
- 与工作目录/待办结合。

## 4. 明确不做

- 内置游戏下载/安装器。
- 游戏内覆盖层/修改器。
- 默认复制整个游戏目录。

## 5. 入口

- `apps/backend/app/library/api/game_saves.py`（存档/启动配置）
- `apps/backend/app/library/api/game_detect.py`（引擎/存档识别）
- `apps/backend/app/library/api/game_restore.py`（恢复/删除备份）
- `apps/backend/app/library/application/game_detect.py`（识别实现）
- `apps/backend/app/library/application/game_import.py`（导入时自动配置）
- `apps/backend/app/library/api/game_sessions.py`（会话/时长）
- `apps/desktop/src/renderer/src/components/InfoPanel/GameSavePanel.vue`
- `apps/backend/app/library/domain/type_profile.py`
- `apps/desktop/src/renderer/src/infrastructure/shell/`
- `features/library-type-platform/`
