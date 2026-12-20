"""后端分层/导入图门禁规则实现（测试与基线维护脚本共用）。

规则按目录结构动态发现，不再写死 library：

- `api`：不得直连**任一**后端模块的 `infrastructure`（本模块 / 他模块都不行）；
- `application`：不得直连任一模块的 `infrastructure` / `api`，不得 import
  `fastapi`、`sqlalchemy`；
- `domain`：不得 import 任一模块的 `infrastructure` / `application` / `api`，
  不得 import `fastapi`、`sqlalchemy`；
- `tasks_api` 是跨模块只读 BFF，没有分层子目录，其顶层路由文件按 `api` 对待；
- `shared` 不是业务模块，单独用"反向依赖基线"约束它不得新增对业务模块的 import。

存量例外全部记录在 `tests/architecture_baseline.json`：
`layering`（分层违规）与 `shared_reverse_imports`（shared 对业务的反向依赖）。
基线只允许收紧；`scripts/update_architecture_baseline.py` 默认拒绝写入新增条目。
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
APP = BACKEND / "app"
BASELINE_FILE = BACKEND / "tests" / "architecture_baseline.json"

LAYERS = ("api", "application", "domain")
WEB_FRAMEWORK_PREFIXES = ("fastapi",)
ORM_PREFIXES = ("sqlalchemy",)


def backend_modules() -> list[str]:
    """app 下的后端模块目录（排除缓存目录）。"""
    return sorted(
        path.name
        for path in APP.iterdir()
        if path.is_dir() and path.name != "__pycache__" and not path.name.startswith(".")
    )


def _module_name(path: Path) -> str:
    parts = list(path.relative_to(BACKEND).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _statement_candidates(node: ast.AST, package: str) -> set[str]:
    candidates: set[str] = set()
    if isinstance(node, ast.Import):
        for alias in node.names:
            candidates.add(alias.name)
    elif isinstance(node, ast.ImportFrom):
        if node.level:
            parts = package.split(".") if package else []
            drop = node.level - 1
            if drop:
                parts = parts[:-drop] if drop < len(parts) else []
            base = ".".join(parts)
            if node.module:
                base = f"{base}.{node.module}" if base else node.module
        else:
            base = node.module or ""
        if base:
            candidates.add(base)
        for alias in node.names:
            if alias.name != "*":
                candidates.add(f"{base}.{alias.name}" if base else alias.name)
    return candidates


class _TopLevelImportVisitor(ast.NodeVisitor):
    """只收模块加载时执行的 import（跳过函数 / lambda 内的延迟 import）。"""

    def __init__(self, package: str) -> None:
        self._package = package
        self.found: set[str] = set()

    def visit_Import(self, node: ast.Import) -> None:
        self.found.update(_statement_candidates(node, self._package))

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self.found.update(_statement_candidates(node, self._package))

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        return

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        return

    def visit_Lambda(self, node: ast.Lambda) -> None:
        return


def _import_candidates(path: Path, *, top_level_only: bool = False) -> set[str]:
    """文件里出现的 import 目标（含 `from pkg import submodule` 的展开形式）。

    相对 import 会被解析成绝对模块名；同时保留 `pkg` 与 `pkg.sub` 两种候选，
    由 `matching_imports` 按"最短命中前缀"收敛，避免 `from app.library import
    infrastructure` 这类写法绕过门禁。`top_level_only=True` 时忽略函数体内的
    延迟 import（用于"导入期循环"检测）。
    """
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    module = _module_name(path)
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    if top_level_only:
        visitor = _TopLevelImportVisitor(package)
        visitor.visit(tree)
        return visitor.found
    candidates: set[str] = set()
    for node in ast.walk(tree):
        candidates.update(_statement_candidates(node, package))
    return candidates


def imported_modules(path: Path) -> list[str]:
    """文件 import 的模块名（未做前缀剪枝，原始候选集合的有序视图）。"""
    return sorted(_import_candidates(path))


def _matches(name: str, prefixes: tuple[str, ...]) -> bool:
    return any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes)


def _prune_matches(matched: set[str]) -> list[str]:
    """同一语句里 `pkg` 与 `pkg.sub` 同时命中时只保留最短的那个。"""
    return sorted(
        name
        for name in matched
        if not any(other != name and name.startswith(other + ".") for other in matched)
    )


def matching_imports(path: Path, prefixes: tuple[str, ...]) -> list[str]:
    return _prune_matches({name for name in _import_candidates(path) if _matches(name, prefixes)})


def forbidden_prefixes(module: str, layer: str) -> tuple[str, ...]:
    modules = backend_modules()
    infrastructure = tuple(f"app.{name}.infrastructure" for name in modules)
    if layer == "api":
        return infrastructure
    if layer == "application":
        apis = tuple(f"app.{name}.api" for name in modules)
        return infrastructure + apis + WEB_FRAMEWORK_PREFIXES + ORM_PREFIXES
    if layer == "domain":
        apis = tuple(f"app.{name}.api" for name in modules)
        applications = tuple(f"app.{name}.application" for name in modules)
        return infrastructure + applications + apis + WEB_FRAMEWORK_PREFIXES + ORM_PREFIXES
    raise ValueError(f"unknown layer: {layer}")


def layered_files() -> list[tuple[Path, str, str]]:
    """(文件, 层, 所属模块) 列表；tasks_api 顶层文件按 api 层处理。"""
    files: list[tuple[Path, str, str]] = []
    for module in backend_modules():
        for layer in LAYERS:
            directory = APP / module / layer
            if directory.is_dir():
                files.extend((path, layer, module) for path in sorted(directory.rglob("*.py")))
    tasks_api = APP / "tasks_api"
    if tasks_api.is_dir():
        files.extend((path, "api", "tasks_api") for path in sorted(tasks_api.glob("*.py")))
    return files


def _relative(path: Path) -> str:
    return path.relative_to(BACKEND).as_posix()


def scan_layering() -> dict[str, list[str]]:
    """全后端分层违规：文件 → 命中的禁止 import 模块（已剪枝）。"""
    found: dict[str, list[str]] = {}
    for path, layer, module in layered_files():
        matched = matching_imports(path, forbidden_prefixes(module, layer))
        if matched:
            found[_relative(path)] = matched
    return dict(sorted(found.items()))


def scan_shared_reverse_imports() -> dict[str, list[str]]:
    """shared → 业务模块的反向 import：文件 → 业务模块 import（已剪枝）。"""
    business = tuple(f"app.{name}" for name in backend_modules() if name != "shared")
    shared = APP / "shared"
    found: dict[str, list[str]] = {}
    if not shared.is_dir():
        return found
    for path in sorted(shared.rglob("*.py")):
        matched = matching_imports(path, business)
        if matched:
            found[_relative(path)] = matched
    return dict(sorted(found.items()))


def build_baseline() -> dict[str, dict[str, list[str]]]:
    return {
        "layering": scan_layering(),
        "shared_reverse_imports": scan_shared_reverse_imports(),
    }


def load_baseline(path: Path = BASELINE_FILE) -> dict[str, dict[str, list[str]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    # 兼容旧的扁平格式（仅 library 分层、文件 → 模块列表）。
    if "layering" not in data and "shared_reverse_imports" not in data:
        return {"layering": data, "shared_reverse_imports": {}}
    return {
        "layering": data.get("layering", {}),
        "shared_reverse_imports": data.get("shared_reverse_imports", {}),
    }


def dump_baseline(data: dict[str, dict[str, list[str]]]) -> str:
    ordered = {
        "layering": dict(sorted(data.get("layering", {}).items())),
        "shared_reverse_imports": dict(sorted(data.get("shared_reverse_imports", {}).items())),
    }
    return json.dumps(ordered, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def diff_baseline(
    baseline: dict[str, list[str]], actual: dict[str, list[str]]
) -> dict[str, object]:
    """比较基线与现状（按 (文件, 模块) 集合，路径集合视角）。"""
    baseline_paths = set(baseline)
    actual_paths = set(actual)
    common = baseline_paths & actual_paths
    added_modules = {
        path: sorted(set(actual[path]) - set(baseline.get(path, [])))
        for path in sorted(actual_paths)
        if set(actual[path]) - set(baseline.get(path, []))
    }
    removed_modules = {
        path: sorted(set(baseline[path]) - set(actual.get(path, [])))
        for path in sorted(baseline_paths)
        if set(baseline[path]) - set(actual.get(path, []))
    }
    return {
        "added": sorted(actual_paths - baseline_paths),
        "removed": sorted(baseline_paths - actual_paths),
        "added_modules": added_modules,
        "removed_modules": removed_modules,
        "changed": sorted(
            path for path in common if set(actual[path]) != set(baseline[path])
        ),
    }


def has_growth(diff: dict[str, object]) -> bool:
    """是否出现需要人工评审的新增例外（新文件或存量文件新增违规模块）。"""
    return bool(diff["added"] or diff["added_modules"])


def is_clean(diff: dict[str, object]) -> bool:
    return not (
        diff["added"]
        or diff["removed"]
        or diff["added_modules"]
        or diff["removed_modules"]
    )


def _resolve_module(name: str, known: set[str]) -> str | None:
    parts = name.split(".")
    while parts:
        candidate = ".".join(parts)
        if candidate in known:
            return candidate
        parts.pop()
    return None


def build_import_graph(*, top_level_only: bool = False) -> dict[str, set[str]]:
    """app 下全部 .py 的文件级 import 图（节点为模块名）。

    默认包含函数体内的延迟 import（完整依赖）；`top_level_only=True` 只保留模块
    加载期执行的 import，用于判定真正的"导入期循环依赖"。
    """
    paths = sorted(APP.rglob("*.py"))
    known = {_module_name(path) for path in paths}
    graph: dict[str, set[str]] = {_module_name(path): set() for path in paths}
    for path in paths:
        source = _module_name(path)
        for name in _import_candidates(path, top_level_only=top_level_only):
            target = _resolve_module(name, known)
            if target and target != source:
                graph[source].add(target)
    return graph


def cyclic_components(graph: dict[str, set[str]] | None = None) -> list[list[str]]:
    """Kosaraju SCC：返回所有含环（节点数 > 1）的强连通分量。"""
    if graph is None:
        graph = build_import_graph()
    nodes = sorted(set(graph) | {target for targets in graph.values() for target in targets})
    visited: set[str] = set()
    order: list[str] = []
    for start in nodes:
        if start in visited:
            continue
        visited.add(start)
        stack: list[tuple[str, list[str]]] = [(start, sorted(graph.get(start, ())))]
        while stack:
            node, children = stack[-1]
            while children and children[0] in visited:
                children.pop(0)
            if not children:
                order.append(node)
                stack.pop()
                continue
            child = children.pop(0)
            if child not in visited:
                visited.add(child)
                stack.append((child, sorted(graph.get(child, ()))))
    reverse: dict[str, set[str]] = {node: set() for node in nodes}
    for source, targets in graph.items():
        for target in targets:
            if target in reverse:
                reverse[target].add(source)
    seen: set[str] = set()
    components: list[list[str]] = []
    for start in reversed(order):
        if start in seen:
            continue
        seen.add(start)
        component: list[str] = []
        stack = [start]
        while stack:
            node = stack.pop()
            component.append(node)
            for previous in reverse.get(node, ()):
                if previous not in seen:
                    seen.add(previous)
                    stack.append(previous)
        if len(component) > 1:
            components.append(sorted(component))
    return components
