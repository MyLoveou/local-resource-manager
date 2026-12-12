# 05 · 前端质量与 UX/可访问性审查

审查对象：`apps/desktop/src/renderer/src`（Vue 3.5.42 + TypeScript + naive-ui 2.45.3 + Pinia 4）
审查日期：2026-12-12
审查员：frontend-auditor（AgentTeams 成员）
审查性质：只读静态审查 + 定向静态门禁运行；未修改任何源码/测试/配置，未启动 Electron/浏览器。

---

## 1. 范围与方法

### 1.1 范围

| 维度 | 覆盖内容 |
| --- | --- |
| 规模 | 148 个 `.vue` + 210 个 `.ts`，共 68,621 行（含生成类型 `domain/api-schema.d.ts` 17,184 行） |
| 组件设计 | 巨型文件、props/emits 面、组件职责、组合根、复用 |
| 状态与数据流 | hooks/composable/store 单一数据源、请求竞态、加载/空/错误态、轮询与定时器泄漏 |
| 类型与边界 | `any`/断言、OpenAPI 生成类型与 wire 适配层、可选字段空值 |
| i18n | 硬编码文案、key 缺失/重复、语序碎片、日期/数字本地化、en 可达性 |
| a11y | 键盘可达、焦点陷阱、Esc 协调、ARIA/role、可见焦点、对比度 |
| 视觉一致性 | 设计契约 `docs/UI/design-system.md`、令牌、弹窗宽度与字号魔法数、暗色主题 |
| E2E | `apps/desktop/e2e` 4 个 spec 的覆盖面与稳定性 |

### 1.2 方法

1. 通读壳层（`App.vue`/`main.ts`/`router`）、`ui/layouts/*`、`hooks/*`（63 个）、`infrastructure/http/*`、`domain/*`，按"读代码 → 抽证据 → 交叉验证"三步形成结论。
2. 定向运行静态门禁（只读、不带 `--update-baseline`），确认"门禁绿"是否等于"质量好"。
3. 用脚本对 `ui/styles/tokens.css` 的令牌值做 WCAG 对比度计算（相对亮度公式，阈值 4.5:1 / 3:1 大字号）。
4. 静态推断（未运行期验证）一律在"置信度"列标注。

### 1.3 已运行的验证命令与结果

| 命令 | 结果 |
| --- | --- |
| `node scripts/check-file-size.mjs` | `[file-size] OK: 7 个文件超过软目标，但未超过基线`（软 500 / 硬 800，`.vue` 计行剥离 `<style>`；前端仅 `PhotoTimeline` 入基线 548） |
| `node scripts/check-design-tokens.mjs` | `OK: 57 个文件含裸样式，未超过基线`（仅统计每文件裸 hex 数 + px 字号数增量） |
| `node scripts/check-i18n-usage.mjs` | `OK：exclude 清单内没有 useI18n/vue-i18n`（不检测硬编码文案与缺 key） |
| `node scripts/check-sfc-blocks.mjs` | OK |
| `node scripts/check-encoding.mjs` | `OK：0 个文件有历史乱码` |
| `node apps/desktop/scripts/i18n-auto.mjs --check` | `[i18n-auto] 原文注释已同步`，退出码 0 |
| 令牌对比度脚本（自写，只读 tokens.css） | 见 §3.1，亮色 2 组不达 AA |
| 全仓 grep 统计 | `any` 0 处、`@ts-ignore`/`@ts-expect-error` 0 处、非空断言 1 处、`useDialog/window.confirm` 0 处、AbortController 3 处 |

未运行：`pnpm --filter desktop test`、`typecheck`、`lint`、`pnpm test:e2e`（`test:e2e` 会 `pnpm build` 且需 `_electron.launch()`，超出"不跑长构建、不启动 Electron"约束）。

---

## 2. 发现

共 18 条：Blocker 0 / High 2 / Medium 10 / Low 6。按严重度排序。

### High

#### H-01 照片时间线的"打开"只绑双击、合集详情漏接 `card-open`，键盘用户在最主要的照片浏览面上无法打开媒体

> 先澄清一个易误判点（避免误伤）：`components/Card/index.vue:6-9` 是真正的键盘可达基元——`@keydown.enter.prevent` / `@keydown.space.prevent` 都会 `$emit('open')`，并带 `:aria-pressed`；主网格 `components/ResourceBrowser/index.vue:42` 确实接了 `@card-open="handleCardOpen"`。**因此资源库/搜索的主网格键盘是可打开的**，本项不针对它。

- **证据（缺口一，时间线）**：`apps/desktop/src/renderer/src/components/PhotoTimeline/PhotoRow.vue:3-14`——瓦片是 `<button type="button">`（可聚焦，Enter 会触发 `click`），但只绑定 `@click="onClick"`（选中）与 `@dblclick="onDblClick"`（打开，`:12`）；`components/PhotoTimeline/index.vue` 内无任何 `keydown` 处理，即时间线没有双击的键盘等价键。
- **证据（缺口二，合集详情）**：`apps/desktop/src/renderer/src/views/CollectionDetail/index.vue:112` 使用 `<VirtualGrid`，但只传数据、**未接 `@card-open`**；`components/VirtualGrid/index.vue:21` 的 `@open` 只 `emit('cardOpen', id)`，`cardOpen` 在组件外仅有 `ResourceBrowser:42` 一个消费者 → 合集详情里卡片按 Enter/Space 发出的事件无人接收，等于什么都不发生。
- **复现/触发**：① 照片页/照片日页/角色详情时间线：Tab 聚焦瓦片 → Enter 或 Space → 只切换选中态并打开信息栏，媒体不打开（鼠标需双击）。② 合集详情：Tab 到卡片 → Enter → 无反应。
- **影响**：WCAG 2.1.1（Keyboard）Level A。时间线是照片浏览的主界面，其"打开"动作对键盘完全不可达；且"选中→信息栏→点封面打开"这条替代路径的按钮同样只响应点击，不构成等效路径。
- **建议**：`PhotoRow` 加 `@keydown.enter.prevent="onOpen(photo.id)"`（Space 保留给选中），或直接把瓦片换成 `Card` 复用现有键盘语义；`CollectionDetail` 的 `VirtualGrid` 补 `@card-open`，并在 `VirtualGrid` 里把 `cardOpen` 未监听的情况视为契约缺失（可加 dev 期告警）。
- **置信度**：中高（代码证据充分；未在运行期用键盘实测）。

#### H-02 `--sm-color-accent` / `--sm-color-warning` 被当正文颜色用，亮色下对比度 4.28:1 不达 AA

- **证据**
  - 令牌：`apps/desktop/src/renderer/src/ui/styles/tokens.css:16`（`--sm-color-accent: #a66a1e`）、`:18`（`--sm-color-warning: #a66a1e`）、`:7`（`--sm-color-bg-muted: #ece9e1`）。
  - 用它作正文/标签颜色且字号小：
    - `components/SettingsModal/index.vue:614-616` `.set-modal__provider-state[data-state='needs_config']{ color: var(--sm-color-warning) }`，父块 `:607` 为 `font-size: var(--sm-font-xs)`（11px）；
    - `components/AIInsightPanel/index.vue:138-144` `.ai-insight__toggle{ color: var(--sm-color-accent); font-size: 11px }`；
    - `components/PromptStage/index.vue:153`（accent + `font-sm`）。
  - 其他同色引用点（多为小字号或图标）：`views/Prompts/Composer.vue:537`、`views/PersonDetail/index.vue:323`、`views/ComicReader/index.vue:547`、`components/PromptComposer/index.vue:227/289/293`、`components/AISuggestionsPanel/index.vue:420/429/467`、`components/Prompts/PromptLibraryDrawer.vue:333`、`components/SettingsModal/NetworkSettingsPanel.vue:132`、`views/Prompts/SavedPrompts.vue:382`。
- **实测对比度**（WCAG 相对亮度，16 进制取值计算）

  | 前景 | 背景 | 对比度 | 结论 |
  | --- | --- | --- | --- |
  | `#a66a1e` (accent/warning) | `#fbfaf6` (surface) | **4.28** | AA 正文失败（<4.5） |
  | `#a66a1e` | `#ffffff` | **4.36** | AA 正文失败 |
  | `#6e6a61` (muted) | `#ece9e1` (bg-muted) | **4.44** | AA 正文失败（差 0.06） |
  | `#6e6a61` | `#f3f1eb` / `#fbfaf6` | 4.77 / 5.16 | 通过 |
  | `#3155d8` (primary) | `#fbfaf6` | 5.88 | 通过 |
  | `#1d1c19` (text) | `#f3f1eb` | 15.09 | 通过 |
  | 暗色 `#d8a252` (accent) | `#181915` | 7.75 | 通过 |

- **复现/触发**：亮色主题下打开设置 → 刮削 provider 状态为"待配置"（accent 色 11px 文字）；或打开 AI 洞察面板的"切换"小按钮。
- **影响**：可读性；`docs/UI/design-system.md` 的语义令牌把 accent 定义为"强调/次级动作"，实际被当成"状态文字色"使用，属于语义误用 + AA 失败。暗色全达标，问题只在亮色。
- **建议**：accent 只用于图标/边框/底纹；正文状态色新增 `--sm-color-accent-text`（亮色压到 `#8a5514` 量级可到 5.2:1）；或把这批文案提到 `--sm-font-sm`(13px) 以上仍不够（4.28 < 4.5 与字号无关，需改色）。muted 在 `bg-muted` 上的组合也需微调。
- **置信度**：高（令牌值与使用点均为实测，对比度由脚本计算；未在真机取色）。

### Medium

#### M-01 i18n 存在"句子碎片"key，语序被写死在拼接里，任何第三种语言都翻不出来

- **证据**
  - `apps/desktop/src/renderer/src/views/CharacterDetail/index.vue:63` 与 `views/PersonDetail/index.vue:118` 把 `hardcodedBMergeCharacterSuffix` / `hardcodedBMergeCosplayerSuffix` 拼在另一句之后；其英文值为 `"\": linked resources and aliases will be transferred, and the source character will be deleted."`（以引号+冒号开头，明显是半句）。
  - `components/AI/AIModelsPanel.vue:163` 使用 `hardcodedAVisionModelHint`，英文值以 `" (Chinese, visual, approx. 3.2 GB); you can also enter..."` 开头（以空格+括号开头的碎片）。
  - 命名与去重问题：57 个 `hardcodedA*/B*/C*` 前缀 key 全部无语义；`hardcodedAItemCount` 与 `hardcodedCItemCount` 值完全相同（`"{count} items"`），`hardcodedAImageCount` 与 `hardcodedCImageCount` 同理，`hardcodedAListSeparator` 与 `hardcodedCListSeparator` 同为 `", "` / `"、"`。
  - 设计来源：`docs/product/decisions.md:208` 明确记录"57 处硬编码中文抽为 `hardcodedA/B/C` 前缀 key"，`docs/product/facts.md:51` 称"zh/en 同步补全"。
- **复现/触发**：把界面切到 en（当前不可切换，见 M-03；改 `i18n.ts:17` 的 `locale` 即可复现）→ 合并确认文案与模型提示句在英文下语序正确纯属巧合，换成日/德即碎。
- **影响**：i18n 结构性债务；新增语言需要改模板而不是只改词条。门禁 `check-i18n-usage` 完全覆盖不到这类问题。
- **建议**：把碎片 key 提升为整句（`t('mergeCharacterConfirm', { name })` 一类），并借机把 `hardcodedA/B/C` 改成语义 key；`i18n:auto` 转换时禁止产出以标点/空格开头的词条。
- **置信度**：高（值文本与使用点均为实测）。

#### M-02 门禁称"硬编码中文已抽 key"，模板里仍残留 9 处中文

- **证据**
  - `views/Authors/index.vue:81` `>· {{ author.typeCount }} 类</span>`
  - `ui/layouts/MenuBar/index.vue:15` `:title="isCollapsed ? '展开侧栏' : '收起侧栏'"`（该 title 是可聚焦按钮的可访问名称来源）
  - `ui/layouts/MenuBar/index.vue:23` `title="拖动调整侧栏宽度"`
  - `components/SettingsModal/ScrapeSettingsPanel.vue:29` `哔哩哔哩`、`:79` `漫画（infra）`、`:97` `蜜柑`、`:129` `中文网文（infra）`、`:165` `AV 番号`
  - `components/PhotoBurstsPanel/index.vue:21` `{{ group.count }} 张`
  - `views/Prompts/Composer.vue:127` `{{ neg.length }} 负面`（同文件正向侧用了 `t('positive2')`，负向漏了）
  - `components/PromptStage/index.vue` 的 `loadMore2` 把中文全角 `）` 写在模板里而非词条内
- **复现/触发**：切到 en 后这些位置仍是中文（其中 `MenuBar` 的两处 title 会让屏幕阅读器在中英混排下朗读中文）。
- **影响**：与 `docs/product/facts.md:51`、`docs/product/decisions.md:208` 的"已抽 key"声明不一致；`check-i18n-usage` 只检查 exclude 清单中没有 `useI18n`，**不会**发现硬编码文案，因此这类回归不可拦截。
- **建议**：补 key（`hardcoded*` 那套命名不要再扩张，直接语义命名）；在 `check-i18n-usage.mjs` 里加一条"`.vue` 模板文本含 CJK 且不在 `t()` 内则失败"的规则（可用 AST 或简单的文本启发式 + 白名单）。
- **置信度**：高。

#### M-03 en 词条不可达：无任何切换入口，且日期格式化绕过 i18n，测试还把中英混排固化为期望值

- **证据**
  - `apps/desktop/src/renderer/src/i18n.ts:13-21`：`DEFAULT_LOCALE = 'zh-CN'` 写死为 `locale` 与 `fallbackLocale`，全仓无 `i18n.global.locale.value =`、无 `setLocale`、`application/stores` 下无 locale store（唯一改动点是 `domain/photo.test.ts:11`）。
  - `locales/en.ts`（1872 行）与 `locales/zh-CN.ts`（1766 行）实测 key 集合完全对齐（各 1735 条，互缺 0），en 中残留 CJK 0 条——即英文化工作完成了 99%，但**用户无法使用**。
  - 日期未本地化：`domain/photo.ts:3-7` 的 `photoDayMessage` 把已格式化的中文日期作为插值值传入；`domain/photo.test.ts:8-9` 把 `['en', '11月29日 · 2 images', '2 images']` 写成期望值，即英文语境下日期仍是中文。
  - 其他日期格式化直接吃运行环境 locale：`views/Prompts/SavedPrompts.vue:209` `date.toLocaleDateString()`、`components/InfoPanel/GameStats.vue:19/22/26/28`、`components/InfoPanel/GameSavePanel.vue:262`、`components/AI/AIJobsPanel.vue:129`、`hooks/usePromptTransfer.ts:152`——均未传 locale 参数。
- **复现/触发**：无 UI 路径可切换（这正是问题）；把 `i18n.ts` 的 `locale` 改成 `'en'` 后，照片时间线显示 `11月29日 · 2 images`。
- **影响**：1872 行英文本地化是"死代码"；若将来加切换入口，日期会立刻出现中英混排。CI 层面 `i18n:auto --check` 绿并不代表文案可用。
- **建议**：要么加设置项（`DEFAULT_LOCALE` 改为读配置）并让 `toLocale*`/日期格式化统一走 `t()` + `Intl.DateTimeFormat(locale)`，要么在 docs 明确"当前仅中文，en.ts 为预留"，避免后续误判；`domain/photo.test.ts` 的 en 期望值应改为 `Nov 29 · 2 images` 之类。
- **置信度**：高（grep 与文件读取均为实测）；"无切换入口即不可达"是静态推断但证据完备。

#### M-04 信息栏组合根的 props/emits 面过大（约 20 props + 20 事件 × 3 个子面板），tab 状态不自洽

- **证据**：`apps/desktop/src/renderer/src/ui/layouts/InfoPanel/index.vue`
  - `:14-45` 给 `InfoPanelDetailTab` 传约 20 个 props + 约 20 个 `@update:*` / 动作事件（含 `todo-rename-enter`、`todo-rename-blur`、`remove-note` 等细粒度事件）。
  - `:47-73` 给 `InfoPanelRelationTab` 约 18 个 props（rating/category/tag/character/person 五套选项 + 五套 busy 态）。
  - `:75-99` 给 `InfoPanelFooter` 约 20 个 props（saving/dirty/thumbnail/scrape-query/shell/more-options/deleting/status/error…）。
  - `:75` 只有 AITab 带 `:key="resource.id"`，其余两个 tab 复用实例。
- **影响**：父组件需要对"草稿/忙碌/错误"三类状态各维护约 10 个 ref；新增一个字段要改 4 个文件（组合根 + tab + footer + draft hook）。这是当前信息栏最脆弱的地方——也是"重复实现"最容易复发的入口（`docs/product/decisions.md:208` 刚做过一轮收口）。
- **建议**：把 InfoPanel 的草稿/动作收敛成一个 `useInfoPanelActions()` 返回的对象，tab 通过 `provide/inject`（或 props 一次性传 `panel` 对象）+ 内部 `defineModel` 消费；Footer 的 20 个 props 按"保存态 / 刮削态 / 危险操作"拆成 3 个子组件。
- **置信度**：高（prop/emit 列表逐条计数）。

#### M-05 三个 700+ 行视图与"阅读器双路径"：一个抽了 hook，一个全内联

- **证据**
  - 行数（含 `<style>`）：`components/PhotoMap/index.vue` 875、`components/PhotoTimeline/index.vue` 746、`views/ComicReader/index.vue` 741、`components/EpisodeList/index.vue` 688、`views/NovelReader/index.vue` 602。
  - 阅读器分解不对称：`views/NovelReader/index.vue` 配 `hooks/useNovelReader.ts`（进度防抖保存 `:43/:178-180`、章节切换 `:242`）；`views/ComicReader/index.vue` **无对应 hook**，`current/thumbsOpen/fullscreen/restoredFrom/failed` 全为内联 ref（`:231-254`），进度恢复 `:443`、预加载 `:336` 的 `window.setTimeout` 也内联。
  - 门禁为何没报：`check-file-size.mjs` 对 `.vue` 剥离 `<style>` 后计数，软目标 500 / 硬目标 800，且基线只登记了 `PhotoTimeline: 548` → 抓不到 875 行的 `PhotoMap`（剥离样式后未过 800）也抓不到"逻辑未分层"。
- **影响**：可维护性；ComicReader 与 NovelReader 的"恢复进度 / 翻页 / 全屏 / 失败重试"是同一套交互，改动需两处同步。
- **建议**：`ComicReader` 抽 `useComicReader()`（对齐 `useNovelReader`），两者共享 `useReaderProgress`；`PhotoMap`/`PhotoTimeline` 拆出 `usePhotoTimeline`/地图交互层。
- **置信度**：高（行数与结构实测）。

#### M-06 四个覆盖层常驻挂载 + 各自的 Esc 监听，无栈协调：一次 Esc 可能连关两层

- **证据**
  - `App.vue:103-111` 无条件挂载 `ImageViewerOverlay` / `VideoPlayerOverlay` / `AudioPlayerOverlay` / `ModelPreviewOverlay` / `SuggestionBadge`（App.vue 注释里也留了"TODO 考虑将这几个覆盖层统一一个入口"）。
  - `hooks/useOverlayEscape.ts:19-40`：`onMounted` 即 `window.addEventListener('keydown', ...)`，处理时只判断 `visible.value`，不区分层级、不 `stopPropagation`、无"谁在最上层"的概念。
  - 四个使用点：`components/VideoPlayerOverlay/index.vue:366`、`components/ImageViewerOverlay/index.vue:328`、`components/AudioPlayerOverlay/index.vue:407`、`components/ModelPreviewOverlay/index.vue:47`。
- **复现/触发**（静态推断）：打开音频播放覆盖层（常驻，边听边浏览）→ 再打开设置弹窗（naive-ui 自处理 Esc）→ 按 Esc：naive 关弹窗、同时音频覆盖层收到同一次 keydown 也关闭。
- **影响**：Esc 语义不可预期；若后续叠加更多覆盖层会放大。
- **建议**：把覆盖层收敛为一个 `overlayStack`（store 数组），`useOverlayEscape` 改为"仅队首响应 + `event.stopPropagation()`"，并让 `n-modal` 打开时暂停覆盖层响应。
- **置信度**：中（Esc 叠加为静态推断，未运行验证；常驻挂载为实测）。

#### M-07 弹窗宽度用了 7 档，偏离设计契约的 480/640/800 三档

- **证据**：`docs/UI/design-system.md` 规定"弹窗宽度只用 480/640/800 三档"；实测 91 处 `n-modal`、45 处 `preset="card"`、13 处 `n-drawer`，宽度出现 `420px`（4 处）、`460px`（3 处）、`480px`（4 处）、`560px`（4 处）、`640px`（3 处）、`720px`、`760px`（2 处）、`min(420px, 90vw)`（4 处），以及 `components/SettingsModal/index.vue:6` 的 `style="width: min(900px, 94vw)"`。
- **影响**：视觉一致性；`check-design-tokens.mjs` 只统计每文件裸 hex 数与 px 字号数，**完全不覆盖宽度/圆角/间距**，所以契约靠自觉维护，已经漂移。
- **建议**：把三档宽度做成 `--sm-dialog-w-sm/md/lg` 变量或 `<SmModal size="md">` 封装，`check-design-tokens` 增加"`n-modal` 的 width 必须来自变量"规则；`SettingsModal` 收到 800 或用 `preset` 宽度 + 内部两栏。
- **置信度**：高（宽度值为 grep 实测）。

#### M-08 E2E 只有 4 个 spec（230 行），选择器全绑中文文案，且没有像素基线

- **证据**：`apps/desktop/e2e/` 仅 `smoke.spec.ts`(73)、`sidebar.spec.ts`(44)、`workspaces.spec.ts`(85)、`visual.spec.ts`(28)；`visual.spec.ts` 只断言 `document.scrollWidth - innerWidth <= 1` 并 `attach` 截图，**没有 `toHaveScreenshot` 基线比较**；全部 spec 用 `getByText('隐私库')`、`getByPlaceholder('密码')`、`getByRole('button',{name:'设置密码并解锁'})` 一类中文文案选择器，无 `data-testid` 约定；`playwright.config.ts` workers=1、retries=0、timeout 120s、`_electron.launch()` 跑 `apps/desktop/out/main/index.js`。
- **影响**：文案一改（i18n 抽 key 或润色）即大面积红；"视觉脚本"没有回归能力；主路径（导入、覆盖层、刮削确认）无覆盖。
- **建议**：关键元素加 `data-testid`；`visual.spec` 改 `toHaveScreenshot`（先接受基线）；按 §4 补 3-5 条 spec。
- **置信度**：高。

#### M-09 详情页在加载期渲染空白，无骨架/无"加载中"，仅有瞬时 toast

- **证据**
  - `views/PersonDetail/index.vue:2` `v-if="person"` 包住整个页面，`hooks/usePersonDetail.ts` 只有 `person` 一个数据 ref，无 `loading`/`error`。
  - `views/CharacterDetail/index.vue:2` 同样 `v-if="character"`，`hooks/useCharacterDetail.ts:23` 只有 `character`。
  - 失败路径是 `hooks/usePersonDetail.ts:54-59`：`notify.fromError(...)` 之后 `router.replace('/persons')`——toast 一闪即逝，用户被弹回列表，不易理解发生了什么。
  - 对照组（做对了）：`views/SeriesDetail/index.vue:2-10` 用 `resource?.title || t('loading')` 占位，`views/CollectionDetail/index.vue` 有 5 处 loading 判断。
- **复现/触发**：从扮演者列表点进详情（后端慢或首次冷启动）→ 主区空白；接口 404 时 toast + 跳回。
- **影响**：感知性能与可理解性；空白页容易被当成崩溃。
- **建议**：`usePersonDetail`/`useCharacterDetail` 补 `loading`/`error`，模板改为"骨架 → 内容 / 错误说明 + 重试"，与 `SeriesDetail` 对齐；跳回列表改为页内错误态 + 重试按钮。
- **置信度**：高（模板与 hook 均为实测）。

#### M-10 `SettingsModal` 758 行 + 11 个 `v-show` 面板，搜索/导航/面板三件事挤在一个文件

- **证据**：`components/SettingsModal/index.vue`（758 行）内含 `n-modal preset="card"`（`:6`，宽 `min(900px,94vw)`）、左侧 `.set__nav` 搜索框 + 分组按钮 + 空态、右侧 `.set__main` 用 `v-show` 切 11 个 section；子面板已拆成 8 个组件（`ScrapeSettingsPanel`/`AssistantSettingsPanel`/`InterfaceSettingsPanel`/`NetworkSettingsPanel`/`SystemPathsPanel`/`AppRootPanel`/`SettingsTransferPanel`/`ConsumeSettingsPanel`），但导航结构、搜索索引、section 元数据仍留在壳里。
- **影响**：新增一个设置 section 要同时改壳（导航 + 搜索索引 + `v-show` 分支）与面板；11 个 `v-show` 意味着首次打开设置就会挂载全部面板（每个面板内部还会拉数据）。
- **建议**：section 元数据抽成 `settingsSections.ts`（`{key, title, keywords, component}`），壳用 `<component :is>` + 动态 import；面板按需挂载（`v-if`/`keep-alive`）。
- **置信度**：高（结构与行数实测）；"首屏挂载全部面板"为静态推断（取决于各面板 `onMounted` 是否发请求，未逐一确认）。

### Low

#### L-01 信息栏 tab 条是裸 `<button>`，无 `role="tablist"/"tab"/aria-selected`

- **证据**：`ui/layouts/InfoPanel/index.vue:4-12`——`v-for` 出 `<button class="info-panel-tab" :class="{ 'info-panel-tab--active': ... }">`，选中态只靠 class。
- **影响**：屏幕阅读器读不出"这是 3 选 1 的页签、当前选的是哪个"。同项目内 `aria-label` 用法是有的（`components/SettingsModal/index.vue:15`），说明不是能力问题而是遗漏。
- **建议**：加 `role="tablist"`/`role="tab"`/`aria-selected`/`aria-controls`，或直接换 `n-tabs`（naive-ui 自带键盘左右方向键与 ARIA）。
- **置信度**：高。

#### L-02 `useCollectionDetail` 不监听 `route.params.id`，同类 hook 都监听了

- **证据**：`hooks/useSeriesDetail.ts:110`、`hooks/usePersonDetail.ts:96`、`hooks/useCharacterDetail.ts:97` 均有 `watch(() => route.params.id, load)`；`hooks/useCollectionDetail.ts` 只有 `:322` 的 `watch(() => [library.collectionsRevision, library.resourceRevision()], ...)`，且 `:114-123` 的 `load()` 是两个顺序 `await`（`getCollection(id)` 再 `collectionMembers(id)`），无序号/无取消。
- **复现/触发**（静态推断，当前不可达）：vue-router 对同一路由不同参数复用组件实例，若将来在合集详情页内加"打开关联合集"入口，`/collections/1 → /collections/2` 会显示旧合集；现有入口（`views/Home/index.vue:65`、`views/CharacterDetail/index.vue:49`、`hooks/useCollectionList.ts:95`、`hooks/useResourceBrowserActions.ts:42/56`）都是跨页跳转，暂不触发。
- **影响**：潜在 stale 数据 + 慢网下 `collection` 与 `members` 可能来自不同快照。
- **建议**：补 `watch` + 序号守卫（抄 `hooks/useResourcePage.ts:56/111` 的 `requestId` 模式）。
- **置信度**：中（缺 watch 为实测；可触发性为静态推断，现为潜伏）。

#### L-03 `ImageViewerOverlay` 的 `slideshowTimer` 类型与 API 错位

- **证据**：`components/ImageViewerOverlay/index.vue:158` 声明 `let slideshowTimer: ReturnType<typeof setInterval> | null = null`，`:232` 用 `setTimeout` 赋值，`:222`/`:228` 用 `clearTimeout` 清理。
- **影响**：浏览器里 id 同为 number 故可运行，但类型表达错误；若将来换成 Node 风格（Electron 主进程）或加 `@typescript-eslint` 的 timer 规则会立刻报错。
- **建议**：统一为 `setTimeout`/`clearTimeout` 的类型与调用（或声明 `ReturnType<typeof setTimeout>`）。
- **置信度**：高。

#### L-04 `useFocusTrap` 的 `watch(active)` 无 `immediate: true`，复用即有坑

- **证据**：`hooks/useFocusTrap.ts:39-53`——只在 `active` 变化时挂/卸 `keydown` 并 rAF 聚焦首元素。
- **现状评估**：四个使用点（`components/{Image,Video,Audio,ModelPreview}...Overlay/index.vue`）均通过 `v-show` + 初值 `false` 触发，故当前**没有**复现问题（此项不是 bug）。
- **影响**：若某个覆盖层改成"挂载即打开"（例如路由直达 `?open=1`），焦点不会移入、Tab 会漏到背景。
- **建议**：`{ immediate: true }`，并在 `container` ref 尚未就绪时于 `onMounted` 补一次。
- **置信度**：高（代码实测）；影响为前瞻性判断。

#### L-05 字号仍有 109 处 11/12px 硬编码或 `--sm-font-xs`，数字几乎不用 `tabular-nums`

- **证据**：`font-size: 1[01]px` 或 `var(--sm-font-xs)` 共 109 处；`tabular-nums` 全仓仅 12 处。契约见 `docs/UI/design-system.md`（字号 11/12/13/14/22，数字用 `tabular-nums`）。
- **影响**：11px 是密集表格式界面的下限，配合 H-02 的低对比色双重恶化；列表里的计数/时长列在字体回退时会抖动。
- **建议**：`check-design-tokens` 增加"`font-size` 必须来自 `--sm-font-*`"，并把数字列统一加 `font-variant-numeric: tabular-nums`。
- **置信度**：高。

#### L-06 `useOverlayEscape` 在输入框里按 Esc 会先 `preventDefault` 再放弃关闭

- **证据**：`hooks/useOverlayEscape.ts:26-33`——`event.preventDefault()` 在 `isTypingTarget` 判断之前执行；当 `allowInTypingTarget=false` 且焦点在输入框时，Esc 被吞掉（既不关闭也不留给输入框自己的 Esc 语义）。
- **影响**：轻微；对 `<input>` 影响不大，但对带"Esc 清空/退出"语义的自绘控件会失效。
- **建议**：把 `preventDefault` 移到确认要关闭之后。
- **置信度**：高（阅读即证）。

---

## 3. a11y 与 i18n 专项小结

### 3.1 可访问性

**做得好的**（避免误伤，先记正面证据）

- 4 个自绘覆盖层都带 `role="dialog"` + `aria-modal="true"`：`components/VideoPlayerOverlay/index.vue:6-7`、`components/ModelPreviewOverlay/index.vue:6-7`、`components/ImageViewerOverlay/index.vue:6-7`、`components/AudioPlayerOverlay/index.vue:6-7`。
- 有真正的焦点陷阱与还原：`hooks/useFocusTrap.ts`（Tab/Shift+Tab 循环、过滤 `disabled`/`offsetParent===null`/`aria-hidden`、关闭后 `lastFocused?.focus()`）。
- 卡片基元键盘可达：`components/Card/index.vue:6-9`（Enter/Space → `open`，带 `:aria-pressed`），主网格 `components/ResourceBrowser/index.vue:42` 已接 `@card-open`；`VirtualGrid` 有 roving tabindex（`components/VirtualGrid/index.vue:18`）。
- 全局可见焦点：`ui/styles/global.css:32` `:focus-visible { outline: 2px solid var(--sm-color-primary); outline-offset: 2px; box-shadow: 0 0 0 4px var(--sm-color-focus-ring) }`，并有 `:focus:not(:focus-visible){outline:none}`。
- 危险操作统一二次确认（`n-popconfirm`，`:disabled` 是 naive-ui 2.45.3 的有效 prop，已在 `naive-ui/es/popconfirm/src/Popconfirm.d.ts:63/176/306` 核实）：`components/ToolBar/BatchBar.vue:8-124` 的清空回收站/恢复/彻底删除/移入回收站/隐藏，均带 `:disabled="busy || selectedCount === 0"`。
- 全仓 `@contextmenu` 0 处（无右键专属功能）、`useDialog`/`window.confirm` 0 处。
- 暗色主题对比度全部达标（最低 5.63，`#e0715d` on `#121310`）。

**缺口**（按优先级）

1. 键盘打开媒体（H-01）：照片时间线无双击等价键、合集详情漏接 `card-open`（主网格经 `Card` 已可达，非全局问题）——唯一的 Level A 失败。
2. 亮色 accent/warning 文字对比度 4.28（H-02）与 muted on bg-muted 4.44。
3. Esc 层级协调（M-06）、信息栏 tab 的 ARIA 语义（L-01）、`ImageViewerOverlay`/`AudioPlayerOverlay` 无 `aria-label`/`aria-labelledby`（容器有 `role="dialog"` 但没有可访问名称）。
4. ARIA 整体使用量偏低：`aria-label|role=` 命中 55 处 / 148 个组件；`aria-busy` 仅 `components/ScrapeConfirmQueue/index.vue:37/61`、`role="status"` 仅同文件 `:54`。加载态基本没有通过 live region 播报。
5. 未做：屏幕阅读器实测、`prefers-reduced-motion`（`motion` 库在用）、高对比模式。

### 3.2 i18n

| 检查项 | 结论 |
| --- | --- |
| key 对齐 | en 1735 / zh 1735，互缺 0 条（实测） |
| en 词条质量 | 仅 2 条与中文值相同（`Mbps`、`-windowed -dx11`），残留 CJK 0 条 → 是真实翻译，非中文副本 |
| 硬编码文案 | 模板内仍残留 9 处中文（M-02）；TS 侧 2 处且合理（`hooks/useInfoPanelDraft.ts:178` 日志、`domain/infoPanelFormat.ts:7` infobox 字段名） |
| key 质量 | 57 个 `hardcodedA/B/C*` 无意义且部分重复；3 组值完全相同的重复 key（M-01） |
| 语序安全 | 3 处"句子碎片"式拼接，不可翻译为第三种语言（M-01） |
| 可达性 | en 词条**无法被用户触达**（无切换入口，`i18n.ts:13` 写死 zh-CN），且该行为无文档声明（M-03） |
| 日期/数字本地化 | 照片时间线日期是硬编码中文并作为插值值传入（`domain/photo.ts:3-7`，测试在 `domain/photo.test.ts:8-9` 固化了中英混排）；6 处 `toLocale*String()` 未传 locale（M-03）。千分位/单位未见统一封装 |
| 门禁覆盖 | `check-i18n-usage.mjs` 只校验"exclude 清单内无 `useI18n`"；`i18n-auto --check` 只校验调用处 `/* i18n: */` 注释是否与 zh-CN 同步 → **两者都不会发现硬编码中文、重复 key、语序碎片** |

i18n 一句话结论：**词条本身质量不错，工程链路（key 可读、注释同步、门禁）也建起来了，但"可用性"这一环是断的**——用户看不到英文，日期不跟 locale，且现有门禁拦不住这三类问题。

---

## 4. E2E 建议（按投入产出排序）

现有 4 个 spec 覆盖"窗口起得来、侧栏能收、隐私库能锁、书签能增改"——是冒烟级别的正确选择，但主路径缺口明显。建议补：

1. **导入向导主链路**（`components/ImportWizard/index.vue`，601 行，零覆盖）：临时目录放 2 个文件 → 打开向导 → 预览列表出现 2 行 → 确认导入 → 资源库出现该条目 → 提示语可读。这是产品入口，坏了等于不能用。
2. **覆盖层键盘路径 + Esc 层级**：打开图片覆盖层 → 断言焦点落在覆盖层内（`document.activeElement` 在 `[role=dialog]` 内）→ Tab 不逃出 → Esc 关闭后焦点回到触发瓦片；再打开音频覆盖层 + 设置弹窗，按一次 Esc 断言"只关一层"（可直接验证 M-06）。
3. **刮削确认队列**（`components/ScrapeConfirmQueue/index.vue`，596 行，零覆盖）：批量候选 → 部分确认/部分跳过 → 断言已确认项写入且队列计数递减；顺带覆盖 `aria-busy` 与 `role="status"`（`:37/:54/:61`）的播报节点。
4. **危险操作二次确认**：批量选中 2 项 → 移入回收站 → 断言确认气泡出现且按钮初始禁用 → 确认后列表减少 2 项；再从回收站"彻底删除"→ 断言确认文案含数量（`components/ToolBar/BatchBar.vue:76-93`）。
5. **视觉基线**：把 `visual.spec.ts` 的 `attach` 截图换成 `toHaveScreenshot`（先接受基线），并补一个 `data-theme="dark"` 的截图；当前"视觉测试"不比较像素，等于没有回归。

配套：给上述交互的关键元素加 `data-testid`，把选择器从中文文案上摘下来（否则 M-02/M-03 的文案调整会连带 E2E 全红）。

---

## 5. 未覆盖 / 存疑

- **未运行**：`pnpm --filter desktop test`、`typecheck`、`lint`、`test:e2e`。因此"19 个单测是否真的绿""lint 是否 0 warning""生产构建是否通过"本次未复核，结论不依赖它们。
- **对比度为计算值**：基于 `tokens.css` 的不透明色值；半透明层（`--sm-color-focus-ring`、弹窗遮罩下的文字）未叠加计算，真机取色可能略有出入。
- **竞态均为静态推断**：`useResourcePage`（3 处 AbortController + `requestId`）、`useInfoPanelSelection`（generation + `isCurrent`）、`useLyrics`（requestId）是做得对的地方；其余 detail/list hook 无取消——但"是否真会旧响应覆盖新响应"取决于后端响应时序，未做运行期注入验证。M-06 的 Esc 叠加同理。
- **未深读**：`SettingsModal` 11 个面板的内部实现（只看了壳与 `SystemPathsPanel` 的轮询）、`ComicReader`/`NovelReader` 全文、虚拟滚动的边界（`useVirtualGrid` 类逻辑）、`PhotoMap`（875 行，含 three/leaflet 交互）、`domain/api-schema.d.ts` 与后端 OpenAPI 的逐字段比对（只确认了 `infrastructure/http/resourceWire.ts` 做了可选字段归一化，与 `docs/standards/coding-conventions.md:32` 的声明一致）。
- **未评估**：naive-ui 2.45.3 自带组件的 a11y 行为（`n-modal` 的焦点陷阱与 Esc 是否与我们自绘覆盖层冲突、`n-tabs` 是否可直接替换手写 tab）、动画的 `prefers-reduced-motion`、字号缩放（系统级 125%/150%）。
- **设计一致性只抽查了宽度与字号**：圆角、间距、投影的使用面未做全量统计。

---

## 6. 总体结论

1. 前端**不是"质量差"，而是"门禁绿但关键维度裸奔"**：类型纪律（0 个 `any`、1 个非空断言）、分层与 wire 归一化、焦点可见样式、危险操作确认都做得比同类项目扎实。
2. 两个 High 都落在可访问性：键盘无法打开媒体（Level A）与亮色 accent 文字 4.28:1（AA），都是低成本可修的真问题。
3. i18n 是"完成度 99%、可用度 0%"：en 词条齐备却无切换入口，日期绕过 i18n，且有 3 处句子碎片 + 9 处残留中文，现有两个 i18n 门禁对这三类问题零覆盖。
4. 可维护性风险集中在信息栏组合根（20 props × 3）与三个 700+ 行视图；`check-file-size` 因"剥离 `<style>` + 软目标 500"抓不到这些，属于门禁口径问题而非纪律问题。
5. 交付建议：先修 H-01/H-02 与 Esc 层级（半天量级），再补 `i18n` 硬编码检测规则与 3-5 条 E2E，最后做信息栏/设置壳的结构收敛。
