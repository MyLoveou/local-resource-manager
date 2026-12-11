"""Galgame / 同人游戏安装目录识别。

只做只读的启发式识别：引擎、启动候选、常见存档目录。识别结果要由用户确认后
才写入游戏配置，避免把错误的目录当成存档目录。
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

_SKIP_DIRS = {
    "$recycle.bin",
    "__pycache__",
    "_commonredist",
    "directx",
    "node_modules",
    "redist",
    "system volume information",
    "vcredist",
}
_LAUNCH_SUFFIXES = {".exe", ".bat", ".cmd", ".lnk"}
_BAD_LAUNCH_PARTS = (
    "crash",
    "config",
    "dxsetup",
    "helper",
    "setup",
    "unins",
    "uninstall",
    "update",
    "vc_redist",
)
_MAX_LAUNCHES = 8


@dataclass(frozen=True)
class SavePathSuggestion:
    path: str
    exists: bool
    label: str


@dataclass(frozen=True)
class LaunchSuggestion:
    label: str
    path: str
    args: str = ""


@dataclass(frozen=True)
class GameDetection:
    root: str
    engine: str
    engine_label: str
    confidence: float
    evidence: list[str] = field(default_factory=list)
    save_paths: list[SavePathSuggestion] = field(default_factory=list)
    launch_candidates: list[LaunchSuggestion] = field(default_factory=list)
    working_directory: str = ""
    notes: list[str] = field(default_factory=list)


def _names(root: Path) -> set[str]:
    try:
        return {item.name.lower() for item in root.iterdir()}
    except OSError:
        return set()


def _files(root: Path, *, max_depth: int = 2) -> list[Path]:
    """有上限的目录遍历，避免在大型游戏目录里无限扫描。"""
    found: list[Path] = []
    try:
        for current, dirs, names in os.walk(root):
            rel = Path(current).relative_to(root)
            depth = len(rel.parts)
            if depth >= max_depth:
                dirs[:] = []
            else:
                dirs[:] = [d for d in dirs if d.lower() not in _SKIP_DIRS]
            for name in names:
                found.append(Path(current) / name)
            if len(found) > 4000:
                break
    except OSError:
        return found
    return found


def _launch_score(path: Path, root: Path) -> int:
    stem = path.stem.lower()
    name = path.name.lower()
    relative = path.relative_to(root)
    score = len(relative.parts) * 10
    if stem == root.name.lower():
        score -= 100
    if stem in {"game", "start", "launch", "launcher"}:
        score -= 45
    if "launcher" in stem:
        score -= 20
    if any(part in name for part in _BAD_LAUNCH_PARTS):
        score += 500
    return score


def _launch_candidates(root: Path) -> list[LaunchSuggestion]:
    candidates: list[Path] = []
    for path in _files(root):
        if path.suffix.lower() not in _LAUNCH_SUFFIXES:
            continue
        if any(part in path.name.lower() for part in _BAD_LAUNCH_PARTS):
            continue
        candidates.append(path)
    candidates.sort(key=lambda item: (_launch_score(item, root), str(item).lower()))
    result: list[LaunchSuggestion] = []
    for path in candidates[:_MAX_LAUNCHES]:
        parent = path.parent.relative_to(root).as_posix()
        label = path.stem if parent == "." else f"{path.stem} ({parent})"
        result.append(LaunchSuggestion(label=label, path=str(path)))
    return result


def _suggestion(path: Path, label: str) -> SavePathSuggestion:
    try:
        return SavePathSuggestion(path=str(path), exists=path.exists(), label=label)
    except OSError:
        return SavePathSuggestion(path=str(path), exists=False, label=label)


def _dedupe(items: list[SavePathSuggestion]) -> list[SavePathSuggestion]:
    result: list[SavePathSuggestion] = []
    seen: set[str] = set()
    for item in items:
        key = str(Path(item.path))
        if key.lower() in seen:
            continue
        seen.add(key.lower())
        result.append(item)
    return result[:4]


def _appdata(env: Mapping[str, str]) -> Path | None:
    value = env.get("APPDATA") or env.get("XDG_DATA_HOME")
    return Path(value) if value else None


def _home(env: Mapping[str, str]) -> Path:
    value = env.get("USERPROFILE") or env.get("HOME")
    return Path(value) if value else Path.home()


def _renpy_saves(root: Path, env: Mapping[str, str]) -> list[SavePathSuggestion]:
    result = [_suggestion(root / "game" / "saves", "游戏内 saves")]
    config = root / "game" / "config.py"
    if not config.is_file():
        config = root / "game" / "options.rpy"
    directory: str | None = None
    if config.is_file():
        try:
            text = config.read_text(encoding="utf-8", errors="ignore")
            match = re.search(
                r"""config\.save_directory\s*=\s*["']([^"']+)["']""",
                text,
            )
            if match:
                directory = match.group(1)
        except OSError:
            pass
    appdata = _appdata(env)
    if directory:
        if directory.startswith("~"):
            result.append(_suggestion(Path(directory).expanduser(), "config.save_directory"))
        elif Path(directory).is_absolute():
            result.append(_suggestion(Path(directory), "config.save_directory"))
        elif appdata is not None:
            result.append(_suggestion(appdata / "RenPy" / directory, "RenPy 用户目录"))
    if appdata is not None:
        result.append(_suggestion(appdata / "RenPy" / root.name, "RenPy 默认用户目录"))
    return _dedupe(result)


def _rpgmaker_saves(root: Path) -> list[SavePathSuggestion]:
    result = [
        _suggestion(root / "save", "游戏目录 save"),
        _suggestion(root / "www" / "save", "www/save"),
        _suggestion(root / "Save", "游戏目录 Save"),
    ]
    return _dedupe(result)


def _unity_saves(root: Path, env: Mapping[str, str]) -> list[SavePathSuggestion]:
    company = ""
    product = ""
    try:
        entries = list(root.iterdir())
    except OSError:
        return []
    for item in entries:
        if not item.is_dir() or not item.name.endswith("_Data"):
            continue
        info = item / "app.info"
        if not info.is_file():
            continue
        try:
            lines = [line.strip() for line in info.read_text(encoding="utf-8").splitlines()]
        except OSError:
            continue
        values = [line for line in lines if line]
        if len(values) >= 2:
            company, product = values[0], values[1]
        break
    if not company or not product:
        return []
    target = _home(env) / "AppData" / "LocalLow" / company / product
    return [_suggestion(target, "Unity LocalLow")]


def _godot_saves(root: Path, env: Mapping[str, str]) -> list[SavePathSuggestion]:
    appdata = _appdata(env)
    if appdata is None:
        return []
    return [_suggestion(appdata / "Godot" / "app_userdata" / root.name, "Godot 用户目录")]


def _generic_saves(root: Path) -> list[SavePathSuggestion]:
    names = {"save", "saves", "savedata", "save data"}
    result: list[SavePathSuggestion] = []
    try:
        for item in root.iterdir():
            if item.is_dir() and item.name.lower() in names:
                result.append(_suggestion(item, "检测到存档目录"))
    except OSError:
        pass
    return _dedupe(result)


def detect_game(root: Path, *, env: Mapping[str, str] | None = None) -> GameDetection:
    """识别安装目录；识别不到引擎时仍返回启动候选。"""
    env = env or os.environ
    try:
        root = root.resolve()
    except OSError:
        pass
    if root.is_file():
        root = root.parent
    if not root.is_dir():
        return GameDetection(
            root=str(root),
            engine="unknown",
            engine_label="未识别",
            confidence=0.0,
            notes=["目录不存在，无法识别游戏引擎。"],
        )

    names = _names(root)
    files = _files(root)
    lower_files = {item.name.lower() for item in files}
    rel_files = {item.relative_to(root).as_posix().lower() for item in files}
    has_xp3 = any(item.suffix.lower() == ".xp3" for item in files)
    has_cst = any(item.suffix.lower() == ".cst" for item in files)
    has_ain = any(item.suffix.lower() == ".ain" for item in files)
    has_ald = any(item.suffix.lower() == ".ald" for item in files)
    has_afa = any(item.suffix.lower() == ".afa" for item in files)
    has_artemis = any(item.suffix.lower() in {".pfs", ".arg"} for item in files)
    has_mjo = any(item.suffix.lower() == ".mjo" for item in files)
    has_ypf = any(item.suffix.lower() == ".ypf" for item in files)
    has_pk = any(item.suffix.lower() == ".pk" for item in files)
    has_rio = any(item.suffix.lower() == ".rio" for item in files)
    has_unity_data = False
    try:
        has_unity_data = any(
            item.is_dir() and item.name.lower().endswith("_data")
            for item in root.iterdir()
        )
    except OSError:
        pass

    engine = "unknown"
    label = "未识别"
    confidence = 0.15
    evidence: list[str] = []
    saves: list[SavePathSuggestion] = []

    if "renpy" in names or (
        "game" in names
        and any(item.suffix.lower() in {".rpy", ".rpyc"} for item in files)
    ) or "renpy.exe" in lower_files:
        engine, label, confidence = "renpy", "Ren'Py", 0.95
        evidence.append("发现 game/*.rpy 或 renpy 目录")
        saves = _renpy_saves(root, env)
    elif (
        "www/js/rpg_core.js" in rel_files
        or "js/rmmz_core.js" in rel_files
        or "js/rpg_core.js" in rel_files
        or any(
            item.name.lower() in {"rmmz_core.js", "rpg_core.js"}
            for item in files
        )
    ) and ("www" in names or "js" in names):
        engine, label, confidence = "rpgmaker", "RPG Maker", 0.92
        evidence.append("发现 RPG Maker MV/MZ 的运行时")
        saves = _rpgmaker_saves(root)
    elif "rgss" in " ".join(lower_files) or (
        "data" in names and any(name.startswith("rgss") for name in lower_files)
    ):
        engine, label, confidence = "rpgmaker", "RPG Maker", 0.85
        evidence.append("发现 RGSS 运行时与 Data 目录")
        saves = _rpgmaker_saves(root)
    elif has_ain or has_ald or (has_afa and not has_artemis):
        engine, label, confidence = "alicesoft", "AliceSoft", 0.9
        evidence.append("发现 AliceSoft .ain/.ald/.afa 资源")
        saves = _dedupe(
            [
                _suggestion(root / "SaveData", "游戏目录 SaveData"),
                _suggestion(root / "save", "游戏目录 save"),
            ]
        )
    elif "bgi.exe" in lower_files or "ethornell.exe" in lower_files:
        engine, label, confidence = "bgi", "BGI / Ethornell", 0.9
        evidence.append("发现 BGI/Ethornell 运行时")
        saves = _dedupe(
            [
                _suggestion(root / "save", "游戏目录 save"),
                _suggestion(root / "savedata", "游戏目录 savedata"),
            ]
        )
    elif has_mjo:
        engine, label, confidence = "majiro", "Majiro", 0.9
        evidence.append("发现 Majiro .mjo 脚本资源")
        saves = _dedupe(
            [
                _suggestion(root / "save", "游戏目录 save"),
                _suggestion(root / "savedata", "游戏目录 savedata"),
            ]
        )
    elif has_ypf:
        engine, label, confidence = "yuris", "YU-RIS", 0.9
        evidence.append("发现 YU-RIS .ypf 封包")
        saves = _dedupe(
            [
                _suggestion(root / "save", "游戏目录 save"),
                _suggestion(root / "savedata", "游戏目录 savedata"),
            ]
        )
    elif ("seen.txt" in lower_files and "gameexe.ini" in lower_files) or (
        "reallive.exe" in lower_files
    ):
        engine, label, confidence = "reallive", "RealLive", 0.9
        evidence.append("发现 RealLive Seen.txt/Gameexe.ini")
        saves = _dedupe(
            [
                _suggestion(root / "save", "游戏目录 save"),
                _suggestion(root / "savedata", "游戏目录 savedata"),
            ]
        )
    elif has_xp3 or "krkr.exe" in lower_files or "tvp(kirikiri)" in names:
        engine, label, confidence = "kirikiri", "KiriKiri", 0.95
        evidence.append("发现 .xp3 封包或 KiriKiri 运行时")
        saves = _dedupe(
            [
                _suggestion(root / "savedata", "游戏目录 savedata"),
                _suggestion(root / "save", "游戏目录 save"),
            ]
        )
    elif "data.wolf" in lower_files or (
        any(name.startswith("data") and name.endswith(".wolf") for name in lower_files)
    ):
        engine, label, confidence = "wolf", "Wolf RPG", 0.95
        evidence.append("发现 Data.wolf")
        saves = _dedupe(
            [
                _suggestion(root / "save", "游戏目录 save"),
                _suggestion(root / "SaveData", "游戏目录 SaveData"),
            ]
        )
    elif "nscript.dat" in lower_files or "nscript.___" in lower_files:
        engine, label, confidence = "nscripter", "NScripter", 0.92
        evidence.append("发现 nscript.dat")
        saves = [_suggestion(root / "save", "游戏目录 save")]
    elif has_cst or "cs2.exe" in lower_files or "cst.exe" in lower_files:
        engine, label, confidence = "catsystem2", "CatSystem2", 0.88
        evidence.append("发现 .cst 资源或 CatSystem2 运行时")
        saves = [_suggestion(root / "save", "游戏目录 save")]
    elif "cmvs.exe" in lower_files or has_pk:
        engine, label, confidence = "cmvs", "CMVS", 0.85
        evidence.append("发现 CMVS 运行时或 .pk 封包")
        saves = [_suggestion(root / "save", "游戏目录 save")]
    elif "advhd.exe" in lower_files or has_rio:
        engine, label, confidence = "advhd", "AdvHD", 0.85
        evidence.append("发现 AdvHD 运行时或 .rio 资源")
        saves = [_suggestion(root / "save", "游戏目录 save")]
    elif has_artemis:
        engine, label, confidence = "artemis", "Artemis", 0.88
        evidence.append("发现 .pfs/.arg/.afa 封包")
        saves = [_suggestion(root / "save", "游戏目录 save")]
    elif has_unity_data or "unityplayer.dll" in lower_files:
        engine, label, confidence = "unity", "Unity", 0.9
        evidence.append("发现 UnityPlayer.dll 或 *_Data 目录")
        saves = _unity_saves(root, env)
    elif "project.godot" in lower_files or any(item.suffix.lower() == ".pck" for item in files):
        engine, label, confidence = "godot", "Godot", 0.85
        evidence.append("发现 project.godot 或 .pck")
        saves = _godot_saves(root, env)
    elif "data.win" in lower_files or "game.unx" in lower_files:
        engine, label, confidence = "gamemaker", "GameMaker", 0.85
        evidence.append("发现 data.win")
        saves = [_suggestion(_home(env) / "AppData" / "Local" / root.name, "GameMaker 用户目录")]
    else:
        saves = _generic_saves(root)
        if saves:
            confidence = 0.35
            evidence.append("未识别引擎，但发现常见存档目录")

    launches = _launch_candidates(root)
    working = ""
    if launches:
        launch_path = Path(launches[0].path)
        working = str(launch_path.parent if launch_path.parent != root else root)

    notes: list[str] = []
    if engine != "unknown" and not any(item.exists for item in saves):
        notes.append("尚未发现现有存档目录；首次存档后可重新识别。")
    if engine == "unknown":
        notes.append("未识别出游戏引擎，请手动确认启动项和存档目录。")
    if not launches:
        notes.append("未找到可执行文件，请在启动项里手动添加。")

    return GameDetection(
        root=str(root),
        engine=engine,
        engine_label=label,
        confidence=confidence,
        evidence=evidence,
        save_paths=saves,
        launch_candidates=launches,
        working_directory=working,
        notes=notes,
    )
