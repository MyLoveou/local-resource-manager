# 2026-12-19 书签三项缺陷：导入分组、删除后目录残留、批量删除超时

现象来自 1.0.0 安装版实机（D:\Software\资源管理器，backend `D:\Data\SourceManager\logs\backend-2026-12-19.log`）。

## 1) 浏览器导入后分组「丢失」

根因（Firefox 导入）：

- `bookmark_sources._firefox_entries` 把 Firefox 内部根文件夹（`toolbar` / `menu` / `unfiled` / `mobile`，父节点是 `root________`）也拼进 folder 路径 → 导入后的分组是 `toolbar/学习`、`toolbar/游戏`……。侧栏目录树默认折叠，只看到 `toolbar`、`unfiled` 等原始内部名，看不到用户分组 → 表现为分组丢失。
- 同一父节点下的同名文件夹（本机 Firefox 的 toolbar 下有两个「游戏」）用同一路径做键，被合并成一个。
- Chrome/Edge 的多个 root 被摊平后同名文件夹也会相撞。

修复：

- Firefox：跳过内部根包装层级，`toolbar/学习` → `学习`；同父同名分组按顺序追加 ` (2)`、` (3)` 保持独立；`/` 在组名里替换为全角 `／`。
- Chrome：`_walk` 增加跨 roots 的已用路径集合，同名分组同样加序号，不再合并。
- 用本机 Firefox `places.sqlite` 复核：438 条书签、21 个分组（含 `游戏` 与 `游戏 (2)`）、不再有 `toolbar/` 前缀。

## 2) 删除书签后分组目录还在

根因：`bookmark_folders` 是独立表；`remove_bookmark/remove_bookmarks` 只删 `bookmarks`，从不清理 `bookmark_folders`。`list_folders` 还每次按 bookmark.folder `_ensure_paths` 补回。用户删光 438 条书签后仍剩 23 个自动分组（menu/mobile/toolbar/unfiled 及下一层组名），全为 0 条。

修复：

- 迁移 `0084_bookmark_folder_manual.sql`：`bookmark_folders.manual INTEGER NOT NULL DEFAULT 0`。
- `create_folder` 创建的分组标记 `manual=1`（用户显式新建的空分组保留）；导入/书签派生的分组 manual=0。
- `_prune_empty_folders`：删除无书签子树且 manual=0 的分组（保留 manual 分组及其祖先）。在 `list_folders`（每次刷新都会调）与删除单个/批量书签后执行 → 旧孤儿目录也会在下一次刷新时被清掉。
- 注意：升级后旧的手动空分组没有 manual 历史，会被视作自动分组；新建的手动分组不受影响。

## 3) 批量删除超时 —— 日志定位

2026-12-19 22:35:44 `POST /bookmarks/browser-import` 200（导入 Firefox 438 条）。随后页面把每条书签渲染一个 `<img src=/library/bookmarks/{id}/icon>`：

- 后端日志 22:35:12–22:36:38：**839 次** icon 请求，其中 99 次 200、740 次 404；导入后仅 22:35:36 一分钟就有 386 次 icon 请求（来自上一批/当前书签）。
- 22:36:10 和 22:36:27 renderer 两次 `WARN [http] POST /library/bookmarks/batch-delete -> network`。
- 后端 **直到 22:36:34 才收到** `POST /library/bookmarks/batch-delete`，并在同一秒返回 200；22:35:35 的另一次 batch-delete 也是请求→200 同一秒。
- 结论：**不是 DELETE SQL 慢**。axios 客户端 10s 超时超在前端：数百个未缓存 icon 请求（每个后端 `load_icon` 同步 `urllib` 最多 8s：favicon.ico + apple-touch-icon，且无负缓存/无单飞）占满浏览器同源 6 个连接，批量删除 POST 在连接队列里等待超过 10s；超时后用户重试，后端处理仍很快。

修复：

- 前端 `BookmarkIcon.vue`：改用 IntersectionObserver 惰性化 + `loadBookmarkIcon()` 全局小队列（最多 2 个并发 blob 请求），用 axios 带鉴权取回后 objectURL；不再一次 `<img>` 触发全部 icon。`useBookmarkIcon.ts` 增加请求队列/结果缓存/并发上限 2。
- 后端 `bookmark_icons.load_icon`：按 host 单飞（同 host 并发只抓一次）；网络 fetch 最多 8 并发（`BoundedSemaphore`）；成功/失败（负缓存 600s，按 db 目录+host 区分）写入进程内状态；`clear_lookup_state()` 供测试/数据根切换。仍保留原磁盘缓存。
- 这样删除/重试不再被 icon 请求堵住连接；未缓存 icon 会在可见时最多以 2 并发加载。

## 测试

- 新/改 `tests/test_bookmarks.py`：Firefox 根摊平 + 同名兄弟分组序号；Chrome 跨 root 同名；删单条/批量后自动清空导入分组但保留显式空分组；icon 负缓存同 host 只 fetch 一次。
- `pytest tests/test_bookmarks.py tests/test_db_migration_transaction.py tests/test_auth.py -q` → **35 passed, 2 subtests passed**
- `pnpm -C apps/desktop typecheck`、`lint`、`test`（204 passed）通过

## 残余

- 旧 0.4/1.0.0 客户端仍会走旧前端；修复需下个补丁版本。
- 书签图标取回是进程内负缓存（重启清空）；TTL 600s 内不再重试失败 host。
- 前端图标队列全局上限 2，首次浏览大量新域名时图标加载较慢（这是有意的取舍）。
