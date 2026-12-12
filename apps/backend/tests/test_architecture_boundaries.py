"""分层门禁：application/api 不得新增对 infrastructure 的直接依赖。

存量例外记录在 architecture_baseline.json；基线只允许收紧。
需要更新基线时，删除对应条目并确认导入已迁移到端口/用例层。
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
LIBRARY = BACKEND / "app" / "library"
BASELINE = Path(__file__).with_name("architecture_baseline.json")
FORBIDDEN = {
    "application": ("app.library.infrastructure", "app.library.api"),
    "api": ("app.library.infrastructure",),
}


def _forbidden_modules(path: Path, prefixes: tuple[str, ...]) -> list[str]:
    modules: set[str] = set()
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if any(node.module == p or node.module.startswith(f"{p}.") for p in prefixes):
                modules.add(node.module)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if any(alias.name == p or alias.name.startswith(f"{p}.") for p in prefixes):
                    modules.add(alias.name)
    return sorted(modules)


def _scan() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for layer, prefixes in FORBIDDEN.items():
        for path in sorted((LIBRARY / layer).rglob("*.py")):
            modules = _forbidden_modules(path, prefixes)
            if modules:
                found[path.relative_to(BACKEND).as_posix()] = modules
    return found


def test_layering_baseline_only_shrinks() -> None:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    actual = _scan()
    added = sorted(set(actual) - set(baseline))
    removed = sorted(set(baseline) - set(actual))
    changed = sorted(
        path
        for path in set(actual) & set(baseline)
        if set(actual[path]) - set(baseline[path])
    )
    assert not added, f"application/api 新增 infrastructure 依赖：{added}"
    assert not changed, f"已有例外文件新增 infrastructure 模块：{changed}"
    assert not removed, f"基线中的依赖已移除，请收紧基线：{removed}"


def test_all_application_layers_do_not_import_fastapi() -> None:
    """应用层不得依赖 Web 框架（审查 F17）。

    用例层要能脱离 FastAPI 单测：HTTP 语义用 `app.shared.errors.AppError`，
    由 API 边界统一映射。这条门禁覆盖 app/*/application，而不只是 library。
    """
    offenders: dict[str, list[str]] = {}
    for layer in sorted((BACKEND / "app").glob("*/application")):
        for path in sorted(layer.rglob("*.py")):
            modules = _forbidden_modules(path, ("fastapi",))
            if modules:
                offenders[path.relative_to(BACKEND).as_posix()] = modules
    assert not offenders, f"application 层不得 import fastapi：{offenders}"
