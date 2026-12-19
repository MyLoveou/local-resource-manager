"""空库时写入演示资源（用户主动触发的示例素材，不随启动自动写入）。"""
import asyncio
import weakref

from app.library.infrastructure.demo_covers import local_cover_uri
from app.library.infrastructure.repositories import ResourceRepository
from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
)

DEMO_IMAGE_COUNT = 200
DEMO_VIDEO_COUNT = 80
_PICSUM_PREFIX = "https://picsum.photos"

# 按事件循环各持一把锁：同一进程内并发双击只会有一个请求真正写入。
# 用 WeakKeyDictionary 避免测试中多个事件循环复用同一把已绑定 loop 的 Lock。
_seed_locks: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock]" = (
    weakref.WeakKeyDictionary()
)


def _seed_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _seed_locks.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _seed_locks[loop] = lock
    return lock


def _demo_resources() -> list[Resource]:
    images = [
        Resource(
            type=ResourceType.IMAGE,
            title=f"图片{i}",
            cover_path=local_cover_uri("图", i),
            status=ResourceStatus.ACTIVE,
        )
        for i in range(1, DEMO_IMAGE_COUNT + 1)
    ]
    videos = [
        Resource(
            type=ResourceType.VIDEO,
            title=f"视频{i}",
            cover_path=local_cover_uri("视", i),
            status=ResourceStatus.ACTIVE,
        )
        for i in range(1, DEMO_VIDEO_COUNT + 1)
    ]
    return images + videos


async def seed_demo_if_empty(repo: ResourceRepository) -> int:
    """库为空时插入演示数据，返回写入条数。

    用全表计数判空：即使用户只放入了隐私库内容或回收站内容，也不会再写入示例。
    已有内容时返回 0 且不做任何修改；并发调用串行化后仍保证只写入一次。
    """
    async with _seed_lock():
        if await repo.count_all() > 0:
            return 0
        return await repo.create_many(_demo_resources())


async def replace_remote_demo_covers(repo: ResourceRepository) -> int:
    """把已写入的 picsum 远程封面换成本地 SVG（已有库不必删库重建）。"""
    return await repo.rewrite_covers_starting_with(
        _PICSUM_PREFIX,
        lambda type_, row_id: local_cover_uri("图" if type_ == "image" else "视", row_id),
    )
