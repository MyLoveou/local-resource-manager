"""导入图门禁：shared 反向依赖与导入期循环（F13 / 架构审查 H3）。

H3：`shared/utils/watch_bridge.py` 直接 import library 的用例/仓储，与 library 形成环。
本轮把**业务编排**（watch_bridge / watch_manager）下沉到 `library/application/`：

- shared → library 反向依赖文件数：4 → 2（仅剩事件回调层）；
- 剩下的 `file_watcher.py` / `file_event_handler.py` 属于通用文件监听回调，
  但事件类型用 `library.domain.ResourceType` / 类型档案扩展名表，安全迁移需要
  重新设计领域类型注入，本轮保留并由基线允许（只减不增）；
- `shared/db/db.py` 对 `settings.application.service.backup_database` 的延迟 import
  是迁移前快照的既有例外，同样只减不增。

另设"导入期循环"门禁：只统计模块加载时执行的 import（函数内延迟 import 不算），
当前后端应为 0 个循环。
"""

from __future__ import annotations

from tests import architecture_rules as rules

BACKEND = rules.BACKEND

# 本轮从 shared/utils 迁到 library/application 的业务编排文件（旧路径 → 新路径）。
MOVED_WATCH_MODULES = {
    "app/shared/utils/watch_bridge.py": "app/library/application/watch_bridge.py",
    "app/shared/utils/watch_manager.py": "app/library/application/watch_manager.py",
}

# shared → library 反向依赖只允许剩下事件回调层（且只能 import domain 叶子）。
EXPECTED_SHARED_TO_LIBRARY = {
    "app/shared/utils/file_event_handler.py": ["app.library.domain.models"],
    "app/shared/utils/file_watcher.py": [
        "app.library.domain.models",
        "app.library.domain.type_profile",
    ],
}


def test_shared_reverse_imports_baseline_only_shrinks() -> None:
    """shared → 任一业务模块的反向依赖只减不增（含 db.py → settings 的既有延迟 import）。"""
    baseline = rules.load_baseline()["shared_reverse_imports"]
    actual = rules.scan_shared_reverse_imports()
    diff = rules.diff_baseline(baseline, actual)
    assert not diff["added"], f"shared 新增反向依赖业务模块的文件：{diff['added']}"
    assert not diff["added_modules"], (
        f"shared 存量文件新增反向依赖业务模块：{diff['added_modules']}"
    )
    assert not diff["removed"], f"shared 反向依赖基线过期，请收紧：{diff['removed']}"
    assert not diff["removed_modules"], (
        f"shared 反向依赖已消除，请收紧基线：{diff['removed_modules']}"
    )


def test_watch_orchestration_moved_out_of_shared() -> None:
    """watch_bridge / watch_manager 归 library.application 所有，shared 不再有兼容壳。"""
    for old, new in MOVED_WATCH_MODULES.items():
        assert not (BACKEND / old).exists(), (
            f"{old} 仍在 shared：兼容转发壳会保留 shared → library 反向依赖，不能留"
        )
        assert (BACKEND / new).is_file(), f"{new} 缺失：业务编排应位于 library.application"
    main_source = (BACKEND / "app" / "main.py").read_text(encoding="utf-8")
    assert "from app.library.application.watch_bridge import watch_bridge" in main_source
    assert "from app.library.application.watch_manager import watch_manager" in main_source
    # 旧模块名不应再被任何 app 代码 import。
    for path in (BACKEND / "app").rglob("*.py"):
        if path.as_posix().endswith("architecture_rules.py"):
            continue
        for name in rules.imported_modules(path):
            assert not name.startswith("app.shared.utils.watch_bridge"), (
                f"{path} 仍引用旧的 shared.utils.watch_bridge"
            )
            assert not name.startswith("app.shared.utils.watch_manager"), (
                f"{path} 仍引用旧的 shared.utils.watch_manager"
            )


def test_shared_to_library_reverse_imports_are_domain_leaf_only() -> None:
    """反向依赖文件数从 4 降到 2，且只剩对 library.domain 的 import。"""
    actual = rules.scan_shared_reverse_imports()
    to_library = {
        path: [name for name in modules if name.startswith("app.library")]
        for path, modules in actual.items()
        if any(name.startswith("app.library") for name in modules)
    }
    assert to_library == EXPECTED_SHARED_TO_LIBRARY
    assert len(to_library) == 2


def test_no_import_time_dependency_cycles() -> None:
    """导入期依赖图必须无环（函数内延迟 import 不计入）。"""
    cycles = rules.cyclic_components(rules.build_import_graph(top_level_only=True))
    assert not cycles, "新增导入期循环依赖：" + "; ".join(
        " -> ".join(component) for component in cycles
    )


def test_watch_bridge_not_in_any_file_level_cycle() -> None:
    """含延迟 import 的完整文件图里，迁出的 watch_bridge 也不再属于任何环。

    settings 保存监视目录后不再 import watch_bridge；改由 main 把
    watch_bridge.catch_up 注入 WatchManager（依赖倒置），切断
    settings.service → watch_bridge → import_service → scrape → shared.db
    → settings.service 这个 6 文件环。
    """
    cycles = rules.cyclic_components(rules.build_import_graph())
    offenders = [component for component in cycles if "app.library.application.watch_bridge" in component]
    assert not offenders, f"watch_bridge 仍处于导入环：{offenders}"
