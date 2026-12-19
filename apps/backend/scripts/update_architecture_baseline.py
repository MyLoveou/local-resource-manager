#!/usr/bin/env python
"""架构门禁基线维护工具（F13）：默认只读检查，收紧可自动写入，新增例外必须显式评审。

用法（在 apps/backend 目录下）：

    python scripts/update_architecture_baseline.py
        只检查并打印差异；任何差异（含因修复而收紧）都返回 1，便于 CI 提示同步基线。

    python scripts/update_architecture_baseline.py --update-baseline
        把当前工作树的扫描结果写入 tests/architecture_baseline.json。
        只允许收紧（删除已修复的条目）；若出现新的违规文件或存量文件新增违规 import，
        会拒绝写入并返回 2。

    python scripts/update_architecture_baseline.py --update-baseline --allow-new
        显式允许新增条目，仅用于评审过的文件拆分/迁移（例如把一个大文件拆成多个文件，
        依赖原样搬移而非新增债务）。PR 描述里应说明新增条目的来源。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from tests import architecture_rules as rules  # noqa: E402

SECTIONS = ("layering", "shared_reverse_imports")


def _print_diff(section: str, diff: dict[str, object]) -> None:
    print(f"[{section}]")
    for key in ("added", "removed"):
        values = diff[key]
        if values:
            print(f"  {key}: {values}")
    for key in ("added_modules", "removed_modules"):
        values = diff[key]
        if values:
            print(f"  {key}:")
            for path, modules in values.items():
                print(f"    {path}: {modules}")
    if rules.is_clean(diff):
        print("  （与基线一致）")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查/收紧后端架构门禁基线")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="把当前扫描结果写入 tests/architecture_baseline.json（默认拒绝新增条目）",
    )
    parser.add_argument(
        "--allow-new",
        action="store_true",
        help="显式允许新增基线条目（仅评审过的拆分/迁移），必须与 --update-baseline 同用",
    )
    args = parser.parse_args(argv)
    if args.allow_new and not args.update_baseline:
        parser.error("--allow-new 只能与 --update-baseline 一起使用")

    baseline = rules.load_baseline()
    actual = rules.build_baseline()
    diffs = {
        section: rules.diff_baseline(baseline.get(section, {}), actual[section])
        for section in SECTIONS
    }
    clean = all(rules.is_clean(diff) for diff in diffs.values())
    growth = any(rules.has_growth(diff) for diff in diffs.values())

    for section in SECTIONS:
        _print_diff(section, diffs[section])

    if not args.update_baseline:
        if clean:
            print("基线已与当前工作树一致。")
            return 0
        print(
            "基线与当前工作树不一致。若只是收紧（修复了债务），运行 "
            "--update-baseline；若出现新增条目，请先修代码，不要急着抬高基线。",
            file=sys.stderr,
        )
        return 1

    if growth and not args.allow_new:
        print(
            "拒绝写入：检测到新增例外（新文件或存量文件新增违规模块）。"
            "请修复违规；确属评审过的拆分/迁移时才加 --allow-new 并在 PR 说明。",
            file=sys.stderr,
        )
        return 2

    if clean and not args.allow_new:
        print("基线已是当前状态，无需写入。")
        return 0

    rules.BASELINE_FILE.write_text(rules.dump_baseline(actual), encoding="utf-8", newline="\n")
    print(f"已写入 {rules.BASELINE_FILE.relative_to(BACKEND).as_posix()}")
    if growth:
        print("注意：本次包含新增条目，请在 PR 中说明来源（应为拆分/迁移而非新增债务）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
