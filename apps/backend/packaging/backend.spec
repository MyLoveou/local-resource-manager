# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir 单目录打包：后端子 exe + 随包 migrations。

infra 渠道（infra / infracomic）的实现来自 apps/backend/vendor/infra 里的 wheel。
它们在函数内懒 import（`from infra.platforms.comics import Comics`），PyInstaller 的
静态扫描看不到；而 vendored 目录之外的 editable 安装不能当作发布输入。所以这里
直接解 vendored wheel 建立 sys.path，让 Analysis 只看见 wheel 里的 infra，并把
wheel 内的 .py 全部列进 hiddenimports、非 .py（charset.json / rules/*.json）列进 datas。
少任何一项，冻结包里这两个渠道就 import 失败、界面表现为渠道静默消失
（见 docs/reviews/2026-12-12-audit/06-engineering-process.md F2）。
"""
import sys
import tempfile
import zipfile
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

BACKEND = Path(SPECPATH).parent
INFRA_DIR = BACKEND / "vendor" / "infra"

binaries, datas, hiddenimports = [], [], []

# Conda 发行版把 OpenSSL/ffi/sqlite 等运行库放在 Library/bin（PyInstaller 默认不收）
for package in ("onnxruntime", "tokenizers", "pillow_heif", "rapidocr"):
    _datas, _binaries, _hidden = collect_all(package)
    datas += _datas
    binaries += _binaries
    hiddenimports += _hidden

# --- infra：vendored wheel 是唯一输入（不看 site-packages、不依赖 editable 安装）---
infra_wheels = sorted(INFRA_DIR.glob("*.whl"))
if not infra_wheels:
    raise SystemExit(
        f"[backend.spec] 缺少 vendored infra wheel：{INFRA_DIR}\n"
        "  → 发布包会静默缺少 infra/infracomic 两个渠道。"
        "先按 apps/backend/vendor/infra/README.md 补 wheel 再打包。"
    )

_infra_site = Path(tempfile.mkdtemp(prefix="infra-vendor-"))
for _wheel in infra_wheels:
    with zipfile.ZipFile(_wheel) as _zf:
        _zf.extractall(_infra_site)

# 让 Analysis 从 vendored 副本 import infra；同时自检，防止悄悄回退到本机 editable
sys.path.insert(0, str(_infra_site))
import infra  # noqa: E402  （放在 sys.path 调整之后）

_infra_file = Path(infra.__file__).resolve()
if _infra_site.resolve() not in _infra_file.parents:
    raise SystemExit(
        f"[backend.spec] infra 解析到了 vendored wheel 之外：{_infra_file}\n"
        "  → 冻结结果会随构建机环境漂移，不是可发布输入。"
    )

INFRA_MODULES = []
for _wheel in infra_wheels:
    with zipfile.ZipFile(_wheel) as _zf:
        for _name in _zf.namelist():
            if not _name.startswith("infra/") or _name.endswith("/"):
                continue
            if "__pycache__" in _name:
                continue
            if _name.endswith(".py"):
                _module = _name[:-3].replace("/", ".")
                if _module.endswith(".__init__"):
                    _module = _module[: -len(".__init__")]
                INFRA_MODULES.append(_module)
                hiddenimports.append(_module)
            else:
                # 包内数据文件按 wheel 内相对路径落盘（_internal/infra/...）
                datas.append(
                    (str(_infra_site / _name), str(Path(_name).parent).replace("\\", "/"))
                )

# 冻结后必须能 import 的渠道入口（懒加载点，静态分析发现不了）
INFRA_REQUIRED = (
    "infra.platforms.comics",
    "infra.platforms.novels",
    "infra.platforms.ciweimao.api",
    "infra.platforms.fanqie.api",
    "infra.platforms.qidian.api",
    "infra.platforms.rules.model",
)
INFRA_REQUIRED_DATA = (
    "infra/platforms/fanqie/charset.json",
    "infra/platforms/rules/sources/ehentai.json",
    "infra/platforms/douyin/token_config.json",
)

_conda_bin = Path(sys.base_prefix) / "Library" / "bin"
for _name in (
    "libssl-3-x64.dll",
    "libcrypto-3-x64.dll",
    "ffi.dll",
    "sqlite3.dll",
    "liblzma.dll",
    "LIBBZ2.dll",
    "libexpat.dll",
    "libmpdec-4.dll",
    "zstd.dll",
):
    _dll = _conda_bin / _name
    if _dll.exists():
        binaries.append((str(_dll), "."))

a = Analysis(
    [str(BACKEND / "run_server.py")],
    pathex=[str(BACKEND)],
    binaries=binaries,
    datas=datas + [
        (
            str(BACKEND / "app" / "shared" / "db" / "migrations"),
            "app/shared/db/migrations",
        ),
        (
            str(BACKEND / "app" / "prompts" / "data"),
            "app/prompts/data",
        ),
    ],
    hiddenimports=hiddenimports + [
        # uvicorn 动态导入的 loop/protocol/lifespan 实现
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.loops.asyncio",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.protocols.websockets.websockets_impl",
        "uvicorn.lifespan.on",
        # SQLAlchemy async + aiosqlite
        "sqlalchemy.dialects.sqlite.aiosqlite",
        "aiosqlite",
        # 监控
        "watchdog.observers.polling",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)

# 打包即门禁：infra 的模块与数据缺一个就失败，别让发布包"看起来正常但没有渠道"
_pure = {entry[0] for entry in a.pure}
_missing_modules = [m for m in INFRA_REQUIRED if m not in _pure]
_bundle_datas = {str(entry[0]).replace("\\", "/") for entry in a.datas}
_missing_data = [d for d in INFRA_REQUIRED_DATA if d not in _bundle_datas]
if _missing_modules or _missing_data:
    raise SystemExit(
        "[backend.spec] infra 未完整进入冻结包："
        f"缺模块 {_missing_modules}，缺数据 {_missing_data}"
    )

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="source-manager-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="source-manager-backend",
)
