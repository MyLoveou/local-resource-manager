# 批 5 · 04-M4 + M7：首屏加载页/启动失败重试 与 城市视图网格索引

> 执行：fix-startup-map（子代理，branch 未提交）
> 时间：2026-12-19 00:15–00:45
> 对象：`docs/reviews/2026-12-12-audit/04-data-performance.md` M4（首屏窗口要等后端就绪）与 M7（城市最近邻全量线性扫描）
> 结论：主窗口现在在 `await startServices()` **之前**创建并显示加载页，后端就绪后在**同一窗口**切正式 UI，失败在窗口内显示可读错误 + 重试；健康检查首轮 100ms、之后 ×2 指数退避封顶 300ms。城市查找改为 8° 网格 + 精确下界剪枝，实测均匀撒点 5,000 点 **428.4ms → 51.7ms（8.3×）**，城市附近 5,000 点 **475.5ms → 6.4ms（74.9×）**，与旧线性扫描逐点一致（0 mismatch）。未启动 Electron，冷启动墙钟时间未实测（见 §5）。

## 1. M4：首屏窗口 / 启动失败 / 健康检查

### 1.1 时序

```text
改前：whenReady → await startServices()（约 2s 起，首次迁移最坏 15s）→ 成功/失败才 createWindow()
改后：whenReady → createStartupWindow() 立刻显示 data: 加载页（ready-to-show 后才 show，不闪白）
                 → beginStartup() 后台 startServices()
                   ├─ 成功 → 同一窗口 loadRenderer()（正式 UI）
                   └─ 失败 → 同一窗口换成错误页（原因 + 请查看日志 + 重试按钮）
```

- 新增 `src/main/infrastructure/mainWindow.ts`：把 `BrowserWindow` 的创建、尺寸、`webPreferences`、`attachDesktopWindow`、`will-navigate`/`setWindowOpenHandler` 等原样搬出；`showOnFirstPaint` 时 `show:false` + `ready-to-show` 再 `show()`，避免先亮白色空窗。**security 配置逐字未动**（`preload`、`sandbox:false`、`contextIsolation:true`、`additionalArguments` 都在）。
- 新增 `src/main/infrastructure/startup/splash.ts`（纯 HTML 字符串，不依赖 electron）：
  - 加载态：品牌名 + spinner + “正在启动后端服务…” + 首次启动/升级提示，`role="status"`。
  - 错误态：`role="alert"`、可读 `Error.message`（全部 `escapeHtml`）、日志提示、“重试”按钮；`aria-live` 同步状态。
  - 自包含 CSP `default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'`，无外部资源；`prefers-color-scheme` / `prefers-reduced-motion` 兼容。
  - 重试按钮 → `window.electron.startup.retry()`（preload 新增）→ `app:startup-retry`；仅 `failed` 态接受，`starting`/`ready` 时返回 false，重复点击无效。
- `startupPhase: idle | starting | ready | failed`、`startupWindow`、`startupError` 状态留在 `main/index.ts`（486 行，<500）。
- **连接信息**：正式 UI 是在后端就绪后导航到**同一个**窗口，而 `additionalArguments` 在 `new BrowserWindow` 时已固定成占位值（`127.0.0.1:8000` / 空 token）。因此 preload 改为在每次文档加载时用 `ipcRenderer.sendSync('app:get-backend-connection')` 向主进程取**当前** `{ baseUrl, token }`；渲染进程 `client.ts` / `assistant.ts` / `mediaUrl.ts` 仍同步读 `window.electron.backend`，无需改动。`additionalArguments` 保留为兜底（`readArg` → env → 默认值），reader 窗口与无 IPC 时行为不变。
- **取消**：现在启动期间有窗口，用户可能关闭/退出。`services/index.ts` 记录启动中的 `AbortController`，`stopServices()` 会 abort；`startBackend` 把 signal 传给 `waitForHealth`，取消后 `waitForHealth` 立即 reject 并清理定时器/请求，`startBackend` catch 里 `killProcess(child)`，避免残留 uvicorn。`will-quit` 监听提前到 `createStartupWindow()` 之前注册；`beginStartup` catch 在 `quitting` 时不再更新 UI。`app.exit` 等既有退出路径未变。
- 失败时的旧 `broadcastNotify(BACKEND_FAILED)` 已移除（错误现在直接画在窗口里，不再只靠 toast）；后端**意外退出**的 `BACKEND_STOPPED` 通知保留。

### 1.2 健康检查退避

- 新增 `src/main/infrastructure/services/health.ts`（纯 Node，可单测）与 `health.test.ts`（4 条）。
- `waitForHealth(url, { timeoutMs, initialIntervalMs = 100, maxIntervalMs = 300, timeoutMessage, signal })`：
  - 首次探测**立即**发出；失败后等待 `healthRetryDelay(attempt)`：`100 → 200 → 300 → 300 …`（`initial × 2^attempt`，封顶 `maxIntervalMs`）；总时限仍由 `timeoutMs`（默认 15s）封顶，最后一次等待不超过剩余时间。
  - 单次请求超时下限 1000ms（旧实现用 300ms 的轮询间隔做请求超时，比较激进）；整体超时/取消会 `destroy` 在途请求并清理所有定时器。
- `config.ts` 新增 `healthInitialIntervalMs`，默认 100，可用 `BACKEND_HEALTH_INITIAL_INTERVAL` 覆盖；原 `BACKEND_HEALTH_INTERVAL` 300 现在是退避上限/稳态间隔，`BACKEND_HEALTH_TIMEOUT` 语义不变。**不改后端契约**。

### 1.3 单测

- `startup/splash.test.ts`（4 条）：加载态文案/`role=status`/spinner/无重试；错误态可读且 `<img onerror>` 被转义、含重试按钮与 IPC 调用；自包含 CSP、无外部 URL；`escapeHtml` 覆盖五种元字符。
- `services/health.test.ts`（4 条）：退避序列/封顶/NaN 兜底；真实本地 HTTP 服务器 503→503→200 后 resolve 且首探立即发；始终 503 时按 timeoutMessage reject；abort 后立刻停止轮询且已 abort 的 signal 直接 reject。
- 主进程启动时序本身需要 Electron，未做自动化测试（见 §5）。

## 2. M7：城市最近邻网格索引

### 2.1 实现

- 新增 `src/renderer/src/domain/cityIndex.ts`（179 行，纯逻辑）：
  - `createCityIndex(cities)`：按 **8°** 经纬网格分桶（`Map<"latCell,lngCell", CellEntry[]>`），记录每个城市在原始数组中的下标 `order`，并记录所有有效城市覆盖的 cell 范围。
  - `nearest(lat, lng)`：从查询点所在格开始，按方环（半径 0、1、2…）向外枚举；每枚举完一圈，用查询点到“已搜索方块边界”的最近（按 `cosLat` 缩放后的）距离作为**精确下界**：方块外任何城市的距离都不小于它，若当前最优 `bestDistance ≤ clearance²` 立即返回。每格不必再看其余城市。
  - **等价 tie-break**：旧实现“严格 `<` 才替换”等价于“距离相同取源数组靠前者”；网格内用 `order` 复刻。非有限坐标返回 null（与旧实现一致）。
  - **兜底**：`lat/lng` 越界（`|lat|>90` 或 `|lng|>180`）以及 `|lat| ≳ 87°`（`|cosLat| < 0.05`，高纬经度被压扁，环扩张不划算）直接走 `nearestCityLinear`，保证结果一致且不会因极端坐标无限扩圈；`nearestCityLinear` 是旧扫描的等价复刻，供兜底 + 测试对照。
  - 网格边长可传 `cellSizeDeg`（默认 8°，仅供基准/调参）。试过 0.5–10°：1° 在均匀撒点（大量海洋点）反而比线性慢（1,000 点 ~1,913ms），因为空旷区要扫很多空网格；8° 在“城市附近”和“全球均匀”两组上最平衡，故选 8°。
- 更新 `PhotoMap/index.vue`：删掉组件内 `CityRecord`、`nearestCity` 线性扫描与 `cityIndex: CityRecord[]`；`loadCityIndex` 一次性 `createCityIndex(cities)`；`buildCityGroups` 改调 `cityIndex.nearest(...)`。分组聚合/排序/取点/视口逻辑未动。脚本行数由 484 降到 464（`check:file-size` 口径，软目标 500；Vue 总行 875 → 855）。
- `cityIndex.test.ts`（5 条，node:test）：真实 `city-timezones` 7,329 城；城市本身/海洋/极点/经纬格边界/越界坐标 37 个点与线性扫描**同一对象**对比；2,000 个 LCG 均匀随机点 + 400 个城市附近抖动点；空索引/NaN/Infinity/坏城市记录；等距与同坐标重复城市按源顺序取先出现者。

### 2.2 基准（Node 22.23.3，Windows，不启动 Electron）

临时脚本 `import` 真实 `cityMapping`（7,329）与域模块；每组先跑一遍预热，再整组计时；linear 即旧算法（同距离平方公式、同遍历顺序）。每组两次结果逐点校验为同一对象（`mismatches=0`）。

| 数据集 | 点数 | 旧线性扫描 | 新网格索引 | 加速 |
| --- | ---: | ---: | ---: | ---: |
| 全球均匀随机 | 1,000 | 89.8 ms | 12.3 ms | 7.3× |
| 全球均匀随机 | 5,000 | 428.4 ms | 51.7 ms | 8.3× |
| 全球均匀随机 | 10,000 | 884.4 ms | 109.9 ms | 8.0× |
| 城市附近 ±0.2° 抖动 | 5,000 | 475.5 ms | 6.4 ms | 74.9× |
| 15 个都市圈 0.3° 抖动 | 5,000 | 480.3 ms | 5.4 ms | 89.2× |
| 每个城市坐标各查一次 | 7,329 | 675.4 ms | 6.1 ms | 111.4× |

- 索引构建（7,329 城）一次性 **约 2.3ms**；之后每点查询才走索引。审计报告旧基准（1,000 点 76ms / 5,000 点 351ms）与本次 linear 列同一量级（机器负载不同，单次测量）。
- 均匀撒点仍有 ~8× 而不是数量级：很多点落在大洋/荒野，需要向外扩几圈；真实相册点在城市附近，收益是几十倍。分组本身仍是 O(点数) 的 Map 聚合（未改），整体 `buildCityGroups` 从“点数×7,329 + 点数”降为“点数×少量候选 + 点数”。

## 3. 验证（最终一轮，工作树含其他并行任务改动）

```
pnpm -C apps/desktop typecheck                  → exit 0
pnpm -C apps/desktop lint                       → exit 0
pnpm -C apps/desktop test                       → # tests 165 / # pass 165 / # fail 0（新增 13 条：cityIndex 5 + splash 4 + health 4）
pnpm -C apps/desktop build                      → 成功（electron-vite build，1.44s）
node scripts/check-file-size.mjs                → 本任务文件全部通过；仓库级仍 FAIL，见下
额外：node scripts/check-sfc-blocks.mjs / check-encoding.mjs / check-i18n-usage.mjs / pnpm -C apps/desktop i18n:auto --check → OK
额外：pnpm -C apps/desktop check:import-boundaries → 命中均在基线内（41 文件 / 86 条），但 exit 1：并行任务消掉了基线里的 1 条旧违规，需另有任务收紧基线（非本任务文件；我首次跑时它曾报另两条 SettingsModal 新增依赖，最终复跑已消失）
```

- `check:file-size` 失败项只有 `apps/backend/app/library/infrastructure/repositories_resources.py`（1310 行 > 基线 1279）——这是并行任务的改动，不在本任务范围，未改。本任务：`main/index.ts` 486 行（<500）、`PhotoMap/index.vue` 按脚本口径 464 行（<500）、新文件均远低于 500。
- note：中间某次 `vue-tsc` 曾因并行改动报 `InfoPanel*` 错误，最终复跑已 exit 0。
- 未运行 e2e / Playwright（需要启动 Electron，任务禁止）。

## 4. 改动文件（仅本任务）

- `apps/desktop/src/main/index.ts`
- `apps/desktop/src/main/infrastructure/mainWindow.ts`（新）
- `apps/desktop/src/main/infrastructure/startup/splash.ts`（新）
- `apps/desktop/src/main/infrastructure/startup/splash.test.ts`（新）
- `apps/desktop/src/main/infrastructure/services/health.ts`（新）
- `apps/desktop/src/main/infrastructure/services/health.test.ts`（新）
- `apps/desktop/src/main/infrastructure/services/backend.ts`
- `apps/desktop/src/main/infrastructure/services/config.ts`
- `apps/desktop/src/main/infrastructure/services/index.ts`
- `apps/desktop/src/preload/index.ts`
- `apps/desktop/src/renderer/src/domain/cityIndex.ts`（新）
- `apps/desktop/src/renderer/src/domain/cityIndex.test.ts`（新）
- `apps/desktop/src/renderer/src/components/PhotoMap/index.vue`
- `apps/desktop/src/locales/zh-CN.ts`、`apps/desktop/src/locales/en.ts`（各 +2 个 key：`startingBackendService`、`startupMayTakeAWhile`）
- 本报告

未 commit；未改后端源码与后端契约；未改其他 docs。

## 5. 未做 / 存疑

- **冷启动端到端墙钟未测**：不启动 Electron。已做的是时序保证（窗口创建先于 `await startServices()`）+ 加载页/错误页/health 单测 + build 通过；真实机器上“窗口多久出现 / 首次迁移时加载页表现”需人工启动验证。
- **失败重试真实链路未跑**：`app:startup-retry` → 重新 `startServices()` 的 Electron IPC 全链路只做了读码审查 + preload/build 通过；splash 的重试按钮 DOM/脚本仅单测字符串层面。错误态文案来自 `Error.message`（如“后端健康检查超时”），不含堆栈。
- “迁移中”没有单独状态/进度（不改后端契约拿不到迁移事件）；加载页只有通用提示“首次启动或升级数据库可能需要一些时间”。
- 未做 cityGroups 的视口/缩放级缓存：现有逻辑只在 `fit=true` 的 `loadPoints` 里重建分组；网格索引已把每次重建成本从线性扫描降到每点少量候选，行为与旧实现一致。
- 未修改 restart-backend 的启动路径及 `restartServices` 的取消覆盖（仅初次启动路径接入了 AbortController）；restart 中途退出仍是旧行为。
- 未处理 concurrent 任务导致的 `repositories_resources.py` file-size 超限与 `check:import-boundaries` 的新增违规（非本任务文件）。
- 未验证 `--login-start` 隐藏窗口在加载页阶段的真实显示路径（`hideOnLogin()` 判断保留在 `createMainWindow`，逻辑未变）。
