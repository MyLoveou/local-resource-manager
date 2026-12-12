# 批 3 残留：命令模板占位符的字面引号剥离（F12 / t43）

> 范围：`apps/desktop/src/main/infrastructure/commandAllowlist.ts` 与其单测。
> 来源：14 批 3 验收 Low——`mpv --play "{path}"` 会把字面引号随占位符一起传给播放器。
> 状态：已修，未 commit。

## 结论

模板里用英文双引号包住**整段 token** 时，外层引号不再进入 argv：

| 模板 | 改前 argv（t40 版） | 改后 argv |
| --- | --- | --- |
| `mpv --play "{path}"` | `["--play", "\"C:\\media\\a b.mkv\""]` ← 首尾带引号，播放器打不开 | `["--play", "C:\\media\\a b.mkv"]` |
| `mpv --play "{path}`（未闭合） | `["--play", "\"C:\\media\\a b.mkv"]` | 拒绝，`quoteUnclosed`（提示成对引号） |
| `mpv {path}x`（占位符粘连） | `["C:\\media\\a b.mkvx"]`（静默改坏路径） | 拒绝，`badArgument` |
| `mpv --play {path}` | 不变 | 不变 |
| 无引号的 `C:\Program Files\mpv\mpv.exe --play {path}` | `pathHasSpaces` | 不变（t40 提示保持） |

白名单未放宽：basename 校验、绝对路径 + `.exe`、UNC/`..`/临时目录限制、危险开关黑名单全部原样。

## 复现（改前）

`apps/desktop` 下直接调用渲染层会走的那条路径（旧语义＝按空白拆词、`"{path}"` 原样放行）：

```text
"mpv --play \"{path}\""
  old argv : ["--play","\"C:\\media\\a b.mkv\""]
```

`"{path}"` 含占位符，旧实现只做危险开关检查就放行，替换后首尾引号留在 argv 里；
Windows 播放器按字面文件名找 `"C:\media\a b.mkv"`（含引号）自然打不开。

## 改法

1. 新增 `splitArgs(source: string): { tokens } | { error }`：按空白切词，遇到以 `"` 开头的 token
   取到配对引号为止，**token 内容不含引号**；未闭合 → `quoteUnclosed`，半包引号
   （`--x="a b"`、`"a"b`）→ `badArgument`，空引号段 → `badArgument`。
2. `parseCommandTemplate` 用 `splitArgs` 产出 `argTokens`（剥离后的形态），长度上限检查不变。
3. 占位符收紧：含 `{path}` 的 token 必须匹配 `^(?:--?[\w.-]+=)?\{path\}$`，即整段占位符或
   `--flag={path}`；`{path}x`、`x{path}` 一律 `badArgument`（避免把后缀拼到真实路径上）。
4. 引号只影响模板表达，不改变 `shellOpen.runCommand` 的替换表达式
   （`token.split('{path}').join(target)`）——剥离后含空格路径仍是单个 argv 元素。

改后探针（同一脚本、同一 target）：

```text
"mpv --play \"{path}\""
  new parse: ok ["--play","{path}"]
  new argv : ["--play","C:\\media\\a b.mkv"]

"mpv --play={path}"
  new argv : ["--play=C:\\media\\a b.mkv"]

"mpv --play \"{path}"
  new parse: reject quoteUnclosed
```

## 测试

`commandAllowlist.test.ts` 新增 6 例（合计 28 例，全绿）：

- `mpv --play "{path}"` → `argTokens === ['--play', '{path}']`（未替换态）；
- 同模板替换后 `['--play', 'C:\\a b.mkv']`，断言无 `"`；
- `mpv "--play" {path}` → 静态参数同样剥离外层引号；
- `mpv --play "{path}` → `quoteUnclosed`；
- `mpv {path}x` → `badArgument`；
- 无引号含空格 exe 仍 `pathHasSpaces`，加引号后 `ok`。

## 门禁（本次实测）

| 命令 | 结果 |
| --- | --- |
| `node --experimental-strip-types --test src/main/infrastructure/commandAllowlist.test.ts` | 28/28 pass |
| `pnpm -C apps/desktop typecheck` | exit 0 |
| `pnpm -C apps/desktop test` | 113/113 pass |
| `pnpm -C apps/desktop lint` | exit 0 |
| `pnpm check:file-size` | OK（7 个文件超软目标但未超基线） |

## 残留与不做的事

- 引号语义仅限「整段包裹」，不支持转义（`\"`）与半包拼接；这几类明确报错而不是猜。
- 模板仍由用户在设置里手填，产品不做语法高亮或实时校验；错误信息依赖现有 i18n 键
  （本次未新增文案，`pathHasSpaces`/`quoteUnclosed` 沿用 t40 的两条提示）。
- 未 commit。
