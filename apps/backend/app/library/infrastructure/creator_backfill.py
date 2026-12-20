"""旧实体 → creators / resource_credits 的幂等回填（同步 sqlite3）。

在迁移 0086 之后执行一次，并在启动时再跑一遍（补齐老库/旧测试直接写入的行）。
每个旧来源对象有 creator_backfill_marks 标记：用户删掉/改名后的署名不会被重启复活。
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from app.library.domain.credits import split_credit_names
from app.library.domain.type_profile import default_credit_role
from app.library.infrastructure.creator_store import SOURCE_AUDIO, SOURCE_AUTHOR, SOURCE_PERSON

_AUTHORITY_ROLES = ("author",)
_AUDIO_AUTHOR_ROLES = ("artist", "album_artist")


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _rows(cursor: sqlite3.Cursor) -> list[dict]:
    names = [item[0] for item in cursor.description or ()]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def _marked(conn: sqlite3.Connection, scope: str, key: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM creator_backfill_marks WHERE scope=? AND key=?",
            (scope, str(key)),
        ).fetchone()
        is not None
    )


def _mark(conn: sqlite3.Connection, scope: str, key: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO creator_backfill_marks (scope, key) VALUES (?, ?)",
        (scope, str(key)),
    )


def _insert_creator(
    conn: sqlite3.Connection,
    *,
    name: str,
    source: str,
    kind: str = "person",
    mbid: str | None = None,
    sort_name: str | None = None,
    bio: str = "",
    avatar_url: str = "",
    links: str = "[]",
    updated_at: str | None = None,
) -> int:
    now = updated_at or _now()
    cur = conn.execute(
        "INSERT INTO creators "
        "(kind,name,sort_name,mbid,bio,avatar_url,links,source,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            kind,
            name,
            sort_name,
            mbid,
            bio or "",
            avatar_url or "",
            links or "[]",
            source,
            now,
            now,
        ),
    )
    return int(cur.lastrowid)


def _author_creator(conn: sqlite3.Connection, name: str) -> int:
    rows = conn.execute(
        "SELECT id FROM creators WHERE name=? AND source=? ORDER BY id LIMIT 2",
        (name, SOURCE_AUTHOR),
    ).fetchall()
    if len(rows) == 1:
        return int(rows[0][0])
    return _insert_creator(conn, name=name, source=SOURCE_AUTHOR)


def _creator_by_mbid(conn: sqlite3.Connection, mbid: str | None) -> int | None:
    clean = (mbid or "").strip().casefold()
    if not clean:
        return None
    row = conn.execute(
        "SELECT id FROM creators WHERE lower(mbid)=? ORDER BY id LIMIT 1", (clean,)
    ).fetchone()
    return None if row is None else int(row[0])


def _ensure_audio_creator(conn: sqlite3.Connection, artist_id: int) -> int:
    row = conn.execute(
        "SELECT id,name,sort_name,mbid,creator_id FROM audio_artists WHERE id=?",
        (artist_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"audio artist missing: {artist_id}")
    artist = {"id": int(row[0]), "name": row[1], "sort_name": row[2], "mbid": row[3]}
    if row[4] is not None:
        exists = conn.execute(
            "SELECT 1 FROM creators WHERE id=?", (int(row[4]),)
        ).fetchone()
        if exists is not None:
            _mark(conn, "audio_artist_creator", str(artist_id))
            return int(row[4])
    creator_id = _creator_by_mbid(conn, artist["mbid"])
    if creator_id is None:
        creator_id = _insert_creator(
            conn,
            name=artist["name"],
            sort_name=artist["sort_name"],
            mbid=(artist["mbid"] or "").strip().casefold() or None,
            source=SOURCE_AUDIO,
        )
    conn.execute(
        "UPDATE audio_artists SET creator_id=? WHERE id=?", (creator_id, artist_id)
    )
    _mark(conn, "audio_artist_creator", str(artist_id))
    return creator_id


def _local_audio_artist(conn: sqlite3.Connection, name: str) -> tuple[int, int]:
    """按无 MBID 同名复用本地 audio artist，并返回 (artist_id, creator_id)。"""

    clean = name.strip()
    row = conn.execute(
        "SELECT id FROM audio_artists WHERE mbid IS NULL AND lower(name)=lower(?) "
        "ORDER BY id LIMIT 1",
        (clean,),
    ).fetchone()
    if row is not None:
        artist_id = int(row[0])
        return artist_id, _ensure_audio_creator(conn, artist_id)
    creator_id = _insert_creator(conn, name=clean, source=SOURCE_AUDIO)
    cur = conn.execute(
        "INSERT INTO audio_artists (name, creator_id, created_at, updated_at) "
        "VALUES (?,?,datetime('now'),datetime('now'))",
        (clean, creator_id),
    )
    artist_id = int(cur.lastrowid)
    _mark(conn, "audio_artist_creator", str(artist_id))
    return artist_id, creator_id


def _person_creator(conn: sqlite3.Connection, person_id: int) -> int | None:
    row = conn.execute(
        "SELECT id,name,description,creator_id FROM persons WHERE id=?", (person_id,)
    ).fetchone()
    if row is None:
        return None
    if row[3] is not None:
        exists = conn.execute(
            "SELECT 1 FROM creators WHERE id=?", (int(row[3]),)
        ).fetchone()
        if exists is not None:
            _mark(conn, "person_creator", str(person_id))
            return int(row[3])
    creator_id = _insert_creator(
        conn, name=row[1], bio=row[2] or "", source=SOURCE_PERSON
    )
    conn.execute("UPDATE persons SET creator_id=? WHERE id=?", (creator_id, person_id))
    _mark(conn, "person_creator", str(person_id))
    return creator_id


def _insert_credit(
    conn: sqlite3.Connection,
    *,
    resource_id: int,
    creator_id: int,
    role: str,
    position: int = 0,
    credit: str | None = None,
    source: str,
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO resource_credits "
        "(resource_id, creator_id, role, position, credit, source) "
        "VALUES (?,?,?,?,?,?)",
        (resource_id, creator_id, role, position, credit, source),
    )


def _has_named_credit(
    conn: sqlite3.Connection,
    resource_id: int,
    name: str,
    roles: tuple[str, ...],
) -> bool:
    placeholders = ",".join("?" for _ in roles)
    row = conn.execute(
        "SELECT 1 FROM resource_credits rc JOIN creators c ON c.id=rc.creator_id "
        f"WHERE rc.resource_id=? AND c.name=? AND rc.role IN ({placeholders}) LIMIT 1",
        (resource_id, name, *roles),
    ).fetchone()
    return row is not None


def _split_merged_audio_artists(conn: sqlite3.Connection) -> None:
    rows = _rows(
        conn.execute(
            "SELECT id,name FROM audio_artists "
            "WHERE mbid IS NULL AND creator_id IS NULL"
        )
    )
    for row in rows:
        parts = split_credit_names(row["name"])
        if len(parts) < 2:
            continue
        old_id = int(row["id"])
        album_links = _rows(
            conn.execute(
                "SELECT album_id, position, credit FROM audio_album_artists "
                "WHERE artist_id=?",
                (old_id,),
            )
        )
        track_links = _rows(
            conn.execute(
                "SELECT resource_id, position, credit FROM audio_track_artists "
                "WHERE artist_id=?",
                (old_id,),
            )
        )
        targets = [_local_audio_artist(conn, part)[0] for part in parts]
        for link in album_links:
            for artist_id, part in zip(targets, parts):
                conn.execute(
                    "INSERT OR IGNORE INTO audio_album_artists "
                    "(album_id, artist_id, position, credit) VALUES (?,?,?,?)",
                    (int(link["album_id"]), artist_id, int(link["position"] or 0), part),
                )
        for link in track_links:
            for artist_id, part in zip(targets, parts):
                conn.execute(
                    "INSERT OR IGNORE INTO audio_track_artists "
                    "(resource_id, artist_id, position, credit) VALUES (?,?,?,?)",
                    (int(link["resource_id"]), artist_id, int(link["position"] or 0), part),
                )
        conn.execute("DELETE FROM audio_album_artists WHERE artist_id=?", (old_id,))
        conn.execute("DELETE FROM audio_track_artists WHERE artist_id=?", (old_id,))
        conn.execute("DELETE FROM audio_artists WHERE id=?", (old_id,))


def _backfill_audio_credits(conn: sqlite3.Connection) -> None:
    artists = _rows(
        conn.execute("SELECT id FROM audio_artists WHERE creator_id IS NULL")
    )
    for artist in artists:
        _ensure_audio_creator(conn, int(artist["id"]))
    # 给已有 creator 但缺 mark 的行补标记，防止删除 creator 后又被启动回填复活。
    for artist in _rows(conn.execute("SELECT id FROM audio_artists")):
        _mark(conn, "audio_artist_creator", str(artist["id"]))

    track_links = _rows(
        conn.execute(
            "SELECT resource_id, artist_id, position, credit FROM audio_track_artists "
            "ORDER BY resource_id, position, artist_id"
        )
    )
    for link in track_links:
        key = f"{link['resource_id']}:{link['artist_id']}"
        if _marked(conn, "audio_track_credit", key):
            continue
        creator_id = _ensure_audio_creator(conn, int(link["artist_id"]))
        artist = conn.execute(
            "SELECT name FROM audio_artists WHERE id=?", (int(link["artist_id"]),)
        ).fetchone()
        _insert_credit(
            conn,
            resource_id=int(link["resource_id"]),
            creator_id=creator_id,
            role="artist",
            position=int(link["position"] or 0),
            credit=link["credit"] or (artist[0] if artist else None),
            source="audio_relation",
        )
        _mark(conn, "audio_track_credit", key)

    album_links = _rows(
        conn.execute(
            "SELECT album_id, artist_id, position, credit FROM audio_album_artists "
            "ORDER BY album_id, position, artist_id"
        )
    )
    for link in album_links:
        key = f"{link['album_id']}:{link['artist_id']}"
        if _marked(conn, "audio_album_credit", key):
            continue
        creator_id = _ensure_audio_creator(conn, int(link["artist_id"]))
        artist = conn.execute(
            "SELECT name FROM audio_artists WHERE id=?", (int(link["artist_id"]),)
        ).fetchone()
        resources = conn.execute(
            "SELECT resource_id FROM audio_tracks WHERE album_id=?",
            (int(link["album_id"]),),
        ).fetchall()
        for (resource_id,) in resources:
            _insert_credit(
                conn,
                resource_id=int(resource_id),
                creator_id=creator_id,
                role="album_artist",
                position=int(link["position"] or 0),
                credit=link["credit"] or (artist[0] if artist else None),
                source="audio_relation",
            )
        _mark(conn, "audio_album_credit", key)


def _backfill_persons(conn: sqlite3.Connection) -> None:
    for person in _rows(conn.execute("SELECT id FROM persons")):
        _person_creator(conn, int(person["id"]))
    links = _rows(
        conn.execute(
            "SELECT resource_id, person_id FROM resource_persons "
            "ORDER BY resource_id, person_id"
        )
    )
    for link in links:
        key = f"{link['resource_id']}:{link['person_id']}"
        if _marked(conn, "resource_person_credit", key):
            continue
        creator_id = _person_creator(conn, int(link["person_id"]))
        if creator_id is not None:
            person = conn.execute(
                "SELECT name FROM persons WHERE id=?", (int(link["person_id"]),)
            ).fetchone()
            _insert_credit(
                conn,
                resource_id=int(link["resource_id"]),
                creator_id=creator_id,
                role="performer",
                credit=person[0] if person else None,
                source="person",
            )
        _mark(conn, "resource_person_credit", key)


def _backfill_resource_authors(conn: sqlite3.Connection) -> None:
    resources = _rows(
        conn.execute(
            "SELECT id, type, author FROM resources "
            "WHERE author IS NOT NULL AND trim(author) <> '' ORDER BY id"
        )
    )
    for resource in resources:
        resource_id = int(resource["id"])
        raw = str(resource["author"]).strip()
        key = f"{resource_id}:{raw}"
        if _marked(conn, "resource_author_credit", key):
            continue
        role = default_credit_role(resource["type"])
        if role is None:
            _mark(conn, "resource_author_credit", key)
            continue
        is_audio = resource["type"] == "audio"
        names = split_credit_names(raw) if is_audio else [raw]
        roles = _AUDIO_AUTHOR_ROLES if is_audio else _AUTHORITY_ROLES
        for position, name in enumerate(names):
            if _has_named_credit(conn, resource_id, name, roles):
                continue
            if is_audio:
                _, creator_id = _local_audio_artist(conn, name)
            else:
                creator_id = _author_creator(conn, name)
            _insert_credit(
                conn,
                resource_id=resource_id,
                creator_id=creator_id,
                role=role,
                position=position,
                credit=name,
                source="legacy_author",
            )
        _mark(conn, "resource_author_credit", key)


def _merge_profile_fields(
    conn: sqlite3.Connection,
    creator_id: int,
    row: dict,
    *,
    override_bio: bool = False,
) -> None:
    creator = conn.execute(
        "SELECT bio,avatar_url,links FROM creators WHERE id=?", (creator_id,)
    ).fetchone()
    if creator is None:
        return
    bio = creator[0] or ""
    avatar = creator[1] or ""
    links_raw = creator[2] or "[]"
    changed = False
    if row.get("bio") and (not bio or override_bio):
        bio = row["bio"]
        changed = True
    if not avatar and row.get("avatar_url"):
        avatar = row["avatar_url"]
        changed = True
    if links_raw in ("", "[]") and row.get("links"):
        try:
            parsed = json.loads(row["links"])
        except (TypeError, ValueError):
            parsed = []
        if isinstance(parsed, list) and parsed:
            links_raw = json.dumps(parsed, ensure_ascii=False)
            changed = True
    if changed:
        conn.execute(
            "UPDATE creators SET bio=?, avatar_url=?, links=?, updated_at=? WHERE id=?",
            (bio, avatar, links_raw, row.get("updated_at") or _now(), creator_id),
        )


def _backfill_profiles(conn: sqlite3.Connection) -> None:
    for row in _rows(
        conn.execute("SELECT name,bio,avatar_url,links,updated_at FROM author_profiles")
    ):
        name = (row.get("name") or "").strip()
        if not name or _marked(conn, "author_profile", name):
            continue
        creator_id = _author_creator(conn, name)
        _merge_profile_fields(conn, creator_id, row)
        _mark(conn, "author_profile", name)
    for row in _rows(
        conn.execute(
            "SELECT person_id,bio,avatar_url,links,updated_at FROM person_profiles"
        )
    ):
        person_id = int(row["person_id"])
        key = str(person_id)
        if _marked(conn, "person_profile", key):
            continue
        creator_id = _person_creator(conn, person_id)
        if creator_id is not None:
            person = conn.execute(
                "SELECT description FROM persons WHERE id=?", (person_id,)
            ).fetchone()
            creator = conn.execute(
                "SELECT bio FROM creators WHERE id=?", (creator_id,)
            ).fetchone()
            description = (person[0] if person else None) or ""
            override = bool(creator and (creator[0] or "") == description)
            _merge_profile_fields(conn, creator_id, row, override_bio=override)
        _mark(conn, "person_profile", key)


def backfill_creator_credits(conn: sqlite3.Connection) -> int:
    """回填旧数据；幂等（由 marks 防止删除后复活）。返回新增署名数。"""

    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='creators'"
    ).fetchone()
    if exists is None:
        return 0
    before = conn.execute("SELECT count(*) FROM resource_credits").fetchone()[0]
    own_tx = not conn.in_transaction
    try:
        if own_tx:
            conn.execute("BEGIN IMMEDIATE")
        _split_merged_audio_artists(conn)
        _backfill_audio_credits(conn)
        _backfill_persons(conn)
        _backfill_resource_authors(conn)
        _backfill_profiles(conn)
        if own_tx:
            conn.commit()
    except Exception:
        if own_tx:
            conn.rollback()
        raise
    after = conn.execute("SELECT count(*) FROM resource_credits").fetchone()[0]
    return int(after) - int(before)


# 导入本模块即注册 0086 迁移后的幂等回填；app.main 顶层导入它。
from app.shared.db.migrations import register_post_migrate_hook  # noqa: E402

register_post_migrate_hook(86, backfill_creator_credits)
