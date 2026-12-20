"""合集导出：把成员的主文件、剧集与特典按顺序复制到目标目录。

三件事在这里收口：

- **完整性**：以前只导 `primary`，番剧导出后是一堆空目录式的"只有第一集"。现在按当前
  数据模型展开：主文件 → 各季各集 → 特典，顺序与合集成员顺序一致。
- **可中断**：复制分块进行（8 MiB），每块之间检查取消标记；取消后删掉**本次新写**的
  目标文件，导出前就存在的文件不动。
- **幂等**：同名且同大小的目标文件直接跳过（不产生第二份拷贝）；同名不同大小则原子覆盖
  （先写 `<name>.part` 再 `os.replace`），中断也不会留下半截文件。

命名沿用既有约定 `{序号:03d}_{安全标题}{后缀}`，单主文件成员的导出结果与旧版逐字一致；
剧集追加 `_S{季:02d}E{集:03d}`，特典追加 `_extra{序号:02d}`。
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from app.library.application.export_naming import export_name, safe_title
from app.library.application.export_progress import ExportRun
from app.library.application.schemas import CollectionExportResult
from app.library.domain.media_types import (
    FILE_ROLE_EPISODE,
    FILE_ROLE_EXTRA,
    FILE_ROLE_PRIMARY,
)
from app.library.domain.models import Resource
from app.library.infrastructure.repositories_resources import ExportSource
from app.shared.errors import AppError

# 复制分块：取消只在块之间生效，块太大时"取消"要等很久
CHUNK = 8 * 1024 * 1024
PART_SUFFIX = ".part"


class ExportSourceReader(Protocol):
    """导出只需要仓储的这一条只读能力（测试可替换成内存实现）。"""

    async def export_sources(self, resource_ids: list[int]) -> list[ExportSource]: ...


@dataclass(frozen=True)
class ExportItem:
    """一个待导出文件：源路径 + 目标文件名。"""

    source: Path
    name: str
    resource_id: int
    role: str


@dataclass
class ExportPlan:
    """导出计划：items 是全量待拷清单，skipped 是源缺失/不可用的条目数。"""

    items: list[ExportItem] = field(default_factory=list)
    skipped: int = 0


@dataclass
class ExportReport:
    """一次复制的计数结果（取消/失败也照实回报）。"""

    exported: int = 0
    existing: int = 0
    overwritten: int = 0
    failed: int = 0
    skipped: int = 0
    cleaned: int = 0
    cancelled: bool = False


class _Cancelled(Exception):
    """复制中途被取消（内部信号，不外传）。"""


def _stem(index: int, title: str, ext: str) -> str:
    """旧约定的文件名主体 `{序号:03d}_{安全标题}`（安全标题只清洗一次）。"""
    name = export_name(index, title, ext)
    return name[: -len(ext)] if ext else name


def _item_name(index: int, title: str, source: ExportSource) -> str:
    """按角色给目标文件名；主文件保持旧约定。"""
    ext = Path(source.path).suffix
    stem = _stem(index, title, ext)
    if source.role == FILE_ROLE_EPISODE:
        season = source.season_number or 0
        episode = source.episode_number or 0
        return f"{stem}_S{season:02d}E{episode:03d}{ext}"
    if source.role == FILE_ROLE_EXTRA:
        return f"{stem}_extra{source.ordinal + 1:02d}{ext}"
    if source.ordinal:
        # 同一资源有多个 primary（极少见）：后续文件加序号，避免互相覆盖
        return f"{stem}_p{source.ordinal + 1:02d}{ext}"
    return f"{stem}{ext}"


def plan_export(members: list[Resource], sources: list[ExportSource]) -> ExportPlan:
    """把"成员顺序 + 每资源文件"摊平成待拷清单。

    纯函数：不碰文件系统、不查库，测试可以直接喂构造好的数据。
    """
    plan = ExportPlan()
    for index, member in enumerate(members, start=1):
        if member.id is None:
            plan.skipped += 1
            continue
        title = safe_title(member.title or "")
        mine = [item for item in sources if item.resource_id == member.id]
        if not mine:
            plan.skipped += 1
            continue
        for source in mine:
            plan.items.append(
                ExportItem(
                    source=Path(source.path),
                    name=_item_name(index, title, source),
                    resource_id=member.id,
                    role=source.role,
                )
            )
    return plan


def _copy_atomic(source: Path, target: Path, run: ExportRun) -> None:
    """分块复制到 `<name>.part`，完成后原子改名；取消/失败都不留半成品。"""
    part = target.with_name(target.name + PART_SUFFIX)
    try:
        with source.open("rb") as src, part.open("wb") as out:
            while True:
                if run.cancel_requested:
                    raise _Cancelled
                chunk = src.read(CHUNK)
                if not chunk:
                    break
                out.write(chunk)
        os.replace(part, target)
    except BaseException:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise


async def run_export(plan: ExportPlan, target: Path, run: ExportRun) -> ExportReport:
    """执行计划；逐文件推进 run.done，取消后清理本次产物。"""
    report = ExportReport(skipped=plan.skipped)
    run.total = len(plan.items)
    for item in plan.items:
        if run.cancel_requested:
            break
        destination = target / item.name
        if not item.source.is_file():
            report.skipped += 1
            run.done += 1
            continue
        overwritten = False
        try:
            if destination.is_file():
                if _same_size(item.source, destination):
                    # 幂等：上次已经导出过同一份文件，不再产生第二份拷贝
                    report.existing += 1
                    run.done += 1
                    continue
                overwritten = True
            await asyncio.to_thread(_copy_atomic, item.source, destination, run)
        except _Cancelled:
            report.cancelled = True
            break
        except OSError:
            report.failed += 1
            run.done += 1
            continue
        if overwritten:
            report.overwritten += 1
        else:
            # 只有"本次新建"的目标文件才列进清理清单；覆盖前它本来就存在
            run.created.append(str(destination))
        report.exported += 1
        run.done += 1
    if run.cancel_requested:
        report.cancelled = True
    if report.cancelled:
        report.cleaned = _cleanup(run)
    return report


def _same_size(source: Path, destination: Path) -> bool:
    try:
        return source.stat().st_size == destination.stat().st_size
    except OSError:
        return False


def _cleanup(run: ExportRun) -> int:
    """取消后删掉本次新写出的文件（半成品已在 _copy_atomic 里清掉）。"""
    removed = clean_export_files(run.created)
    run.created.clear()
    return removed


def clean_export_files(paths: list[str]) -> int:
    """删除给定的目标文件（只删仍存在的普通文件），返回删除数。

    请求被取消/客户端断开时复制线程可能已经产出一部分文件，这条路径让
    用例层能在 finally 里补一次清理，而不是把半成品留在用户目录里。
    """
    removed = 0
    for raw in paths:
        path = Path(raw)
        try:
            if path.is_file():
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def _target_dir(target_dir: str) -> Path:
    target = Path(target_dir).resolve()
    if not target.is_dir():
        raise AppError(status_code=400, detail="target directory not found")
    return target


async def export_collection(
    resources: ExportSourceReader,
    members: list[Resource],
    target_dir: str,
    run: ExportRun | None = None,
) -> CollectionExportResult:
    """导出合集全部文件；run 用于上报进度与取消。"""
    if not members:
        raise AppError(status_code=422, detail="collection has no members")
    target = _target_dir(target_dir)
    run = run or ExportRun(collection_id=0, target_dir=str(target))
    member_ids = [member.id for member in members if member.id is not None]
    sources = await resources.export_sources(member_ids)
    plan = plan_export(members, sources)
    run.total = len(plan.items)
    report = await run_export(plan, target, run)
    return CollectionExportResult(
        exported=report.exported,
        skipped=report.skipped,
        total=len(plan.items),
        existing=report.existing,
        overwritten=report.overwritten,
        failed=report.failed,
        cleaned=report.cleaned,
        cancelled=report.cancelled,
        target_dir=str(target),
    )
