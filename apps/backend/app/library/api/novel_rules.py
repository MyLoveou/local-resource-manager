"""小说清理规则：可配置替换、预览与命中统计。"""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.novels import NovelChapter
from app.library.api.novel_common import editable_novel, now_iso
from app.shared.db.db import get_session
from app.shared.models import ApiModel

router = APIRouter(tags=['library'])

DEFAULT_RULES = (
    ('下载站页眉', r'^本书下载自.*$', ''),
    ('备用地址', r'^备用地址[：:].*$', ''),
    ('合作导航', r'^合作导航资源网站.*$', ''),
    ('搜书吧域名', r'(?i)^.*(soushu\d*\.com|daohangux\.com).*$', ''),
    ('公众号引流', r'^.*(公众号|微信搜索|QQ群)[：: ].*$', ''),
)


class NovelRuleIn(ApiModel):
    name: str = Field(min_length=1, max_length=80)
    pattern: str = Field(min_length=1, max_length=2000)
    replacement: str = ''
    enabled: bool = True


class NovelRulePatch(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    pattern: str | None = Field(default=None, min_length=1, max_length=2000)
    replacement: str | None = None
    enabled: bool | None = None


class NovelRuleOut(NovelRuleIn):
    id: int
    builtin: bool


class NovelRuleHitOut(ApiModel):
    rule_id: int | None = None
    name: str
    matches: int


class NovelPreviewChapter(ApiModel):
    index: int
    title: str
    content: str


class NovelPreviewOut(ApiModel):
    chapters: list[NovelPreviewChapter]
    hits: list[NovelRuleHitOut]


def compile_rule(pattern: str) -> re.Pattern[str]:
    try:
        return re.compile(pattern, re.MULTILINE)
    except re.error as exc:
        raise HTTPException(422, f'正则表达式无效：{exc}') from exc


def apply_rules(
    chapters: list[NovelChapter], rules: list[dict[str, object]]
) -> tuple[list[NovelChapter], dict[int, int], list[NovelRuleHitOut]]:
    cleaned = [NovelChapter(title=item.title, content=item.content) for item in chapters]
    hits: dict[int, int] = {}
    preview: list[NovelRuleHitOut] = []
    for rule in rules:
        if not rule['enabled']:
            continue
        pattern = compile_rule(str(rule['pattern']))
        replacement = str(rule['replacement'])
        total = 0
        for chapter in cleaned:
            chapter.title, title_hits = pattern.subn(replacement, chapter.title)
            chapter.content, content_hits = pattern.subn(replacement, chapter.content)
            total += title_hits + content_hits
        if total:
            rule_id = rule.get('id')
            if isinstance(rule_id, int):
                hits[rule_id] = total
            preview.append(
                NovelRuleHitOut(
                    rule_id=rule_id if isinstance(rule_id, int) else None,
                    name=str(rule['name']),
                    matches=total,
                )
            )
    return cleaned, hits, preview


async def load_rules(session: AsyncSession, enabled_only: bool = True) -> list[dict[str, object]]:
    where = 'WHERE enabled = 1' if enabled_only else ''
    rows = (
        await session.execute(
            text(
                'SELECT id, name, pattern, replacement, enabled, builtin '
                f'FROM novel_rules {where} ORDER BY id'
            )
        )
    ).all()
    return [
        {
            'id': int(row.id),
            'name': row.name,
            'pattern': row.pattern,
            'replacement': row.replacement,
            'enabled': bool(row.enabled),
            'builtin': bool(row.builtin),
        }
        for row in rows
    ]


async def rule_by_id(rule_id: int, session: AsyncSession) -> dict[str, object]:
    rules = await load_rules(session, enabled_only=False)
    for rule in rules:
        if rule['id'] == rule_id:
            return rule
    raise HTTPException(404, '清理规则不存在')


async def record_hits(rid: int, hits: dict[int, int], session: AsyncSession) -> None:
    if not hits:
        return
    when = now_iso()
    for rule_id, matches in hits.items():
        await session.execute(
            text(
                'INSERT INTO novel_rule_hits(resource_id,rule_id,matches,last_applied_at) '
                'VALUES (:rid,:rule,:matches,:when) '
                'ON CONFLICT(resource_id,rule_id) DO UPDATE SET '
                'matches=excluded.matches,last_applied_at=excluded.last_applied_at'
            ),
            {'rid': rid, 'rule': rule_id, 'matches': matches, 'when': when},
        )
    await session.commit()


@router.get('/novel-rules')
async def list_rules(session: AsyncSession = Depends(get_session)) -> list[NovelRuleOut]:
    return [NovelRuleOut(**rule) for rule in await load_rules(session, enabled_only=False)]


@router.post('/novel-rules')
async def create_rule(
    body: NovelRuleIn, session: AsyncSession = Depends(get_session)
) -> NovelRuleOut:
    compile_rule(body.pattern)
    when = now_iso()
    result = await session.execute(
        text(
            'INSERT INTO novel_rules(name,pattern,replacement,enabled,builtin,created_at,updated_at) '
            'VALUES (:name,:pattern,:replacement,:enabled,0,:created,:updated)'
        ),
        {
            'name': body.name,
            'pattern': body.pattern,
            'replacement': body.replacement,
            'enabled': int(body.enabled),
            'created': when,
            'updated': when,
        },
    )
    await session.commit()
    return NovelRuleOut(
        id=int(result.lastrowid or 0),
        name=body.name,
        pattern=body.pattern,
        replacement=body.replacement,
        enabled=body.enabled,
        builtin=False,
    )


@router.patch('/novel-rules/{rule_id}')
async def update_rule(
    rule_id: int,
    body: NovelRulePatch,
    session: AsyncSession = Depends(get_session),
) -> NovelRuleOut:
    rule = await rule_by_id(rule_id, session)
    updates: dict[str, object] = {}
    for field in ('name', 'pattern', 'replacement', 'enabled'):
        value = getattr(body, field)
        if value is not None:
            updates[field] = int(value) if field == 'enabled' else value
    if 'pattern' in updates:
        compile_rule(str(updates['pattern']))
    if not updates:
        return NovelRuleOut(**rule)
    assignments = ', '.join(f'{key}=:{key}' for key in updates)
    await session.execute(
        text(f'UPDATE novel_rules SET {assignments}, updated_at=:updated WHERE id=:id'),
        {**updates, 'updated': now_iso(), 'id': rule_id},
    )
    await session.commit()
    return NovelRuleOut(**await rule_by_id(rule_id, session))


@router.delete('/novel-rules/{rule_id}')
async def delete_rule(
    rule_id: int, session: AsyncSession = Depends(get_session)
) -> dict[str, bool]:
    rule = await rule_by_id(rule_id, session)
    if rule['builtin']:
        raise HTTPException(409, '内置规则不能删除，只能停用')
    await session.execute(text('DELETE FROM novel_rules WHERE id = :id'), {'id': rule_id})
    await session.commit()
    return {'ok': True}


@router.post('/resources/{rid}/novel/preview-rules')
async def preview_rules(
    rid: int,
    body: NovelRuleIn | None = None,
    session: AsyncSession = Depends(get_session),
) -> NovelPreviewOut:
    book, _ = await editable_novel(rid, session)
    if body is None:
        rules = await load_rules(session)
    else:
        compile_rule(body.pattern)
        rules = [
            {
                'id': None,
                'name': body.name,
                'pattern': body.pattern,
                'replacement': body.replacement,
                'enabled': body.enabled,
                'builtin': False,
            }
        ]
    cleaned, _, hits = apply_rules(book.chapters[:3], rules)
    chapters = [
        NovelPreviewChapter(index=index, title=chapter.title, content=chapter.content[:400])
        for index, chapter in enumerate(cleaned)
    ]
    return NovelPreviewOut(chapters=chapters, hits=hits)
