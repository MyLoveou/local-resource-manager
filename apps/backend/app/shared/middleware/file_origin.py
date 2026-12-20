"""Electron `file://` 渲染页的 CORS 逐请求放行。

生产态渲染进程由 `win.loadFile()` 打开，页面 origin 是 `file://`，跨源请求的
`Origin` 头是字符串 `"null"`。`"null"` 不是可信来源：任意网页里的沙箱 iframe、
`data:` 页面、`srcdoc` 页面都发同样的 `"null"`，所以不能把它写进
`settings.cors_origins`（那等于对所有本地网页开放响应读取）。

改成逐个请求判断：只有确实带本进程 token（或媒体路径签名）的 null-origin
请求，才补 `Access-Control-Allow-Origin: null`；其余 null-origin 请求即使命中
免鉴权端点也读不到响应体。预检（OPTIONS）按规范不带凭证，只能先应答——真正
的请求仍要过 token 校验，所以预检放行本身不泄露数据。

本中间件必须注册在 CORS 之后（Starlette 里后注册的更靠外），先拿到响应再补头。
"""

from __future__ import annotations

import secrets

from fastapi import Request
from fastapi.responses import Response

from app.shared.config import settings
from app.shared.media_auth import verify_media_path

FILE_ORIGIN = "null"


def _bearer_matches(request: Request, token: str) -> bool:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer":
        return False
    return secrets.compare_digest(value.strip().encode("utf-8"), token.encode("utf-8"))


def _trusted(request: Request) -> bool:
    """该 null-origin 请求是否已证明来自本应用的渲染进程。"""
    token = settings.token
    if not token:
        # 未启用鉴权：null-Origin 页面无法自证身份，一律不补 CORS 头。
        # 不能退到媒体签名兜底——`verify_media_path` 在无 token 时是「全放行」
        # 语义（没有密钥就不验签名），拿它判可信等于对所有本地网页开门。
        # 需要 file:// 渲染页时请设置 BACKEND_TOKEN（启动日志会告警）。
        return False
    if _bearer_matches(request, token):
        return True
    return verify_media_path(
        request.url.path,
        request.query_params.get("exp"),
        request.query_params.get("sig"),
    )


def _preflight(request: Request) -> Response:
    response = Response(status_code=204)
    response.headers["access-control-allow-origin"] = FILE_ORIGIN
    response.headers["access-control-allow-methods"] = request.headers.get(
        "access-control-request-method", "GET, POST, PUT, PATCH, DELETE"
    )
    requested = request.headers.get("access-control-request-headers")
    if requested:
        response.headers["access-control-allow-headers"] = requested
    response.headers["access-control-max-age"] = "600"
    response.headers["vary"] = "Origin"
    return response


async def allow_file_origin(request: Request, call_next):
    if request.headers.get("origin") != FILE_ORIGIN:
        return await call_next(request)
    if request.method == "OPTIONS":
        return _preflight(request)
    response = await call_next(request)
    if _trusted(request):
        response.headers["access-control-allow-origin"] = FILE_ORIGIN
        vary = response.headers.get("vary")
        response.headers["vary"] = f"{vary}, Origin" if vary else "Origin"
    return response
