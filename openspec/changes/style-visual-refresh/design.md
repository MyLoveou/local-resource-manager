# 设计：编目台

## 视觉方向

暖中性纸底、墨色文字、钴蓝索引、细线分层。内容（封面、标题、数量）获得最高对比；导航、工具、信息栏后退一档。选中卡片的左上出现 2px 钴蓝竖线与等宽索引号，其余位置保持安静。

## 令牌

- 浅色：page `#f3f1eb`、surface `#fbfaf6`、raised `#ffffff`、muted `#ece9e1`、text `#1d1c19`、muted text `#6e6a61`、border `#ded9cd`、primary `#3155d8`、primary-soft `#e7eafb`、accent `#a66a1e`。
- 深色：page `#121310`、surface `#181915`、raised `#1f201b`、text `#f0eee7`、muted text `#a7a397`、border `#303129`、primary `#8ea0ff`、primary-soft `#242849`。
- 字体：系统无衬线；页面标题 22/650，正文 13/1.55，辅助 12，分组标题 11/600/0.08em，数字 `tabular-nums`。
- 尺寸：工具行 48、筛选条 44、列表行 44、信息栏 300、导航 200、卡片信息区 56。

## Naive 映射

common 提供字体、字号、高度、圆角与全部语义色；Button/Input/Select/Menu/Tabs/Card/Modal/Popover/Tooltip/Tag/Checkbox/Pagination/Tree/Empty/Alert 只覆盖与页面自绘区域冲突的部分。primary hover/pressed 使用独立令牌，不再与 normal 同色。

## 迁移顺序

1. tokens + 默认/深色主题 + applyTheme。
2. 壳层：AppShell、ToolBar、MenuBar。
3. 资源库：BrowseControls、ResourceBrowser、Card、VirtualGrid。
4. 信息栏：InfoPanel、InfoPanelDetailTab。
5. 设置、导入、监控页按同一套基元逐页覆盖。

## 验证

- 自动：typecheck、build、check:desktop。
- 人工：浅/深色切换、选中/悬停/焦点、键盘 Tab、1280×800 与 1440×900、长标题与中文换行。
- 已知限制：当前会话无法启动 Electron 窗口，真实截图待补。
