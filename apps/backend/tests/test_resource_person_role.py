"""资源-人物关联的角色字段（AV 女优/监督/厂牌）。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.persons import person_credits
from app.library.api.resource_persons import PersonRoleUpdate, set_person_role
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import PersonRepository, ResourceRepository
from app.shared.db.migrations import migrate


class ResourcePersonRoleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _linked(self, session) -> tuple[int, int]:
        resources = ResourceRepository(session)
        resource = await resources.create(
            Resource(type=ResourceType.AV, title="AV-1", status=ResourceStatus.ACTIVE)
        )
        await resources.add_file(
            resource.id,
            path=str(self.root / "a.mp4"),
            sha256="a" * 64,
            size=3,
            format_="mp4",
            role="primary",
        )
        persons = PersonRepository(session)
        person = await persons.create("女优A", None, None, [])
        await persons.add_resources([resource.id], [person.id])
        return int(resource.id), int(person.id)

    async def test_sets_and_clears_role(self) -> None:
        async with self.factory() as session:
            rid, pid = await self._linked(session)
            result = await set_person_role(rid, pid, PersonRoleUpdate(role="女优"), session)
            self.assertEqual(result, {"personId": pid, "role": "女优", "character": None})
        async with self.factory() as session:
            detail = await ResourceRepository(session).get(rid)
            self.assertEqual([(p.id, p.role) for p in detail.persons], [(pid, "女优")])
        async with self.factory() as session:
            await set_person_role(rid, pid, PersonRoleUpdate(role="  "), session)
        async with self.factory() as session:
            detail = await ResourceRepository(session).get(rid)
            self.assertIsNone(detail.persons[0].role)

    async def test_keeps_role_when_only_character_changes(self) -> None:
        async with self.factory() as session:
            rid, pid = await self._linked(session)
            await set_person_role(rid, pid, PersonRoleUpdate(role="女优"), session)
            result = await set_person_role(
                rid, pid, PersonRoleUpdate(character=" 美香子 "), session
            )
            self.assertEqual(result, {"personId": pid, "role": "女优", "character": "美香子"})
        async with self.factory() as session:
            credits = await person_credits(pid, session)
            self.assertEqual(credits["groups"][0]["items"][0]["character"], "美香子")
        async with self.factory() as session:
            await set_person_role(rid, pid, PersonRoleUpdate(character=""), session)
        async with self.factory() as session:
            detail = await ResourceRepository(session).get(rid)
            self.assertEqual(detail.persons[0].role, "女优")
            self.assertIsNone(detail.persons[0].character)

    async def test_character_survives_person_list_update(self) -> None:
        async with self.factory() as session:
            rid, pid = await self._linked(session)
            await set_person_role(rid, pid, PersonRoleUpdate(character="美香子"), session)
            await PersonRepository(session).set_resources(rid, [pid])
        async with self.factory() as session:
            detail = await ResourceRepository(session).get(rid)
            self.assertEqual(detail.persons[0].character, "美香子")

    async def test_rejects_unlinked_person(self) -> None:
        async with self.factory() as session:
            rid, _ = await self._linked(session)
            with self.assertRaises(Exception) as missing:
                await set_person_role(rid, 999, PersonRoleUpdate(role="监督"), session)
        self.assertEqual(getattr(missing.exception, "status_code", None), 404)
