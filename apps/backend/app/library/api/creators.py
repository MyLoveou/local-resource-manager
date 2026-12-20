"""通用创作者（creators）与资源署名（resource_credits）的统一 API。

本层只做 HTTP 参数/错误映射；SQL/ORM 查询与写入都在
infrastructure/repositories_creators.py，通过 get_creator_repo 注入。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.library.api.deps import get_creator_repo
from app.library.application.creator_schemas import (
    CreatorCapabilitiesOut,
    CreatorCreate,
    CreatorDetail,
    CreatorList,
    CreatorMergeRequest,
    CreatorUpdate,
    CreditRoleGroupOut,
    CreditRoleOut,
    ResourceCreditsOut,
    ResourceCreditsPut,
    TypeCreditCapabilityOut,
)
from app.library.domain.credits import (
    CREDIT_ROLES,
    ROLE_GROUPS,
    group_of_role,
    is_known_group,
    is_known_role,
    roles_in_group,
)
from app.library.domain.models import ResourceType
from app.library.domain.type_profile import TYPE_PROFILES, roles_for_type

router = APIRouter(tags=["library-creators"])

_MAX_PAGE = 200
_GROUP_ORDER = {group.key: index for index, group in enumerate(ROLE_GROUPS)}
_ALL_ROLES = tuple(role.key for role in CREDIT_ROLES)


def _resolve_roles(group: str | None, role: str | None) -> tuple[str, ...]:
    clean_group = (group or "").strip() or None
    clean_role = (role or "").strip() or None
    if clean_group and not is_known_group(clean_group):
        raise HTTPException(status_code=422, detail="unknown credit role group")
    if clean_role and not is_known_role(clean_role):
        raise HTTPException(status_code=422, detail="unknown credit role")
    if clean_role and clean_group and group_of_role(clean_role) != clean_group:
        return ()
    if clean_role:
        return (clean_role,)
    if clean_group:
        return roles_in_group(clean_group)
    return _ALL_ROLES


def _raise_http(exc: Exception) -> None:
    if isinstance(exc, FileExistsError):
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if isinstance(exc, LookupError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    raise exc


@router.get("/creators/capabilities", response_model=CreatorCapabilitiesOut)
async def get_creator_capabilities() -> CreatorCapabilitiesOut:
    return CreatorCapabilitiesOut(
        groups=[
            CreditRoleGroupOut(
                key=group.key, label=group.label, roles=list(roles_in_group(group.key))
            )
            for group in ROLE_GROUPS
        ],
        roles=[
            CreditRoleOut(key=role.key, label=role.label, group=role.group)
            for role in CREDIT_ROLES
        ],
        types=[
            TypeCreditCapabilityOut(
                type=profile.type.value,
                label=profile.label,
                credit_groups=sorted(
                    profile.credit_groups,
                    key=lambda key: _GROUP_ORDER.get(key, 999),
                ),
                default_credit_role=profile.default_credit_role,
                roles=list(roles_for_type(profile.type.value)),
            )
            for profile in TYPE_PROFILES
            if profile.enabled
        ],
    )


@router.get("/creators", response_model=CreatorList)
async def list_creators(
    q: str | None = Query(default=None, max_length=200),
    group: str | None = Query(default=None, max_length=40),
    role: str | None = Query(default=None, max_length=40),
    type_: ResourceType | None = Query(default=None, alias="type"),
    limit: int = Query(default=50, ge=1, le=_MAX_PAGE),
    offset: int = Query(default=0, ge=0),
    repo: Any = Depends(get_creator_repo),
) -> CreatorList:
    roles = _resolve_roles(group, role)
    type_value = type_.value if type_ is not None else None
    if len(roles) == 0:
        return CreatorList(items=[], total=0, limit=limit, offset=offset)
    return await repo.list_creators(
        q=q,
        roles=roles,
        filtered=bool(group or role or type_value),
        type_value=type_value,
        limit=limit,
        offset=offset,
    )


@router.get("/creators/{creator_id}", response_model=CreatorDetail)
async def get_creator(creator_id: int, repo: Any = Depends(get_creator_repo)) -> CreatorDetail:
    try:
        return await repo.get_creator(creator_id)
    except (LookupError, ValueError, FileExistsError) as exc:
        _raise_http(exc)


@router.post("/creators", response_model=CreatorDetail)
async def create_creator(
    body: CreatorCreate, repo: Any = Depends(get_creator_repo)
) -> CreatorDetail:
    try:
        return await repo.create_creator(body)
    except (LookupError, ValueError, FileExistsError) as exc:
        _raise_http(exc)


@router.patch("/creators/{creator_id}", response_model=CreatorDetail)
async def update_creator(
    creator_id: int, body: CreatorUpdate, repo: Any = Depends(get_creator_repo)
) -> CreatorDetail:
    try:
        return await repo.update_creator(creator_id, body)
    except (LookupError, ValueError, FileExistsError) as exc:
        _raise_http(exc)


@router.delete("/creators/{creator_id}", status_code=204)
async def delete_creator(creator_id: int, repo: Any = Depends(get_creator_repo)) -> None:
    try:
        await repo.delete_creator(creator_id)
    except (LookupError, ValueError, FileExistsError) as exc:
        _raise_http(exc)


@router.post("/creators/{creator_id}/merge", response_model=CreatorDetail)
async def merge_creator(
    creator_id: int, body: CreatorMergeRequest, repo: Any = Depends(get_creator_repo)
) -> CreatorDetail:
    try:
        return await repo.merge_creator(creator_id, body.source_id)
    except (LookupError, ValueError, FileExistsError) as exc:
        _raise_http(exc)


@router.get("/resources/{resource_id}/credits", response_model=ResourceCreditsOut)
async def get_resource_credits(
    resource_id: int, repo: Any = Depends(get_creator_repo)
) -> ResourceCreditsOut:
    try:
        return await repo.get_resource_credits(resource_id)
    except (LookupError, ValueError, FileExistsError) as exc:
        _raise_http(exc)


@router.put("/resources/{resource_id}/credits", response_model=ResourceCreditsOut)
async def put_resource_credits(
    resource_id: int, body: ResourceCreditsPut, repo: Any = Depends(get_creator_repo)
) -> ResourceCreditsOut:
    try:
        return await repo.put_resource_credits(resource_id, body)
    except (LookupError, ValueError, FileExistsError) as exc:
        _raise_http(exc)
