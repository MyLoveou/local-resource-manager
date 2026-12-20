# 15 · 批 3 / 04-M5 + M6：入口 video.js 死重与 watch-revision 常驻轮询

> 执行：frontend-auditor（task t38，attempt 32d5b4ab）
> 时间：2026-12-12 19:26–19:35
> 对象：`docs/reviews/2026-12-12-audit/04-data-performance.md` M5（入口死重）残留 + M6（`useWatchAutoRefresh` 3s 常驻轮询）
> 结论：`vue-video-player`/`video.js` 全仓零消费者，注册删除后**入口 JS 2,961.42 kB → 1,204.98 kB（−1,756.44 kB，−59.3%）**，index CSS 139.41 → 85.01 kB；轮询由 3 s 常驻改为**可见 20 s(+0–5 s 抖动)、隐藏暂停、回前台立即补一次**，窗口隐藏时请求量 1200 req/h → 0。

## 1. 方法与口径

- 体积口径：`pnpm --filter desktop build` 产出的 `out/renderer/assets/index-*.js`（入口 chunk）与 `index-*.css`。**修前修后各跑一次真实 build**，同一工作树、间隔约 2 分钟（期间其他成员仍在改文件，见 §6 的抖动说明）。
- 消费者口径：`grep -rn "video-js|video.js|vue-video-player|VueVideoPlayer" apps/desktop/src apps/desktop/electron.vite.config.ts apps/desktop/package.json`，并复查 `out/renderer/assets` 是否还有 `videojs` 字样。
- 轮询口径：把「下一次等多久」与「可见/隐藏切换怎么挂起恢复」抽成不依赖 DOM 的 `domain/watchPoll.ts`，用假定时器 + 假可见性做**状态机单测**（node:test，4 条），而非只靠读代码。
- 未启动 Electron（任务约束），运行期观感/真实 `visibilitychange` 触发为**静态推断**，已在 §6 标注。

## 2. M5：入口 video.js 死重

### 2.1 确认零消费者

```
grep -rn "vue-video-player|VueVideoPlayer|video-js|video.js" apps/desktop/src
→ 仅 main.ts:13 `import 'video.js/dist/video-js.css'`、main.ts:14 `import VueVideoPlayer from 'vue-video-player'`、main.ts:45 `.use(VueVideoPlayer)`
```

- 没有任何 `.vue` 用 `<video-player>` / `<video-js>` / `<mux-video>`；视频播放走 `components/VideoPlayer/index.vue` 的原生 `<video controls>`（配 `<track>` 字幕），与 vue-video-player 无关。
- 因此按任务口径**直接删除注册**（不需要"改为组件内动态 import"）。

### 2.2 改动

| 文件 | 改动 |
| --- | --- |
| `main.ts:13` | 删 `import 'video.js/dist/video-js.css'` |
| `main.ts:14` | 删 `import VueVideoPlayer from 'vue-video-player'` |
| `main.ts:45` | `app.use(router).use(VueVideoPlayer).mount('#app')` → `app.use(router).mount('#app')` |

`electron.vite.config.ts` 里的 `videoJsElements = new Set(['video-player','video-skin','mux-video'])` 保留：它只是 `isCustomElement` 白名单，零体积影响；删掉会让将来任何 `<video-skin>` 写法被当成 Vue 组件解析。

### 2.3 体积前后

| 产物 | 修前 | 修后 | 差 |
| --- | --- | --- | --- |
| 入口 `index-*.js` | **2,961.42 kB**（`index-CIAFffur.js`） | **1,204.98 kB**（`index-DYz9Mun7.js`） | **−1,756.44 kB（−59.3%）** |
| 入口 `index-*.css` | **139.41 kB**（`index-BymzHRyd.css`） | **85.01 kB**（`index-C37bLORp.css`） | −54.40 kB（= `video-js.css` 54,409 B） |

- 与批 2 残留「vue-video-player 死重约 1.76 MB」吻合（1,756.44 kB）；验收线"入口 < 2,957.93 kB"现已远低于（1,204.98 kB）。
- `grep -rl "videojs\|video-js" out/renderer/assets` → 无命中，确认未在别的 chunk 里残留。

## 3. M6：watch-revision 轮询

### 3.1 旧行为

`useWatchAutoRefresh.ts`：`const POLL_INTERVAL_MS = 3000` + `window.setInterval(poll, 3000)`。挂载在 App 壳，**窗口最小化/后台也照跑**：单窗口 1200 req/h，全天开机 ≈ 28.8k 请求；多窗口打开时按窗口数线性叠加，且各窗口同拍（3 s 网格）造成尖峰。

### 3.2 新行为

`domain/watchPoll.ts`（纯逻辑，可注入定时器/可见性/随机源）：

- `WATCH_POLL_INTERVAL_MS = 20_000`、`WATCH_POLL_JITTER_MS = 5_000` → `watchPollDelayMs(visible, random)`：可见返回 `20_000 + [0,5000]`（越界随机源夹紧），隐藏返回 `null`（暂停）。
- `createWatchPoller(deps)`：`start()` 立即拉一次并排下一拍；`onVisibilityChange()` 隐藏→清表挂起、可见→立即补一次再续拍；`stop()` 清表且**阻止在途请求结束后再排拍**；`inFlight` 去重防止可见性抖动叠出并发请求。

`hooks/useWatchAutoRefresh.ts`：只做接线——`onMounted` 里 `createWatchPoller({ poll, isVisible: () => !document.hidden, setTimer/clearTimer: window.* })` + `document.addEventListener('visibilitychange', …)`；`onUnmounted` 移监听并 `stop()`。

| 状态 | 请求节奏 | req/h（单窗口） |
| --- | --- | --- |
| 可见（旧） | 每 3 s | 1200 |
| 可见（新） | 20 s + 0–5 s 抖动（均值 22.5 s） | **≈160（−87%）** |
| 隐藏/最小化（旧） | 每 3 s | 1200 |
| 隐藏/最小化（新） | 暂停，回前台立即补一次 | **0** |

### 3.3 单测（`domain/watchPoll.test.ts`，4 条）

1. `watchPollDelayMs`：可见 `[20 s, 25 s]` 且随机源越界夹紧；隐藏 `null`。
2. 可见态：`start()` 立即拉一次 → 20 s 到点再拉 → 隐藏后 10 分钟内 **0 请求** → 恢复可见立即补一次并续拍。
3. 卸载与在途去重：在途时再触发可见性事件**不并发第二次**；`stop()` 后 10 分钟 0 请求，且 `stop()` 后 `start()` 不会复活。
4. 隐藏态 `start()`：只拉一次、不排拍。

（假定时器实现：注入的 `setTimer/clearTimer` + 手动 `advance()`，见测试文件 `setup()`。）

## 4. 门禁（全绿）

```
pnpm -C apps/desktop typecheck              → 通过（vue-tsc + tsc 无输出）
pnpm -C apps/desktop lint                   → exit 0（无输出）
pnpm -C apps/desktop test                   → # tests 107 / # pass 107 / # fail 0（新增 4 条）
node --experimental-strip-types --test src/renderer/src/domain/watchPoll.test.ts → 4/4 pass
pnpm -C apps/desktop build                  → 成功（入口 1,204.98 kB）
pnpm check:file-size                        → OK：7 个文件超软目标但未超基线
pnpm --filter desktop check:import-boundaries → OK（41 文件/87 条，均在基线内）
pnpm check:sfc-blocks / check:encoding / check:i18n-usage → OK
```

注：`lint` 中途曾红——是我自己的 `watchPoll.test.ts` 有 5 条 prettier 换行报错，`eslint --fix` 修掉后 exit 0（队长在 t34 交付时看到的就是该瞬时状态）。

## 5. 改动文件

- `apps/desktop/src/renderer/src/main.ts`
- `apps/desktop/src/renderer/src/hooks/useWatchAutoRefresh.ts`
- `apps/desktop/src/renderer/src/domain/watchPoll.ts`（新）
- `apps/desktop/src/renderer/src/domain/watchPoll.test.ts`（新）
- 本报告

## 6. 未覆盖 / 存疑

- **`package.json` 里 `video.js` / `vue-video-player` 依赖仍在**（`apps/desktop/package.json:77,85`）。删依赖要同步 `pnpm-lock.yaml`（否则 `--frozen-lockfile` CI 会红），属构建配置变更且会与并发成员抢锁文件，本次**只做注册层删除**（体积收益已完全拿到，未使用依赖不会被打进产物）。建议后续单独一条任务清理。
- 未启动 Electron，`document.hidden`→`visibilitychange` 的真实触发路径（最小化/切桌面/锁屏）**未做运行期验证**，仅按 Chromium 语义静态推断；单测覆盖的是状态机等价行为。
- 20 s 基准是"15–30 s"区间内的取值：拖动文件夹大量入库时，最坏延迟约 20 s 才会软刷新列表（旧 3 s）。若产品更在意即时性，可改成"可见 15 s、隐藏暂停"，一行常量。
- 多窗口场景：每窗口仍各自 20 s 轮询（有抖动错峰，但总量 = 窗口数 × 160 req/h）；没有做跨窗口 leader 选举，属更大改造。
- `App.vue:71` 的 `if (!readerOnly.value) useWatchAutoRefresh()` 保持不变——阅读器独立窗口不轮询的行为沿用旧语义。
