"""游戏引擎与存档目录识别。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.library.application.game_detect import detect_game
from app.library.application.game_import import autoconfigure_game


class GameDetectTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve() / "Game"
        self.root.mkdir()
        self.env = {
            "APPDATA": str(Path(self._tmp.name).resolve() / "appdata"),
            "USERPROFILE": str(Path(self._tmp.name).resolve() / "home"),
        }

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_renpy_engine_and_save_directory(self) -> None:
        game = self.root / "game"
        game.mkdir()
        (game / "script.rpy").write_text("label start:", encoding="utf-8")
        (game / "config.py").write_text(
            'config.save_directory = "MyGame"\n', encoding="utf-8"
        )
        (self.root / "MyGame.exe").write_bytes(b"exe")
        result = detect_game(self.root, env=self.env)
        self.assertEqual(result.engine, "renpy")
        self.assertEqual(result.engine_label, "Ren'Py")
        self.assertTrue(
            any(Path(item.path).as_posix().endswith("game/saves") for item in result.save_paths)
        )
        self.assertTrue(
            any(
                Path(item.path).parts[-2:] == ("RenPy", "MyGame")
                for item in result.save_paths
            )
        )
        self.assertEqual(result.launch_candidates[0].label, "MyGame")

    def test_rpgmaker_mz_without_www(self) -> None:
        (self.root / "js").mkdir()
        (self.root / "js" / "rmmz_core.js").write_text("", encoding="utf-8")
        (self.root / "Game.exe").write_bytes(b"exe")
        result = detect_game(self.root, env=self.env)
        self.assertEqual(result.engine, "rpgmaker")
        self.assertIn("save", [Path(item.path).name for item in result.save_paths])

    def test_kirikiri_and_wolf(self) -> None:
        (self.root / "data.xp3").write_bytes(b"xp3")
        kirikiri = detect_game(self.root, env=self.env)
        self.assertEqual(kirikiri.engine, "kirikiri")
        self.assertTrue(kirikiri.save_paths)

        wolf_root = Path(self._tmp.name).resolve() / "Wolf"
        wolf_root.mkdir()
        (wolf_root / "Data.wolf").write_bytes(b"wolf")
        wolf = detect_game(wolf_root, env=self.env)
        self.assertEqual(wolf.engine, "wolf")

    def test_unity_local_low_path(self) -> None:
        (self.root / "Game_Data").mkdir()
        (self.root / "Game_Data" / "app.info").write_text(
            "Studio\nMyGame\n", encoding="utf-8"
        )
        (self.root / "Game.exe").write_bytes(b"exe")
        result = detect_game(self.root, env=self.env)
        self.assertEqual(result.engine, "unity")
        expected = Path(self.env["USERPROFILE"]) / "AppData/LocalLow/Studio/MyGame"
        self.assertEqual(result.save_paths[0].path, str(expected))

    def test_unknown_falls_back_to_generic_save_dir(self) -> None:
        (self.root / "savedata").mkdir()
        result = detect_game(self.root, env=self.env)
        self.assertEqual(result.engine, "unknown")
        self.assertEqual(Path(result.save_paths[0].path).name, "savedata")
        self.assertTrue(any("未识别" in note for note in result.notes))

    def test_missing_directory_is_safe(self) -> None:
        result = detect_game(self.root / "missing", env=self.env)
        self.assertEqual(result.engine, "unknown")
        self.assertEqual(result.confidence, 0.0)
        self.assertIn("目录不存在", result.notes[0])

    def test_autoconfigure_uses_detected_launcher_and_saves(self) -> None:
        game = self.root / "game"
        game.mkdir()
        (game / "script.rpy").write_text("label start:", encoding="utf-8")
        save = game / "saves"
        save.mkdir()
        (self.root / "Game.exe").write_bytes(b"exe")
        extra = autoconfigure_game(self.root, self.root, self.root / "Game.exe")
        config = extra["game"]
        self.assertEqual(extra["gameRoot"], str(self.root))
        self.assertEqual(config["engine"], "renpy")
        self.assertEqual(config["launches"][0]["path"], str(self.root / "Game.exe"))
        self.assertIn(str(save), config["savePaths"])


    def test_more_galgame_engines(self) -> None:
        cases = {
            "AliceSoft": (["data.ain", "data.afa"], "alicesoft"),
            "BGI": (["BGI.exe"], "bgi"),
            "Majiro": (["data.mjo"], "majiro"),
            "YURIS": (["data.ypf"], "yuris"),
            "RealLive": (["Seen.txt", "Gameexe.ini"], "reallive"),
            "CMVS": (["cmvs.exe"], "cmvs"),
            "AdvHD": (["AdvHD.exe"], "advhd"),
            "Artemis": (["data.pfs"], "artemis"),
        }
        for folder, (names, expected) in cases.items():
            root = Path(self._tmp.name).resolve() / folder
            root.mkdir()
            for name in names:
                (root / name).write_bytes(b"fixture")
            result = detect_game(root, env=self.env)
            self.assertEqual(result.engine, expected, folder)

    def test_autoconfigure_maps_owned_paths(self) -> None:
        source = self.root / "source"
        package = self.root / "package"
        (source / "game" / "saves").mkdir(parents=True)
        (source / "game" / "script.rpy").write_text("label start:", encoding="utf-8")
        (source / "Game.exe").write_bytes(b"exe")
        (package / "game" / "saves").mkdir(parents=True)
        (package / "Game.exe").write_bytes(b"exe")
        extra = autoconfigure_game(source, package, package / "Game.exe")
        config = extra["game"]
        self.assertEqual(extra["gameRoot"], str(package))
        self.assertEqual(config["launches"][0]["path"], str(package / "Game.exe"))
        self.assertEqual(
            config["savePaths"],
            [str(package / "game" / "saves")],
        )


if __name__ == "__main__":
    unittest.main()
