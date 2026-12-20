"""通用创作者 / 资源署名的 API 契约。"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.shared.models import ApiModel, StrictApiModel

CreatorKind = Literal["person", "organization", "other"]


class CreatorRoleCount(ApiModel):
    role: str
    group: str | None = None
    count: int = 0


class CreatorSummary(ApiModel):
    id: int
    kind: str = "person"
    name: str
    sort_name: str | None = None
    mbid: str | None = None
    bio: str = ""
    avatar_url: str = ""
    links: list[str] = Field(default_factory=list)
    source: str = "manual"
    roles: list[str] = Field(default_factory=list)
    role_groups: list[str] = Field(default_factory=list)
    role_counts: list[CreatorRoleCount] = Field(default_factory=list)
    resource_count: int = 0
    type_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class CreatorList(ApiModel):
    items: list[CreatorSummary] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0


class CreatorCreditItem(ApiModel):
    id: int
    title: str
    type: str
    role: str
    credit: str | None = None
    position: int = 0


class CreatorCreditGroup(ApiModel):
    type: str
    items: list[CreatorCreditItem] = Field(default_factory=list)


class CreatorDetail(CreatorSummary):
    role_counts: list[CreatorRoleCount] = Field(default_factory=list)
    groups: list[CreatorCreditGroup] = Field(default_factory=list)
    resources: list[CreatorCreditItem] = Field(default_factory=list)


class CreatorCreate(StrictApiModel):
    name: str = Field(min_length=1, max_length=300)
    kind: CreatorKind = "person"
    sort_name: str | None = Field(default=None, max_length=300)
    mbid: str | None = Field(default=None, max_length=64)
    bio: str = Field(default="", max_length=4000)
    avatar_url: str = Field(default="", max_length=1000)
    links: list[str] = Field(default_factory=list, max_length=20)
    source: str = Field(default="manual", max_length=60)


class CreatorUpdate(StrictApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=300)
    kind: CreatorKind | None = None
    sort_name: str | None = Field(default=None, max_length=300)
    mbid: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=4000)
    avatar_url: str | None = Field(default=None, max_length=1000)
    links: list[str] | None = Field(default=None, max_length=20)


class CreatorMergeRequest(StrictApiModel):
    source_id: int = Field(ge=1)


class ResourceCreditInput(StrictApiModel):
    creator_id: int = Field(ge=1)
    role: str = Field(min_length=1, max_length=40)
    position: int = Field(default=0, ge=0)
    credit: str | None = Field(default=None, max_length=300)


class ResourceCreditsPut(StrictApiModel):
    credits: list[ResourceCreditInput] = Field(default_factory=list)


class ResourceCreditOut(ApiModel):
    creator_id: int
    creator_name: str
    role: str
    position: int = 0
    credit: str | None = None
    source: str = "manual"


class ResourceCreditsOut(ApiModel):
    resource_id: int
    author: str | None = None
    credits: list[ResourceCreditOut] = Field(default_factory=list)


class CreditRoleOut(ApiModel):
    key: str
    label: str
    group: str


class CreditRoleGroupOut(ApiModel):
    key: str
    label: str
    roles: list[str] = Field(default_factory=list)


class TypeCreditCapabilityOut(ApiModel):
    type: str
    label: str
    credit_groups: list[str] = Field(default_factory=list)
    default_credit_role: str | None = None
    roles: list[str] = Field(default_factory=list)


class CreatorCapabilitiesOut(ApiModel):
    groups: list[CreditRoleGroupOut] = Field(default_factory=list)
    roles: list[CreditRoleOut] = Field(default_factory=list)
    types: list[TypeCreditCapabilityOut] = Field(default_factory=list)
