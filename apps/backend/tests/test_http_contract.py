"""HTTP 路由契约：挂载前缀只写一次，子路由路径相对挂载点。

回归 B1（审查 2026-12-12）：`lyrics.py` 与 `novel_ocr.py` 把 `/library` 又写了一遍，
`app.include_router(library_router, prefix="/library")` 叠加后变成
`/library/library/...`，而前端 `infrastructure/http/{lyrics,novels}.ts` 调用的是
`/library/...`，导致音频歌词与小说 OCR 运行时 404（OpenAPI 里只有三条错路径）。

三条断言：
1. OpenAPI 中不存在任何 `/library/library/...`；
2. B1 涉及的三个端点落在 `/library` 下；
3. 前端 `infrastructure/http/*.ts` 里出现的 `/library/...` 字面路径都能在后端
   OpenAPI 中找到（参数名归一化为 `*` 后比较）。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND_HTTP = (
    BACKEND.parent / "desktop" / "src" / "renderer" / "src" / "infrastructure" / "http"
)

# B1 修复后必须存在的端点；这三个路径是前端真实调用点，改动等于改契约。
EXPECTED_ENDPOINTS = (
    ("/library/resources/{resource_id}/lyrics", "get"),
    ("/library/novel/ocr/engine", "get"),
    ("/library/novel/ocr", "post"),
)

_LITERAL = re.compile(r"""['"`](/library/[^'"`]*)['"`]""")
_TYPE_REF = re.compile(r"(paths|operations)\[")


def _paths() -> dict[str, Any]:
    from app.main import app

    return app.openapi()["paths"]


def _normalize(path: str) -> str:
    """把路径参数统一成 `*`：前端 `${id}` 与后端 `{resource_id}` 才能对齐。"""
    path = path.split("?")[0].split("#")[0]
    path = re.sub(r"\$\{[^}]*\}", "*", path)
    return re.sub(r"\{[^}]*\}", "*", path)


def test_no_doubled_library_prefix() -> None:
    """/library 只能出现在挂载点一次：任何 /library/library/... 都是重复前缀。"""
    bad = sorted(path for path in _paths() if "/library/library" in path)
    assert bad == [], f"路由把 /library 挂载前缀写了两次：{bad}"


def test_b1_endpoints_mounted_once_under_library() -> None:
    """B1 涉及的三个端点必须落在 /library 下（前端调用方以此为准）。"""
    paths = _paths()
    for path, method in EXPECTED_ENDPOINTS:
        assert path in paths, f"缺少路由 {method.upper()} {path}；挂载前缀可能被重复拼接"
        assert method in paths[path], f"{path} 没有 {method.upper()} 方法"
        doubled = path.replace("/library/", "/library/library/", 1)
        assert doubled not in paths, f"{method.upper()} {path} 被注册成了重复前缀 {doubled}"


def test_frontend_library_paths_exist_in_openapi() -> None:
    """前端字面写出的 /library/... 路径必须在后端存在，防止再次出现"前端调不存在的路由"。"""
    if not FRONTEND_HTTP.is_dir():
        import pytest

        pytest.skip(f"未找到前端目录：{FRONTEND_HTTP}")

    backend = {_normalize(path) for path in _paths()}
    missing: list[str] = []
    for file in sorted(FRONTEND_HTTP.glob("*.ts")):
        if file.name.endswith(".test.ts"):
            continue
        for line in file.read_text(encoding="utf-8").splitlines():
            if _TYPE_REF.search(line):  # paths[...] / operations[...] 是类型引用，不是请求路径
                continue
            for literal in _LITERAL.findall(line):
                if "/library/" not in literal:
                    continue
                if _normalize(literal) not in backend:
                    missing.append(f"{file.name}: {literal}")
    assert missing == [], "前端调用了后端不存在的路由：\n" + "\n".join(sorted(set(missing)))
