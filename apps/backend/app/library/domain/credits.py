"""署名角色注册表（编译期常量，不是表）。

- 组：authorship / music / performing
- 每条署名（resource_credits.role）必须来自这里；类型能力在 type_profile 中声明
  自己支持哪些角色组，新类型只加声明即可。
- 旧 `resources.author` 对应各类型声明的 default_credit_role：audio 的旧值是
  `album_artist or artist`，其他有创作组的类型是 `author`。
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CreditRoleGroup:
    key: str
    label: str


@dataclass(frozen=True)
class CreditRole:
    key: str
    label: str
    group: str


ROLE_GROUPS: tuple[CreditRoleGroup, ...] = (
    CreditRoleGroup("authorship", "创作"),
    CreditRoleGroup("music", "音乐"),
    CreditRoleGroup("performing", "表演"),
)

CREDIT_ROLES: tuple[CreditRole, ...] = (
    CreditRole("author", "作者", "authorship"),
    CreditRole("translator", "译者", "authorship"),
    CreditRole("illustrator", "插画", "authorship"),
    CreditRole("editor", "编辑", "authorship"),
    CreditRole("director", "导演", "authorship"),
    CreditRole("artist", "艺术家", "music"),
    CreditRole("album_artist", "专辑艺术家", "music"),
    CreditRole("composer", "作曲", "music"),
    CreditRole("lyricist", "作词", "music"),
    CreditRole("arranger", "编曲", "music"),
    CreditRole("performer", "扮演者", "performing"),
    CreditRole("voice_actor", "配音", "performing"),
)

ROLE_BY_KEY: dict[str, CreditRole] = {role.key: role for role in CREDIT_ROLES}
GROUP_KEYS: tuple[str, ...] = tuple(group.key for group in ROLE_GROUPS)
GROUP_BY_KEY: dict[str, CreditRoleGroup] = {group.key: group for group in ROLE_GROUPS}
GROUP_ROLES: dict[str, tuple[str, ...]] = {
    group.key: tuple(role.key for role in CREDIT_ROLES if role.group == group.key)
    for group in ROLE_GROUPS
}

# 旧音频标签里同一字段用分号并列多个艺人（如 "A;B"）。只拆没有 MBID 的本地名。
_CREDIT_NAME_SPLIT = re.compile(r"[;；]")


def is_known_role(role: str) -> bool:
    return role in ROLE_BY_KEY


def is_known_group(group: str) -> bool:
    return group in GROUP_BY_KEY


def group_of_role(role: str) -> str | None:
    item = ROLE_BY_KEY.get(role)
    return None if item is None else item.group


def roles_in_group(group: str) -> tuple[str, ...]:
    return GROUP_ROLES.get(group, ())


def split_credit_names(raw: str | None) -> list[str]:
    """把 `A;B；C` 拆成去重后的姓名列表；无分号时原样返回单个名字。"""

    text = (raw or "").strip()
    if not text:
        return []
    if not _CREDIT_NAME_SPLIT.search(text):
        return [text]
    out: list[str] = []
    seen: set[str] = set()
    for part in _CREDIT_NAME_SPLIT.split(text):
        name = part.strip()
        if not name:
            continue
        folded = name.casefold()
        if folded in seen:
            continue
        seen.add(folded)
        out.append(name)
    return out or [text]
