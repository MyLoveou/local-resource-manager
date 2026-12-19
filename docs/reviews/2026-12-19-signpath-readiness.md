# SignPath Foundation 免费开源签名：资格评估与准备

> 日期：2026-12-19。来源：<https://signpath.org/terms.html>、<https://docs.signpath.io/trusted-build-systems/github>（2026-12-19 访问）。
> 当前状态：**尚未向 SignPath 提交申请**（申请页需 GitHub 登录并接受其条款，需仓库所有者本人完成）。本文件是准备清单与阻塞项。

## 已完成的准备

1. **MIT License 已加入**
   - 主仓根 `LICENSE`（Copyright 2026 MyLoveou，MIT）。
   - `apps/backend/vendor/infra` 的来源仓 `D:\Project\infra` 根 `LICENSE` 亦已加 MIT（尚未推公开）。
   - README「许可与代码签名」、`package.json` / `apps/desktop/package.json` `"license": "MIT"`；README 参与开发段补充贡献即 MIT 授权。
2. **`CODE_SIGNING.md`**：满足 SignPath 要求的 Code signing policy 页面——固定措辞「Free code signing provided by SignPath.io, certificate by SignPath Foundation」、签署范围、团队角色（Authors/Reviewers/Approvers = @MyLoveou）、隐私政策链接、License。
3. **`PRIVACY.md`**：本地优先、无遥测、无账号；列出会联网的功能（刮削源、地图瓦片、用户配置的 AI 端点、更新下载）及用户主动导出的处理；联系方式为 GitHub Issues。
4. 发布/CI 现状：`release-windows.yml`、`check.yml`、`nightly.yml` 都使用 `windows-最新` 托管 runner；已有 v0.4.4 Release 与多版本历史；README 描述功能/下载。

## SignPath Foundation 的硬性条件 vs 当前状态

| 条件（terms） | 现状 | 结论 |
|---|---|---|
| OSS License（OSI 认可、无商业双许可，所有组件） | 主仓 + infra 仓已选 MIT；`vendor/infra` wheel 来自同一维护者的 infra-workspace | 主仓已做；**infra-workspace 目前是 GitHub 私有仓库 → 不满足「所有组件开源源码可查」** |
| No proprietary code（含维护者私有组件） | `vendor/infra` 只有 wheel；`infra-workspace` 私有 | **阻塞**：需把 infra 相关源码公开（或拆出 `infra-core`/`infra-platforms` 最小集公开） |
| Maintained / Released / Documented | 活跃；有 v0.4.4 release；README 有功能/下载说明 | 满足 |
| Verifiable reputation | GitHub API：**stars=1、forks=0、watchers=0**；terms 明确说 executable 需要「certain verifiable reputation」，审核是人工裁量 | **高风险**：可申请但可能被拒；需要积累用户/外部引用（或过一段时间再申） |
| MFA（GitHub 与 SignPath） | 需所有者确认 GitHub 2FA；SignPath 账户也要 MFA | 待所有者确认 |
| 团队角色（Authors/Reviewers/Approvers 成员） | 单维护者 @MyLoveou，已写入 CODE_SIGNING.md | 满足（单人团队需自审规则） |
| Code signing policy 在主页/下载页 | README 团队段 + 固定措辞 + `CODE_SIGNING.md` + `PRIVACY.md` | 已做（推送后生效） |
| 每次 release 人工审批、GitHub-hosted runner | 同意每 release 在 SignPath 人工批准；workflow 均 windows-latest | 审批流程待批准后接入 |
| 只能签自己的二进制（上游 OSS 二进制可选不签） | electron-builder 当前一次给 setup / 主 exe / backend exe / **ffprobe / elevate（上游）** 全部签 | 接入 SignPath 前需要调整：SignPath 产物配置只签本仓构建的 setup/主 exe/后端 exe；不要把 ffprobe/elevate 提交签名 |
| Artifact Configuration 元数据约束（ProductName 统一、ProductVersion 每构建一致） | 0.4.4 主程序 ProductName/Version 已有；PyInstaller 后端/安装器元数据需要建配置时校验 | 待批准后在 SignPath 项目建立 Artifact Configuration |

## 申请前必须先解决

1. **infra 源码公开**（用户决定）：
   - 选项 A：把 `MyLoveou/infra-workspace` 整个设为 public（需确认里面所有包都能公开，且加 MIT 到各包/清理 secrets）。
   - 选项 B：只把随包 vendored 的 `infra-core` + `infra-platforms` 拆成公开仓/或把这两个源码 vendored 进主仓（SignPath 更看重源码可查）。
   - 选项 C：放弃 SignPath，继续未签名 + 手动更新。
2. **声誉**：当前 1 star。SignPath terms 明确 executable 需可验证声誉、拒绝无追责。可以现在申请（免费，不通过无成本），但要有被拒预期；建议补强：README 展示下载量/使用说明/外部引用、持续发布。
3. 确认 GitHub 账户开启 2FA；同意 SignPath 的条款与隐私政策（申请页由你本人 OAuth 登录）。

## 批准后的技术接入（尚未做）

- SignPath 控制台创建 Organization/Project/Signing Policy，安装 SignPath GitHub App，把 GitHub.com 连到项目。
- 新建 Artifact Configuration（NSIS setup → 自行 exe；可能需两步：先签 app/backend exe → 用 `electron-builder --prepackaged` 重打 → 再签 setup，因为 SignPath 不会深度签 NSIS 内部文件）。
- 在 repository secrets 配 `SIGNPATH_API_TOKEN`，variables 配 org-id/project-slug/signing-policy-slug/artifact-config-slug；workflow 里 `actions/upload-artifact` 上传 unsigned 产物 → `signpath/github-action-submit-signing-request@v3`（`wait-for-completion: true`、`output-artifact-directory`）→ 发布前用 `--require-signature` 校验。
- **app-update.yml 的 publisherName**：SignPath Foundation 证书的主体是 SignPath Foundation（不是本项目）；electron-builder 无本地证书不会写 publisherName。接入时需在生产构建设置 `publisherName: SignPath Foundation`（可用 `win.signtoolOptions.publisherName`/后处理），并确认 download 后 electron-updater 的 DN 校验通过。我们的 fail-closed 只要求 publisherName 非空；真实校验主体须以 SignPath 签出的证书 Subject 为准。
- 签名只覆盖本仓构建物；ffprobe/elevate 等上游二进制按 terms 允许继续未签名放在包内，不能拿本项目的 SignPath 证书去签它们。

## 申请材料（供你填写）

- Project: local-resource-manager（Source Manager）
- GitHub: https://github.com/MyLoveou/local-resource-manager （public）
- License: MIT（LICENSE）
- Maintainer: @MyLoveou（GitHub）
- Description：本地优先的桌面资源管理器（Electron + Vue + FastAPI/SQLite；图片/视频/漫画/小说等 11 类资源，本地 AI，元数据刮削）。
- Code signing policy: README「许可与代码签名」/ CODE_SIGNING.md
- Privacy policy: PRIVACY.md
- Artifacts: Windows x64 NSIS setup installer（本地已发 0.4.4 多版本）
- Reason：verify-free OSS desktop app; app-local data only; no telemetry.

## 申请入口

- Apply: https://signpath.org/apply （GitHub 登录）
- 现有项目展示：https://signpath.org/projects

## 2026-12-19 后续更新（owner 确认后）

- 所有者确认：主仓与 infra 全部采用 **MIT**。
- 已把 `infra-workspace` 及 9 个子仓（infra-audio/bundle/core/media/platforms/service/toolbox/video/web）全部加 MIT LICENSE（infra-bundle 原 proprietary LICENSE 已替换为 MIT）并推送、**设为 GitHub public**（匿名 API 可见，license=MIT）。
- 至此「许可证 + 组件源码公开」阻塞已解除。剩余：**声誉风险**（主仓约 1 star、infra 各 0 star）与所有者本人到 <https://signpath.org/apply> 用 GitHub 登录提交申请（同意条款/确认 GitHub 2FA）。
