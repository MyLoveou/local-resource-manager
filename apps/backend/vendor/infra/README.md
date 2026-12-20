# vendor/infra — 随仓冻结的 infra wheel

`infra`（配置/日志/网络 + 番茄、起点、刺猬猫、comics 等渠道适配器）是独立仓库
（`D:\Project\infra`）。后端的 `InfraNovelProvider` / `InfraComicProvider` 在函数内
`import infra.platforms.*`，发布包如果不带 infra，这两个渠道在冻结后直接 import 失败，
界面上表现为"渠道没了"——文档（`docs/product/facts.md`）却写着已支持（见
`docs/reviews/2026-12-12-audit/06-engineering-process.md` F2）。

所以这里 vendoring 两个 wheel，理由与边界：

- **只为打包**：运行时依赖走 `requirements.txt` 的 `-f vendor/infra` + 精确版本；
  CI/发版用 `requirements.lock` 安装，构建机不需要 `D:\Project\infra` 源码树，
  也不依赖 editable 安装（那是开发机的便利，不是发布输入）。
- **为什么是 wheel 不是源码**：wheel 是构建产物（含 `infra.platforms.*` 的 JSON 数据
  文件），可以直接 `pip install`，也避免把另一个仓库的源码树搬进来维护。
- **不引入自动升级**：infra 版本升级必须显式重新 vendoring，避免某次 CI 悄悄换了
  渠道实现。升级流程见下。

## 升级流程

```bash
# 1) 在 infra 仓库打好版本（版本号在 pyproject.toml）
# 2) 从 infra 源码构建 wheel（不联网、不改 infra 仓库）
apps/backend/.venv/Scripts/python -m pip wheel --no-deps --no-build-isolation \
  --wheel-dir apps/backend/vendor/infra D:/Project/infra/infra-core D:/Project/infra/infra-platforms
# 3) 改 requirements.txt 的版本号与 lock
apps/backend/.venv/Scripts/python apps/backend/scripts/lock_requirements.py
# 4) 冒烟：冻结后端里 infra 必须在
pnpm backend:freeze && node scripts/verify-release.mjs --backend-only
```

约束：只放 `myloveou_infra_*.whl`（纯 Python，无二进制），每个 wheel < 200 KB；
不要删掉旧 wheel 之外的任何文件（`backend.spec` 会扫这个目录）。

## 与 infra 源码树漂移怎么办

开发机装 editable（`pip install -e D:\Project\infra\infra-core`）时，venv 里的 infra
版本号是 dist 元数据里的旧值，lock 生成器因此**以 wheel 文件名为准**；测试仍然跑
editable 源码，两者差异只会体现在版本号上。发版前必须在干净 venv 里跑一遍
`pnpm backend:freeze` + `verify-release --backend-only`（脚本会校验 `_internal/infra`
里的模块清单）。

注意：`pnpm backend:install` / `pnpm backend:deps` 按 lock 装的是**vendored wheel**，
会把开发机的 editable 覆盖掉（版本号也可能从 0.5.1.devN 变回 0.5.1）。想在本地继续
改 infra 源码，装完再恢复一次：

```bash
apps/backend/.venv/Scripts/pip install -e D:/Project/infra/infra-core -e D:/Project/infra/infra-platforms
```

恢复后 `lock_requirements.py --check` 仍会报版本号差异 —— 这是预期的，发版判断以
`verify-release --backend-only` 为准。

