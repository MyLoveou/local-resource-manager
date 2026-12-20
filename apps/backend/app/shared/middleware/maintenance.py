"""Keep an online relocation snapshot safe from concurrent API writes."""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.shared.api_envelope import error_envelope
from app.shared.maintenance import end_write, try_begin_write

_WRITES = {"POST", "PUT", "PATCH", "DELETE"}
_RELOCATION_COMMANDS = {"/settings/relocate", "/settings/relocate/release"}


async def guard_writes(request: Request, call_next):
    if request.method not in _WRITES or (
        request.method == "POST" and request.url.path.rstrip("/") in _RELOCATION_COMMANDS
    ):
        return await call_next(request)
    if not try_begin_write():
        return JSONResponse(
            status_code=409,
            content=error_envelope("数据目录正在迁移或等待重启切换，暂时无法保存修改", code=409),
        )
    try:
        return await call_next(request)
    finally:
        end_write()
