"""Restore fields only while their values still match the scrape."""
import json
from sqlalchemy import text


def target(season):
    return ('resources','id=:rid') if season is None else ('seasons','resource_id=:rid AND season_number=:season')


async def snapshot(session, rid, season):
    table, where = target(season)
    row = (await session.execute(text(f'SELECT title,synopsis FROM {table} WHERE {where}'),
                                 {'rid':rid,'season':season})).mappings().first()
    return dict(row) if row else {}


async def remember(session, rid, season, before):
    after = await snapshot(session, rid, season)
    delta = {key:value for key,value in before.items() if key in after and after[key]!=value}
    if delta:
        await session.execute(text("""INSERT INTO scrape_text_undo VALUES (:rid,:s,:b,:a)
            ON CONFLICT(resource_id,target_season) DO UPDATE SET before_json=excluded.before_json,after_json=excluded.after_json"""),
            {'rid':rid,'s':-1 if season is None else season,'b':json.dumps(delta),'a':json.dumps({k:after[k] for k in delta})})


async def undo(session, rid, season):
    params = {'rid':rid,'s':-1 if season is None else season,'season':season}
    row = (await session.execute(text("""DELETE FROM scrape_text_undo WHERE resource_id=:rid AND target_season=:s
                                       RETURNING before_json,after_json"""), params)).first()
    restored = []
    if row:
        before, after = map(json.loads,row)
        table, where = target(season)
        for key in ('title','synopsis'):
            if key in before:
                changed = await session.execute(text(f'UPDATE {table} SET {key}=:old WHERE {where} AND {key} IS :new'),
                                                {**params,'old':before[key],'new':after[key]})
                if changed.rowcount:
                    restored.append(key)
    await session.commit()
    return {'restored':restored}
