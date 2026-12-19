"""设置：掩码、env 优先、备份。"""

from __future__ import annotations

import os
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.settings.application.errors import SettingsError
from app.settings.application.schemas import (
    NetworkSettingsPatch,
    ScrapeSettingsPatch,
    SettingsImport,
    SystemSettingPatch,
)
from app.settings.application.secrets import (
    bangumi_token,
    invalidate_secret_cache,
    mikan_base_url,
    tmdb_api_key,
)
from app.settings.application.service import (
    backup_database,
    backup_library,
    get_view,
    patch_network,
    patch_scrape,
    pathc_system_settings,
)
from app.settings.application.transfer import export_settings, import_settings
from app.settings.application.restore import apply_pending_restore, prepare_restore
from app.settings.application import restore as restore_module
from app.shared.db.migrations import migrate
from app.shared import config
from app.shared.runtime_paths import set_library_root


def _forge_uncompressed_size(archive: Path, member: str, size: int) -> None:
    """把 zip 本地头与中央目录里某成员的 file_size 改成伪造值（其余字节不动）。"""
    import struct

    raw = bytearray(archive.read_bytes())
    with zipfile.ZipFile(archive) as zipped:
        info = zipped.getinfo(member)
    struct.pack_into("<I", raw, info.header_offset + 22, size)
    name = member.encode("utf-8")
    offset = 0
    while True:
        offset = raw.find(b"PK\x01\x02", offset)
        assert offset != -1
        name_len = struct.unpack_from("<H", raw, offset + 28)[0]
        if bytes(raw[offset + 46:offset + 46 + name_len]) == name:
            struct.pack_into("<I", raw, offset + 24, size)
            break
        offset += 4
    archive.write_bytes(raw)


class SettingsTests(unittest.IsolatedAsyncioTestCase):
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
        invalidate_secret_cache()
        self._db_patch = patch.object(config.settings, "db_path", self.db_path)
        self._db_patch.start()
        self._env = patch.dict(
            os.environ,
            {
                "TMDB_API_KEY": "",
                "BANGUMI_ACCESS_TOKEN": "",
                "MIKAN_BASE_URL": "",
                "HTTP_PROXY": "",
                "HTTPS_PROXY": "",
                "http_proxy": "",
                "https_proxy": "",
            },
        )
        self._env.start()

    async def asyncTearDown(self) -> None:
        self._env.stop()
        self._db_patch.stop()
        set_library_root(None)
        invalidate_secret_cache()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_patch_masked_and_readable(self) -> None:
        async with self.factory() as session:
            view = await patch_scrape(
                session,
                ScrapeSettingsPatch(tmdb_api_key="secretkey9999"),
                self.db_path,
                "0.0.0",
            )
            dumped = view.model_dump_json()
            self.assertNotIn("secretkey9999", dumped)
            self.assertTrue(view.scrape.tmdb.configured)
            self.assertEqual(view.scrape.tmdb.hint, "••••9999")
        self.assertEqual(tmdb_api_key(), "secretkey9999")

    async def test_secret_is_encrypted_at_rest(self) -> None:
        async with self.factory() as session:
            await patch_scrape(
                session,
                ScrapeSettingsPatch(tmdb_api_key="plaintext-should-not-appear"),
                self.db_path,
                "0.0.0",
            )
        conn = sqlite3.connect(self.db_path)
        try:
            raw = conn.execute("SELECT value FROM settings WHERE key = 'scrape.tmdb'").fetchone()[0]
        finally:
            conn.close()
        self.assertNotIn("plaintext-should-not-appear", raw)
        self.assertTrue(json.loads(raw)["apiKey"].startswith("v1:"))
        invalidate_secret_cache()
        self.assertEqual(tmdb_api_key(), "plaintext-should-not-appear")

    async def test_default_export_omits_secrets(self) -> None:
        async with self.factory() as session:
            await patch_scrape(
                session,
                ScrapeSettingsPatch(
                    tmdb_api_key="exported-key-1234",
                    bangumi_access_token="bangumi-token-5678",
                ),
                self.db_path,
                "0.0.0",
            )
            exported = await export_settings(session, self.db_path, "0.0.0")
            self.assertEqual(exported.secrets, {})
            self.assertIsNone(exported.secrets_encrypted)
            dumped = exported.model_dump_json(by_alias=True)
            self.assertNotIn("exported-key-1234", dumped)
            self.assertNotIn("bangumi-token-5678", dumped)

    async def test_explicit_secret_export_requires_passphrase(self) -> None:
        async with self.factory() as session:
            await patch_scrape(
                session,
                ScrapeSettingsPatch(tmdb_api_key="exported-key-1234"),
                self.db_path,
                "0.0.0",
            )
            with self.assertRaises(SettingsError):
                await export_settings(
                    session, self.db_path, "0.0.0", include_secrets=True
                )
            with self.assertRaises(SettingsError):
                await export_settings(
                    session,
                    self.db_path,
                    "0.0.0",
                    include_secrets=True,
                    passphrase="short",
                )

    async def test_encrypted_export_import_roundtrip(self) -> None:
        passphrase = "correct horse battery"
        async with self.factory() as session:
            await patch_scrape(
                session,
                ScrapeSettingsPatch(
                    tmdb_api_key="exported-key-1234",
                    bangumi_access_token="bangumi-token-5678",
                ),
                self.db_path,
                "0.0.0",
            )
            exported = await export_settings(
                session,
                self.db_path,
                "0.0.0",
                include_secrets=True,
                passphrase=passphrase,
            )
            self.assertEqual(exported.secrets, {})
            self.assertIsNotNone(exported.secrets_encrypted)
            dumped = exported.model_dump_json(by_alias=True)
            self.assertNotIn("exported-key-1234", dumped)
            self.assertNotIn("bangumi-token-5678", dumped)
            self.assertNotIn(passphrase, dumped)
            payload = json.loads(dumped)
            self.assertIn("secretsEncrypted", payload)
            await patch_scrape(
                session,
                ScrapeSettingsPatch(tmdb_api_key="", bangumi_access_token=""),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(tmdb_api_key(), "")
            self.assertEqual(bangumi_token(), "")
            # 缺少口令 / 口令错误 → 400，且不产生任何写入
            with self.assertRaises(SettingsError):
                await import_settings(
                    session,
                    SettingsImport.model_validate(payload),
                    self.db_path,
                    "0.0.0",
                )
            with self.assertRaises(SettingsError):
                await import_settings(
                    session,
                    SettingsImport.model_validate(
                        {**payload, "passphrase": "wrong passphrase"}
                    ),
                    self.db_path,
                    "0.0.0",
                )
            self.assertEqual(tmdb_api_key(), "")
            self.assertEqual(bangumi_token(), "")
            # 带上口令后恢复凭证；导出文件里的 exportedAt 等字段须能被容忍
            await import_settings(
                session,
                SettingsImport.model_validate(
                    {**payload, "passphrase": passphrase}
                ),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(tmdb_api_key(), "exported-key-1234")
            self.assertEqual(bangumi_token(), "bangumi-token-5678")

    async def test_legacy_plaintext_import_still_works(self) -> None:
        async with self.factory() as session:
            await import_settings(
                session,
                SettingsImport(
                    version=1,
                    exported_at="2026-01-01T00:00:00+08:00",
                    secrets={"tmdb": "imported-key-5678"},
                ),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(tmdb_api_key(), "imported-key-5678")

    async def test_patch_rejects_private_mikan_base(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(SettingsError) as ctx:
                await patch_scrape(
                    session,
                    ScrapeSettingsPatch(mikan_base_url="http://127.0.0.1:8999"),
                    self.db_path,
                    "0.0.0",
                )
            self.assertIn("蜜柑地址不可用", str(ctx.exception))

    async def test_import_rejects_private_mikan_base(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(SettingsError):
                await import_settings(
                    session,
                    SettingsImport(version=1, secrets={"mikan": "http://192.168.1.10:8080"}),
                    self.db_path,
                    "0.0.0",
                )
            self.assertEqual(mikan_base_url(), "https://mikanani.kas.pub")

    async def test_network_roundtrip(self) -> None:
        async with self.factory() as session:
            view = await patch_network(
                session,
                NetworkSettingsPatch(
                    mode="manual", proxy_url="http://127.0.0.1:7890", no_proxy="localhost"
                ),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(view.network.mode, "manual")
            self.assertEqual(view.network.proxy_url, "http://127.0.0.1:7890")
            self.assertEqual(os.environ.get("HTTP_PROXY"), "http://127.0.0.1:7890")
            await patch_network(
                session,
                NetworkSettingsPatch(mode="off", proxy_url="", no_proxy=""),
                self.db_path,
                "0.0.0",
            )
            self.assertIsNone(os.environ.get("HTTP_PROXY"))

    async def test_network_rejects_invalid_proxy(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(SettingsError):
                await patch_network(
                    session,
                    NetworkSettingsPatch(mode="manual", proxy_url="not a url"),
                    self.db_path,
                    "0.0.0",
                )

    async def test_env_blocks_patch(self) -> None:
        os.environ["TMDB_API_KEY"] = "fromenv1234"
        invalidate_secret_cache()
        async with self.factory() as session:
            with self.assertRaises(SettingsError) as ctx:
                await patch_scrape(
                    session,
                    ScrapeSettingsPatch(tmdb_api_key="other"),
                    self.db_path,
                    "0.0.0",
                )
            self.assertEqual(ctx.exception.status_code, 400)
            view = await get_view(session, self.db_path, "0.0.0")
            self.assertTrue(view.scrape.tmdb.env_locked)
        self.assertEqual(tmdb_api_key(), "fromenv1234")

    async def test_provider_catalog_is_exposed(self) -> None:
        async with self.factory() as session:
            view = await get_view(session, self.db_path, "0.0.0")
        catalog = {item.id: item for item in view.scrape.provider_catalog}
        self.assertIn("javbus", catalog)
        self.assertEqual(catalog["tmdb"].status, "needs_config")
        self.assertEqual(catalog["javbus"].status, "ready")

    async def test_system_paths_roundtrip(self) -> None:
        library = self.root / "media"
        extra = self.root / "logs-custom"
        library.mkdir()
        extra.mkdir()
        async with self.factory() as session:
            view = await pathc_system_settings(
                session,
                SystemSettingPatch(library_path=str(library), log_dir=str(extra)),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(Path(view.system.library_path), library.resolve())
            self.assertEqual(Path(view.system.log_dir), extra.resolve())
            self.assertEqual(Path(view.system.db_path), self.db_path.resolve())
            again = await pathc_system_settings(
                session,
                SystemSettingPatch(backup_dir=str(self.root / "bak")),
                self.db_path,
                "0.0.0",
            )
            self.assertEqual(Path(again.system.library_path), library.resolve())
            self.assertTrue(again.system.backup_dir.endswith("bak"))

    def test_backup_readable(self) -> None:
        result = backup_database(self.db_path)
        dest = Path(result.path)
        self.assertTrue(dest.is_file())
        conn = sqlite3.connect(dest)
        try:
            count = conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0]
            self.assertGreaterEqual(count, 0)
        finally:
            conn.close()

    def test_full_backup_contains_database_and_library(self) -> None:
        thumb = self.root / "library" / "image" / "1" / "thumbs" / "grid.webp"
        thumb.parent.mkdir(parents=True)
        thumb.write_bytes(b"thumb")
        result = backup_library(self.db_path)
        dest = Path(result.path)
        self.assertTrue(dest.is_file())
        with zipfile.ZipFile(dest) as archive:
            names = set(archive.namelist())
        self.assertIn("library.db", names)
        self.assertIn("library/image/1/thumbs/grid.webp", names)

    def test_restore_updates_library_setting_key(self) -> None:
        """恢复后 library_path 要写进 system.settings（曾写成 'system' 而静默失效）。"""
        from app.settings.application.restore import _update_library_setting

        library = self.root / "restored-library"
        _update_library_setting(self.db_path, library)
        conn = sqlite3.connect(self.db_path)
        try:
            raw = conn.execute(
                "SELECT value FROM settings WHERE key = 'system.settings'"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(json.loads(raw)["library_path"], str(library))

    def test_prepare_restore_rejects_unsafe_member(self) -> None:
        archive = self.root / "unsafe.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.write(self.db_path, "library.db")
            zipped.writestr("../outside.txt", "x")
        with self.assertRaises(SettingsError):
            prepare_restore(self.db_path, archive)

    def test_prepare_restore_rejects_missing_database(self) -> None:
        archive = self.root / "missing-db.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.writestr("library/image/1/primary.jpg", "x")
        with self.assertRaises(SettingsError):
            prepare_restore(self.db_path, archive)

    def test_prepare_restore_rejects_member_limit(self) -> None:
        archive = self.root / "many-members.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.write(self.db_path, "library.db")
            zipped.writestr("library/a.jpg", "x")
        with patch.object(restore_module, "_MAX_MEMBERS", 1):
            with self.assertRaises(SettingsError):
                prepare_restore(self.db_path, archive)

    def test_prepare_restore_rejects_uncompressed_limit(self) -> None:
        archive = self.root / "large-uncompressed.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.write(self.db_path, "library.db")
            zipped.writestr("library/a.jpg", "x" * 1024)
        with patch.object(restore_module, "_MAX_UNCOMPRESSED_BYTES", 512):
            with self.assertRaises(SettingsError):
                prepare_restore(self.db_path, archive)

    def test_prepare_restore_counts_actual_bytes_not_declared_size(self) -> None:
        """M4：伪造中央目录 file_size 也绕不过流式实际字节上限。"""
        archive = self.root / "forged-size.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zipped:
            zipped.write(self.db_path, "library.db")
            zipped.writestr("library/big.bin", b"x" * 4096)
        _forge_uncompressed_size(archive, "library/big.bin", 1)
        db_size = self.db_path.stat().st_size
        with patch.object(restore_module, "_MAX_UNCOMPRESSED_BYTES", db_size + 64):
            with self.assertRaises(SettingsError) as caught:
                prepare_restore(self.db_path, archive)
        self.assertIn("过大", str(caught.exception))
        self.assertFalse((self.root / restore_module.PENDING_DIR).exists())

    def test_apply_restore_failure_removes_half_copied_library(self) -> None:
        """M4：原库不存在时，回滚也必须清掉 copytree 留下的半拷贝目录。"""
        archive = self.root / "restore.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.write(self.db_path, "library.db")
            zipped.writestr("library/a.bin", b"new")
        library = self.root / "library"
        self.assertFalse(library.exists())
        pending = prepare_restore(self.db_path, archive)
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO settings(key, value) VALUES ('old.marker', 'keep')"
            )
            conn.commit()
        finally:
            conn.close()

        def broken_copytree(src, dst, *args, **kwargs):
            Path(dst).mkdir(parents=True, exist_ok=True)
            (Path(dst) / "half.bin").write_bytes(b"half")
            raise OSError("disk full")

        with patch.object(restore_module.shutil, "copytree", side_effect=broken_copytree):
            with self.assertRaises(OSError):
                apply_pending_restore(self.db_path)
        self.assertFalse(library.exists())
        self.assertTrue(pending.is_dir())
        conn = sqlite3.connect(self.db_path)
        try:
            marker = conn.execute(
                "SELECT value FROM settings WHERE key = 'old.marker'"
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(marker, ("keep",))

    def test_apply_restore_updates_setting_before_copying_library(self) -> None:
        """M4：先写新库的 library_path，再复制 library 文件。"""
        archive = self.root / "restore.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.write(self.db_path, "library.db")
            zipped.writestr("library/a.bin", b"new")
        prepare_restore(self.db_path, archive)
        calls: list[str] = []
        real_update = restore_module._update_library_setting
        real_copytree = restore_module.shutil.copytree

        def track_update(*args, **kwargs):
            calls.append("setting")
            return real_update(*args, **kwargs)

        def track_copytree(*args, **kwargs):
            calls.append("library")
            return real_copytree(*args, **kwargs)

        with (
            patch.object(restore_module, "_update_library_setting", side_effect=track_update),
            patch.object(restore_module.shutil, "copytree", side_effect=track_copytree),
        ):
            self.assertTrue(apply_pending_restore(self.db_path))
        self.assertEqual(calls, ["setting", "library"])
        library = self.root / "library"
        self.assertEqual((library / "a.bin").read_bytes(), b"new")
        conn = sqlite3.connect(self.db_path)
        try:
            raw = conn.execute(
                "SELECT value FROM settings WHERE key = 'system.settings'"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(json.loads(raw)["library_path"], str(library))
