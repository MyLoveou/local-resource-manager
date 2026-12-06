"""刮削撤销：只回滚仍等于刮削后值的字段，手改过的字段跳过。

快照除标题/简介外还包含资源标签、封面文件引用（作品级 role=cover /
季级 cover_file_id）；季目标另含档案（catalog_json）。恢复时只改引用，
不删除任何旧文件或标签实体。
"""

from __future__ import annotations

import json

from sqlalchemy import text

from app.library.domain.media_types import FILE_ROLE_COVER, FILE_ROLE_COVER_PREVIOUS

_SEASON_COLUMNS = {"catalog": "catalog_json"}


def target(season):
    return ('resources', 'id=:rid') if season is None else (
        'seasons', 'resource_id=:rid AND season_number=:season'
    )


async def _cover_file_id(session, rid):
    """作品级封面：files 表里 role=cover 的最新一行。"""
    row = (
        await session.execute(
            text(
                "SELECT id FROM files WHERE resource_id=:rid AND role=:role "
                "ORDER BY id DESC LIMIT 1"
            ),
            {'rid': rid, 'role': FILE_ROLE_COVER},
        )
    ).first()
    return int(row[0]) if row else None


async def _tag_names(session, rid):
    rows = (
        await session.execute(
            text(
                "SELECT t.name FROM tags t JOIN resource_tags rt ON rt.tag_id=t.id "
                "WHERE rt.resource_id=:rid ORDER BY t.name"
            ),
            {'rid': rid},
        )
    ).scalars().all()
    return [str(name) for name in rows]


async def snapshot(session, rid, season):
    """记录 apply 前需要撤销的字段值。"""
    if season is None:
        row = (
            await session.execute(
                text(
                    "SELECT title,synopsis,json_extract(extra,'$.coverOrigin') AS cover_origin "
                    "FROM resources WHERE id=:rid"
                ),
                {'rid': rid},
            )
        ).mappings().first()
        if row is None:
            return {}
        data = dict(row)
        data['cover_file_id'] = await _cover_file_id(session, rid)
        data['tags'] = await _tag_names(session, rid)
        return data
    row = (
        await session.execute(
            text(
                "SELECT title,synopsis,catalog_json,cover_file_id FROM seasons "
                "WHERE resource_id=:rid AND season_number=:season"
            ),
            {'rid': rid, 'season': season},
        )
    ).mappings().first()
    if row is None:
        return {}
    data = dict(row)
    data['catalog'] = data.pop('catalog_json')
    return data


async def remember(session, rid, season, before):
    """只把真正变化的字段写进撤销表；同一目标只保留最近一次。"""
    after = await snapshot(session, rid, season)
    delta = {key: value for key, value in before.items() if key in after and after[key] != value}
    if not delta:
        return
    await session.execute(
        text(
            "INSERT INTO scrape_text_undo VALUES (:rid,:s,:b,:a) "
            "ON CONFLICT(resource_id,target_season) DO UPDATE SET "
            "before_json=excluded.before_json,after_json=excluded.after_json"
        ),
        {
            'rid': rid,
            's': -1 if season is None else season,
            'b': json.dumps(delta),
            'a': json.dumps({key: after[key] for key in delta}),
        },
    )


async def undo(session, rid, season):
    """撤销最近一次刮削；返回 {restored:[], skipped:[]}（字段名清单）。"""
    params = {'rid': rid, 's': -1 if season is None else season, 'season': season}
    row = (
        await session.execute(
            text(
                "DELETE FROM scrape_text_undo WHERE resource_id=:rid AND target_season=:s "
                "RETURNING before_json,after_json"
            ),
            params,
        )
    ).first()
    result: dict[str, list[str]] = {'restored': [], 'skipped': []}
    if row:
        before, after = map(json.loads, row)
        if season is None:
            await _undo_resource(session, rid, before, after, result)
        else:
            await _undo_season(session, rid, season, before, after, result)
    await session.commit()
    return result


async def _restore_column(session, table, where, params, column, name, before, after, result):
    """仅当当前值仍是刮削后值时才写回旧值。"""
    changed = await session.execute(
        text(f'UPDATE {table} SET {column}=:old WHERE {where} AND {column} IS :new'),
        {**params, 'old': before, 'new': after},
    )
    if changed.rowcount:
        result['restored'].append(name)
    else:
        result['skipped'].append(name)


async def _undo_resource(session, rid, before, after, result):
    params = {'rid': rid}
    for name in ('title', 'synopsis'):
        if name in before:
            await _restore_column(
                session, 'resources', 'id=:rid', params, name, name,
                before[name], after[name], result,
            )
    if 'tags' in before:
        await _undo_tags(session, rid, before['tags'], after.get('tags') or [], result)
    if 'cover_file_id' in before:
        await _undo_cover(session, rid, before, after, result)


async def _undo_tags(session, rid, old_names, new_names, result):
    """标签整体仍是刮削结果才回滚；只动本资源的标签关联，不删标签词条。"""
    current = await _tag_names(session, rid)
    if sorted(current) != sorted(new_names):
        result['skipped'].append('tags')
        return
    await session.execute(text('DELETE FROM resource_tags WHERE resource_id=:rid'), {'rid': rid})
    for name in old_names:
        await session.execute(
            text(
                'INSERT OR IGNORE INTO resource_tags(resource_id,tag_id) '
                'SELECT :rid,id FROM tags WHERE name=:name'
            ),
            {'rid': rid, 'name': name},
        )
    result['restored'].append('tags')


async def _undo_cover(session, rid, before, after, result):
    """当前封面仍是刮削写入的那张时，把引用换回旧文件；文件本身不删。"""
    current = await _cover_file_id(session, rid)
    if current != after.get('cover_file_id'):
        result['skipped'].append('cover_file_id')
        return
    if current is not None:
        await session.execute(
            text('UPDATE files SET role=:prev WHERE id=:id'),
            {'prev': FILE_ROLE_COVER_PREVIOUS, 'id': current},
        )
    old_id = before.get('cover_file_id')
    if old_id is not None:
        await session.execute(
            text('UPDATE files SET role=:cover WHERE id=:id'),
            {'cover': FILE_ROLE_COVER, 'id': old_id},
        )
        cover_path = f'/library/resources/{rid}/files/{old_id}/content'
    else:
        cover_path = None
    await session.execute(
        text('UPDATE resources SET cover_path=:path WHERE id=:rid'),
        {'path': cover_path, 'rid': rid},
    )
    origin = before.get('cover_origin')
    if origin:
        await session.execute(
            text(
                "UPDATE resources SET extra=json_set(COALESCE(extra,'{}'),"
                "'$.coverOrigin',:origin) WHERE id=:rid"
            ),
            {'origin': origin, 'rid': rid},
        )
    else:
        await session.execute(
            text(
                "UPDATE resources SET extra=json_remove(COALESCE(extra,'{}'),"
                "'$.coverOrigin') WHERE id=:rid"
            ),
            {'rid': rid},
        )
    result['restored'].append('cover_file_id')


async def _undo_season(session, rid, season, before, after, result):
    params = {'rid': rid, 'season': season}
    for name in ('title', 'synopsis', 'catalog'):
        if name in before:
            await _restore_column(
                session, 'seasons', 'resource_id=:rid AND season_number=:season', params,
                _SEASON_COLUMNS.get(name, name), name, before[name], after[name], result,
            )
    if 'cover_file_id' in before:
        current = (
            await session.execute(
                text(
                    'SELECT cover_file_id FROM seasons '
                    'WHERE resource_id=:rid AND season_number=:season'
                ),
                params,
            )
        ).first()
        if current is None or current[0] != after.get('cover_file_id'):
            result['skipped'].append('cover_file_id')
            return
        changed = await session.execute(
            text(
                'UPDATE seasons SET cover_file_id=:old WHERE resource_id=:rid '
                'AND season_number=:season AND cover_file_id IS :new'
            ),
            {**params, 'old': before['cover_file_id'], 'new': after['cover_file_id']},
        )
        if changed.rowcount:
            result['restored'].append('cover_file_id')
        else:
            result['skipped'].append('cover_file_id')
