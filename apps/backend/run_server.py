"""冻结后端入口（PyInstaller onedir）：参数与主进程 spawn 约定一致。"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import sysconfig
from pathlib import Path


def _infra_editable(infra_file: str | None) -> bool:
    """infra 是否来自源码/editable 安装（而非 sitepackages 里的普通安装）。

    editable 安装的 infra 路径一定不在当前解释器的 site-packages 下（在
    `<repo>/infra-core/src/infra/` 之类），所以先按 PEP 610 `direct_url.json`
    判定，取不到元数据再退回路径比较。冻结包在 `_MEIPASS` 下，单独处理。
    """
    if getattr(sys, "frozen", False):
        return False
    try:
        from importlib import metadata

        raw = metadata.distribution("myloveou-infra-core").read_text("direct_url.json")
        if raw and json.loads(raw).get("dir_info", {}).get("editable"):
            return True
    except Exception:  # noqa: BLE001 - 元数据缺失/损坏都不该让自检失败
        pass
    if not infra_file:
        return False
    try:
        purelib = Path(sysconfig.get_paths()["purelib"]).resolve()
        return not Path(infra_file).resolve().is_relative_to(purelib)
    except Exception:  # noqa: BLE001
        return False


def _check_infra() -> int:
    """--check-infra：发布包自检，确认 infra 渠道真的在包里。

    infra 的渠道模块是在 Provider 内部懒 import 的（`from infra.platforms.comics
    import Comics`），静态扫描看不到，冻结包少了它们也不会报错——只表现为设置页里
    渠道静默消失（见 docs/reviews/2026-12-12-audit/06-engineering-process.md F2）。
    所以把"能不能 import"做成冻结产物上的可执行检查，由 verify-release 调用。
    """
    modules = (
        "infra.platforms.comics",
        "infra.platforms.novels",
        "infra.platforms.ciweimao.api",
        "infra.platforms.fanqie.api",
        "infra.platforms.qidian.api",
    )
    result: dict = {
        "ok": True,
        "infra": None,
        "editable": False,
        "warnings": [],
        "modules": {},
        "errors": [],
    }
    try:
        import infra

        result["infra"] = getattr(infra, "__file__", None)
    except Exception as exc:  # noqa: BLE001 - 自检要把任何 import 失败都报出来
        result["ok"] = False
        result["errors"].append(f"infra: {exc!r}")
    for name in modules:
        try:
            importlib.import_module(name)
            result["modules"][name] = True
        except Exception as exc:  # noqa: BLE001
            result["modules"][name] = False
            result["ok"] = False
            result["errors"].append(f"{name}: {exc!r}")

    result["editable"] = _infra_editable(result["infra"])
    if result["editable"]:
        result["warnings"].append(
            "editable=true：infra 来自源码/editable 安装，只证明源码态可用，"
            "不能作为发布包证据；发布校验须对冻结产物跑 verify-release --backend-only"
        )
        print(f"[check-infra] {result['warnings'][-1]}", file=sys.stderr)
    if getattr(sys, "frozen", False):
        # 冻结包口径不变：infra 必须随包（_MEIPASS 下），否则就是打进了 sitepackages
        base = getattr(sys, "_MEIPASS", None)
        if base and result["infra"] and not Path(result["infra"]).resolve().is_relative_to(
            Path(base).resolve()
        ):
            result["ok"] = False
            result["errors"].append(
                f"frozen 包里 infra 不在 _MEIPASS 下：{result['infra']}（内嵌依赖不完整）"
            )
    if hasattr(sys.stdout, "reconfigure"):
        # 自检 JSON 会被 verify-release 用 UTF-8 解析，别让控制台代码页把它变成乱码
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="local resource manager backend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-access-log", action="store_true")
    parser.add_argument(
        "--check-infra",
        action="store_true",
        help="只打印 infra 渠道自检结果并退出（发布校验用，不起服务）",
    )
    args = parser.parse_args()
    if args.check_infra:
        sys.exit(_check_infra())

    import uvicorn  # 起服务时才需要，自检路径保持轻量

    from app.main import app

    uvicorn.run(app, host=args.host, port=args.port, access_log=not args.no_access_log)


if __name__ == "__main__":
    main()
