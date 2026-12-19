"""后端分层门禁（F13 / H1·H3·H6）：按目录结构扫描全部后端模块。

规则（详见 tests/architecture_rules.py）：
- api：不得直连本模块 / 他模块的 infrastructure；
- application：不得 import 任一模块的 infrastructure / api、fastapi、sqlalchemy；
- domain：不得 import 任一模块的 infrastructure / application / api、fastapi、sqlalchemy；
- tasks_api 顶层 BFF 路由按 api 层扫描；shared 用反向依赖基线单独约束。

存量例外记录在 architecture_baseline.json（layering / shared_reverse_imports），
基线只允许收紧。维护脚本（默认 dry-run，拒绝把新违规写进基线）：

    python scripts/update_architecture_baseline.py --update-baseline
    python scripts/update_architecture_baseline.py --update-baseline --allow-new  # 拆分/迁移评审后
"""

from __future__ import annotations

from tests import architecture_rules as rules


def test_layering_baseline_only_shrinks() -> None:
    """全后端分层违规只能减少：新文件 / 存量文件新增违规都直接失败。"""
    baseline = rules.load_baseline()["layering"]
    actual = rules.scan_layering()
    diff = rules.diff_baseline(baseline, actual)
    assert not diff["added"], f"分层门禁新增违规文件（禁止抬高基线）：{diff['added']}"
    assert not diff["added_modules"], (
        f"分层门禁：存量例外文件新增禁止的 import：{diff['added_modules']}"
    )
    assert not diff["removed"], (
        f"基线中的违规文件已不存在 / 已无违规，请收紧基线"
        f"（scripts/update_architecture_baseline.py --update-baseline）：{diff['removed']}"
    )
    assert not diff["removed_modules"], (
        f"基线中的违规 import 已修复，请收紧基线：{diff['removed_modules']}"
    )


def test_all_application_layers_do_not_import_fastapi() -> None:
    """应用层不得依赖 Web 框架（审查 H6 / F17）。

    用例层要能脱离 FastAPI 单测：HTTP 语义用 `app.shared.errors.AppError`，
    由 API 边界统一映射。这条门禁覆盖 app/*/application（含 ai/scrape/settings/
    prompts/library），而不只是 library。
    """
    offenders: dict[str, list[str]] = {}
    for path, layer, _module in rules.layered_files():
        if layer != "application":
            continue
        matched = rules.matching_imports(path, rules.WEB_FRAMEWORK_PREFIXES)
        if matched:
            offenders[path.relative_to(rules.BACKEND).as_posix()] = matched
    assert not offenders, f"application 层不得 import fastapi：{offenders}"


def test_layering_rules_cover_every_backend_module() -> None:
    """新增后端模块目录必须被分层规则覆盖（shared 由反向依赖门禁单独覆盖）。"""
    covered = {module for _path, _layer, module in rules.layered_files()}
    modules = set(rules.backend_modules())
    assert modules - covered == {"shared"}, (
        f"以下后端模块没有任何分层规则覆盖：{sorted(modules - covered - {'shared'})}"
    )
    assert covered - {"tasks_api"} <= modules


def test_rules_apply_to_non_library_modules() -> None:
    """门禁不是只对 library 生效：抽查 ai/scrape/settings/prompts/tasks_api。"""
    for module in ("ai", "scrape", "settings", "prompts", "library"):
        application = rules.forbidden_prefixes(module, "application")
        assert f"app.{module}.infrastructure" in application
        assert "fastapi" in application
        assert "sqlalchemy" in application
        assert f"app.{module}.infrastructure" in rules.forbidden_prefixes(module, "api")
        domain = rules.forbidden_prefixes(module, "domain")
        assert f"app.{module}.infrastructure" in domain
        assert f"app.{module}.application" in domain
        assert "fastapi" in domain
        assert "sqlalchemy" in domain
    # 他模块 infrastructure 也禁止：settings/api 不得直连 library infrastructure。
    assert "app.library.infrastructure" in rules.forbidden_prefixes("settings", "api")
    assert "app.library.infrastructure" in rules.forbidden_prefixes("ai", "application")
    assert "app.library.infrastructure" in rules.forbidden_prefixes("library", "api")
    # tasks_api 顶层路由按 api 层处理。
    tasks_paths = {
        path.name for path, layer, module in rules.layered_files()
        if module == "tasks_api" and layer == "api"
    }
    assert "router.py" in tasks_paths


def test_baseline_update_detects_growth() -> None:
    """基线维护判定：新增文件 / 存量文件新增违规都必须被视为增长（拒绝自动写入）。"""
    baseline = {"app/ai/application/a.py": ["sqlalchemy"]}
    same = rules.diff_baseline(baseline, {"app/ai/application/a.py": ["sqlalchemy"]})
    assert rules.is_clean(same) and not rules.has_growth(same)

    shrunk = rules.diff_baseline(baseline, {})
    assert not rules.has_growth(shrunk)  # 收紧可以自动写入

    new_file = rules.diff_baseline(
        baseline, {**baseline, "app/scrape/application/b.py": ["app.library.infrastructure"]}
    )
    assert rules.has_growth(new_file)

    new_import = rules.diff_baseline(
        baseline, {"app/ai/application/a.py": ["sqlalchemy", "fastapi"]}
    )
    assert rules.has_growth(new_import)
