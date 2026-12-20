"""导入游戏时写入引擎、启动项与存档候选配置。"""

from __future__ import annotations

from pathlib import Path

from app.library.application.game_detect import GameDetection, detect_game


def _map_to_game_root(path: Path, source_root: Path, game_root: Path) -> Path:
    try:
        return game_root / path.relative_to(source_root)
    except ValueError:
        return path


def autoconfigure_game(
    source_root: Path,
    game_root: Path,
    launch: Path | None,
    *,
    detection: GameDetection | None = None,
) -> dict[str, object]:
    """识别游戏目录并生成可编辑的初始配置；失败时保持游戏可导入。

    `detection` 允许调用方在写事务外先扫描（目录树可能很大），事务内只做路径映射。
    """
    try:
        if detection is None:
            detection = detect_game(source_root)
    except OSError:
        return {}

    launches = []
    seen: set[str] = set()
    for item in detection.launch_candidates[:6]:
        path = _map_to_game_root(Path(item.path), source_root, game_root)
        if not path.exists() or str(path) in seen:
            continue
        seen.add(str(path))
        launches.append({"label": item.label, "path": str(path), "args": ""})
    if launch is not None and str(launch) not in seen:
        launches.insert(
            0,
            {"label": launch.stem, "path": str(launch), "args": ""},
        )
    working = str(Path(launches[0]["path"]).parent) if launches else str(game_root)
    save_paths: list[str] = []
    for item in detection.save_paths:
        path = _map_to_game_root(Path(item.path), source_root, game_root)
        if path.exists() and str(path) not in save_paths:
            save_paths.append(str(path))
    return {
        "gameRoot": str(game_root),
        "game": {
            "engine": detection.engine if detection.engine != "unknown" else "",
            "engineLabel": detection.engine_label if detection.engine != "unknown" else "",
            "savePaths": save_paths,
            "launchArgs": "",
            "workingDirectory": working,
            "launches": launches,
        },
    }
