"""生成 requirements.lock / requirements-dev.lock（精确版本闭包）。

背景：仓库此前只有 ranges（如 `pydantic-settings`、`sqlalchemy[asyncio]>=2.0`），
CI/发版每次装出来的版本都不同，PyInstaller 冻结出的包也因此不可复现。
本脚本不联网：用当前 venv 里已安装的版本反推 runtime 依赖闭包，
把完整闭包写成 `name==version`；infra 两个包直接从 vendor/infra 的 wheel
文件名取版本（venv 里可能还是 editable 安装，版本号不可信）。

用法（在仓库根执行，或任意目录，脚本自己定位）：
    python apps/backend/scripts/lock_requirements.py            # 写两个 lock
    python apps/backend/scripts/lock_requirements.py --check    # 只校验 lock 是否最新

锁定策略：
- 只锁 runtime 闭包 + dev/packaging 闭包，不锁 pip/setuptools/wheel 这类构建工具；
- 不写 hash：生成 hash 需要下载全部 wheel，本机离线环境做不到；因此 lock 只能
  保证版本一致，不能保证源一致（供应链告警见 06-engineering-process.md F7）。
"""

from __future__ import annotations

import re
import sys
from importlib import metadata
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
VENDOR = BACKEND / "vendor" / "infra"
RUNTIME_REQ = BACKEND / "requirements.txt"
DEV_REQ = BACKEND / "requirements-dev.txt"
PACKAGING_REQ = BACKEND / "requirements-packaging.txt"
RUNTIME_LOCK = BACKEND / "requirements.lock"
DEV_LOCK = BACKEND / "requirements-dev.lock"

# 构建工具不锁：由 venv/CI 镜像自带，锁了反而在换 Python 版本时卡住
SKIP = {"pip", "setuptools", "wheel", "pip-tools", "pkg-resources"}

REQ_RE = re.compile(r"^\s*([A-Za-z0-9_.\-]+)")


def canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements(path: Path) -> list[str]:
    """requirements 文件里的顶层包名（忽略 --flag、注释、-r/-e 行）。"""
    names: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = REQ_RE.match(line)
        if m:
            names.append(m.group(1))
    return names


def vendored_versions() -> dict[str, str]:
    """从 vendor/infra/*.whl 文件名取 (canonical name -> version)。"""
    versions: dict[str, str] = {}
    for whl in sorted(VENDOR.glob("*.whl")):
        # myloveou_infra_core-0.5.1-py3-none-any.whl
        stem = whl.name.split("-")
        if len(stem) < 2:
            continue
        versions[canonical(stem[0].replace("_", "-"))] = stem[1]
    return versions


def closure(roots: list[str]) -> tuple[dict[str, str], list[str]]:
    """已安装版本闭包。返回 (name -> version, 找不到的顶层)。"""
    versions: dict[str, str] = {}
    missing: list[str] = []
    stack = list(roots)
    while stack:
        name = stack.pop()
        key = canonical(name)
        if key in versions or key in SKIP:
            continue
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
            continue
        versions[key] = (dist.metadata["Name"] or name, dist.version)
        for req in dist.requires or []:
            # "extra == 'x'" 的可选依赖（test/dev 等）不进 runtime 闭包
            if "extra" in req:
                continue
            dep_m = REQ_RE.match(req)
            if not dep_m:
                continue
            dep = dep_m.group(1)
            try:
                metadata.distribution(dep)
            except metadata.PackageNotFoundError:
                continue
            stack.append(dep)
    return versions, missing


def render(title: str, versions: dict[str, str], vendored: dict[str, str]) -> str:
    lines = [f"# {title}", "# 由 apps/backend/scripts/lock_requirements.py 生成，勿手改。", ""]
    for key in sorted(versions):
        name, version = versions[key]
        if key in vendored:
            version = vendored[key]  # 以 vendor/infra 的 wheel 为准
        lines.append(f"{name}=={version}")
    for key in sorted(set(vendored) - set(versions)):
        # 只在 wheel 里、venv 尚未安装的包：照样锁，安装脚本会从 vendor/infra 取
        lines.append(f"{key}=={vendored[key]}")
    return "\n".join(lines) + "\n"


def main() -> int:
    check_only = "--check" in sys.argv
    vendored = vendored_versions()
    if not vendored:
        print(f"[lock] 缺少 vendor wheel：{VENDOR}", file=sys.stderr)
        return 2

    runtime_roots = parse_requirements(RUNTIME_REQ)
    dev_roots = parse_requirements(DEV_REQ) + parse_requirements(PACKAGING_REQ)

    runtime, missing = closure(runtime_roots)
    if missing:
        print(f"[lock] requirements.txt 里的包在 venv 中缺失：{missing}", file=sys.stderr)
        print("[lock] 先 python -m pip install -r requirements.txt", file=sys.stderr)
        return 2
    dev, _ = closure(dev_roots + runtime_roots)

    out_runtime = render("runtime 依赖锁（发版/CI 用；含 vendor/infra 的 infra 版本）", runtime, vendored)
    out_dev = render("dev + packaging 依赖锁（测试/冻结用）", dev, vendored)

    changed = False
    for path, content in ((RUNTIME_LOCK, out_runtime), (DEV_LOCK, out_dev)):
        if check_only:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                print(f"[lock] 过期：{path}", file=sys.stderr)
                changed = True
        else:
            path.write_text(content, encoding="utf-8")
            print(f"[lock] 写入 {path.relative_to(BACKEND.parent.parent)}（{len(content.splitlines())} 行）")
    if check_only:
        if changed:
            print("[lock] 跑 python apps/backend/scripts/lock_requirements.py 重新生成", file=sys.stderr)
            return 1
        print("[lock] OK：两个 lock 与当前环境一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
