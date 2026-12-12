"""冻结后端入口（PyInstaller onedir）：参数与主进程 spawn 约定一致。"""

from __future__ import annotations

import argparse
import importlib
import json
import sys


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
    result: dict = {"ok": True, "infra": None, "modules": {}, "errors": []}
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
