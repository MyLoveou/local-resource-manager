"""监视器管理器：设置保存后整体重启文件监视器。

- main.py lifespan 实例化并 apply 启动配置；退出时 shutdown
- settings service 在保存后调用 apply 重配
"""
from __future__ import annotations

import asyncio
from threading import Lock
from typing import Awaitable, Callable, Optional

from app.library.domain.models import ResourceType
from app.shared.log import logger
from app.shared.utils.file_event_handler import FileEventHandler
from app.shared.utils.file_watcher import FileEvent

WatchCallback = Callable[[FileEvent, ResourceType], None]
CatchUpHook = Callable[[dict[ResourceType, list[str]]], Awaitable[None]]


class WatchManager:
    """持有当前 FileEventHandler；apply(dirs) = 停旧起新。"""

    def __init__(self) -> None:
        self._lock = Lock()
        self._handler: Optional[FileEventHandler] = None
        self._dirs: dict[ResourceType, list[str]] = {}
        self._callbacks: Optional[dict[ResourceType, WatchCallback]] = None
        self._catch_up_hook: Optional[CatchUpHook] = None

    def set_catch_up_hook(self, hook: Optional[CatchUpHook]) -> None:
        """注册补扫回调（main 启动时接上 watch_bridge.catch_up）。

        settings 用例只认识 watch_manager，不反向 import watch_bridge，
        这样 settings.service ↔ watch_bridge 的文件级 import 环就不存在了。
        """
        self._catch_up_hook = hook

    def schedule_catch_up(self, dirs: dict[ResourceType, list[str]]) -> None:
        """在当前事件循环里调度补扫；未注册 hook / 无运行中的循环时为 no-op。"""
        if not dirs or self._catch_up_hook is None:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return
        asyncio.create_task(self._catch_up_hook(dict(dirs)))

    def apply(
        self,
        dirs: dict[ResourceType, list[str]],
        callbacks: Optional[dict[ResourceType, WatchCallback]] = None,
    ) -> None:
        """按新配置重启监视器（空配置 = 停止监视）。

        首次 apply 传入 callbacks 后被记住；后续重配（如设置保存）无需再传。
        """
        with self._lock:
            if callbacks is not None:
                self._callbacks = callbacks
            old = self._handler
            if old is not None:
                try:
                    old.stop()
                except Exception:  # noqa: BLE001 — 停旧失败不阻断起新
                    logger.exception("停止旧监视器失败")
            self._dirs = dict(dirs)
            self._handler = FileEventHandler(watch_dirs=self._dirs, callbacks=self._callbacks)
            if self._dirs:
                self._handler.start()
                logger.info("监视器已按新配置启动: %s", self._dirs)
            else:
                logger.info("监视目录为空，监视器未启动")

    def shutdown(self) -> None:
        with self._lock:
            if self._handler is not None:
                self._handler.stop()
                self._handler = None


# 进程级单例：main.py 与 settings service 共用
watch_manager = WatchManager()
