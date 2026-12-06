"""通用系列 API：/library/franchises。

跨资源类型的作品系列（如电影三部曲），成员按手动顺序排列；与番剧的季/集无关。
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.schemas_franchises import (
    FranchiseCreate,
    FranchiseItemCreate,
    FranchiseList,
    FranchisePatch,
    FranchiseReorder,
)
from app.library.domain.models import Franchise, FranchiseItem
from app.library.infrastructure.repositories_franchises import FranchiseRepository
from app.shared.db.db import get_session

router = APIRouter(prefix="/franchises", tags=["library-franchises"])


def _repo(session: AsyncSession = Depends(get_session)) -> FranchiseRepository:
    return FranchiseRepository(session)


async def _require(repo: FranchiseRepository, franchise_id: int) -> Franchise:
    franchise = await repo.get(franchise_id)
    if franchise is None:
        raise HTTPException(status_code=404, detail="franchise not found")
    return franchise


@router.get("", response_model=FranchiseList)
async def list_franchises(
    repo: FranchiseRepository = Depends(_repo),
) -> FranchiseList:
    return FranchiseList(items=await repo.list())


@router.post("", response_model=Franchise, status_code=201)
async def create_franchise(
    body: FranchiseCreate,
    repo: FranchiseRepository = Depends(_repo),
) -> Franchise:
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="name required")
    return await repo.create(name=name, description=body.description)


@router.get("/{franchise_id}", response_model=Franchise)
async def get_franchise(
    franchise_id: int,
    repo: FranchiseRepository = Depends(_repo),
) -> Franchise:
    return await _require(repo, franchise_id)


@router.patch("/{franchise_id}", response_model=Franchise)
async def update_franchise(
    franchise_id: int,
    body: FranchisePatch,
    repo: FranchiseRepository = Depends(_repo),
) -> Franchise:
    values = body.model_dump(exclude_unset=True)
    if "name" in values and not str(values["name"] or "").strip():
        raise HTTPException(status_code=422, detail="name required")
    await _require(repo, franchise_id)
    franchise = await repo.update(franchise_id, **values)
    if franchise is None:
        raise HTTPException(status_code=404, detail="franchise not found")
    return franchise


@router.delete("/{franchise_id}", status_code=204)
async def delete_franchise(
    franchise_id: int,
    repo: FranchiseRepository = Depends(_repo),
) -> None:
    if not await repo.delete(franchise_id):
        raise HTTPException(status_code=404, detail="franchise not found")


@router.post("/{franchise_id}/items", response_model=FranchiseItem, status_code=201)
async def add_franchise_item(
    franchise_id: int,
    body: FranchiseItemCreate,
    repo: FranchiseRepository = Depends(_repo),
) -> FranchiseItem:
    """加成员；重复添加幂等返回已有成员。"""
    await _require(repo, franchise_id)
    item = await repo.add_item(franchise_id, body.resource_id, note=body.note)
    if item is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return item


@router.delete("/{franchise_id}/items/{resource_id}", status_code=204)
async def remove_franchise_item(
    franchise_id: int,
    resource_id: int,
    repo: FranchiseRepository = Depends(_repo),
) -> None:
    await _require(repo, franchise_id)
    if not await repo.remove_item(franchise_id, resource_id):
        raise HTTPException(status_code=404, detail="franchise item not found")


@router.patch("/{franchise_id}/items/order", response_model=Franchise)
async def reorder_franchise_items(
    franchise_id: int,
    body: FranchiseReorder,
    repo: FranchiseRepository = Depends(_repo),
) -> Franchise:
    await _require(repo, franchise_id)
    franchise = await repo.reorder(franchise_id, body.resource_ids)
    if franchise is None:
        raise HTTPException(status_code=404, detail="franchise not found")
    return franchise
