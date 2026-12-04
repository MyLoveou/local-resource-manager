"""Apply explicit file assignments to an existing series preview."""

from pathlib import Path

from app.library.application.confirmed_import import ConfirmedImport
from app.library.application.preview_schemas import FileAssignment
from app.library.application.series_plan import ExplainedPlan, PlannedItem


def assign_files(plan: ConfirmedImport, files: list[FileAssignment]) -> ExplainedPlan:
    root = Path(plan.root)
    names = [item.file for item in files]
    if len(names) != len(set(names)) or set(names) != set(plan.source_files):
        raise ValueError("文件列表与原预览不一致，请重新预览")
    originals = {item.src: item for item in plan.explained.items}
    slots = {}
    extra_names = set()
    items = []
    for row in files:
        if row.kind == "exclude":
            continue
        path = root / row.file
        original = originals.get(path)
        title = original.title if original else None
        if row.kind == "episode":
            if row.season is None or row.episode is None:
                raise ValueError(f"请填写季号和集号：{row.file}")
            slot = (row.season, row.episode)
            if slot in slots:
                raise ValueError(f"{slots[slot]} 与 {row.file} 均为 S{row.season:02d}E{row.episode:02d}")
            slots[slot] = row.file
            dest = f"seasons/{row.season:02d}/S{row.season:02d}E{row.episode:02d}{path.suffix.lower()}"
            items.append(PlannedItem(path, "episode", *slot, dest, title))
        else:
            name = path.name
            suffix = 2
            while name.casefold() in extra_names:
                name = f"{path.stem}_{suffix}{path.suffix}"
                suffix += 1
            extra_names.add(name.casefold())
            items.append(PlannedItem(path, "extra", 0, None, f"extras/{name}", title or path.stem))
    if not items:
        raise ValueError("请至少保留一个文件")
    items.sort(key=lambda item: (item.kind != "episode", item.season, item.episode or 0, item.dest_rel))
    return ExplainedPlan(True, tuple(items), message=f"已按手动归属保留 {len(items)} 个文件，排除 {len(files) - len(items)} 个")
