"""Process-local admission control for background work during data relocation."""

import asyncio
from contextlib import asynccontextmanager
from threading import Lock

_relocation_lock = Lock()
_admission_lock = Lock()
_background_writers = 0


def relocation_in_progress() -> bool:
    return _relocation_lock.locked()


def reserve_relocation() -> bool:
    with _admission_lock:
        return _background_writers == 0 and _relocation_lock.acquire(blocking=False)


def finish_relocation() -> None:
    _relocation_lock.release()


def try_begin_write() -> bool:
    global _background_writers
    with _admission_lock:
        if relocation_in_progress():
            return False
        _background_writers += 1
        return True


def end_write() -> None:
    global _background_writers
    with _admission_lock:
        _background_writers -= 1


@asynccontextmanager
async def background_write():
    """Wait for relocation before accepting a file-writing unit from an existing queue."""
    while not try_begin_write():
        await asyncio.sleep(0.2)
    try:
        yield
    finally:
        end_write()
