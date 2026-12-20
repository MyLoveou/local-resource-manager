"""User-configured exclusions shared by import previews and background imports."""
from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from pydantic import Field, field_validator
from sqlalchemy import text

from app.shared.models import StrictApiModel


@dataclass(frozen=True)
class IgnoreMatch:
    """一条命中原因：`code` 给前端做短标签，`label` 给人看（日志/旧 details）。"""

    code: str
    label: str


class ImportRules(StrictApiModel):
    patterns: list[str] = Field(default_factory=list, max_length=100)
    extensions: list[str] = Field(default_factory=list, max_length=100)
    max_depth: int = Field(0, ge=0)
    min_bytes: int = Field(0, ge=0)

    @field_validator("extensions")
    @classmethod
    def _normalize_extensions(cls, values: list[str]) -> list[str]:
        """`MP4`、`.mp4`、` mp4 ` 统一成 `mp4`，去空去重并保留顺序。"""
        normalized: list[str] = []
        for value in values:
            extension = value.strip().lstrip(".").casefold()
            if extension and extension not in normalized:
                normalized.append(extension)
        return normalized

    def _match(self, path: Path, root: Path | None) -> IgnoreMatch | None:
        """按固定优先级判定：路径规则 → 扩展名 → 目录深度 → 最小大小。

        优先级保证旧行为不变：显式路径规则永远先于大小，且 diagnostics 可复现。
        """
        parts = path.relative_to(root).parts if root else path.parts
        for pattern in self.patterns:
            if any(fnmatchcase(part.casefold(), pattern.casefold()) for part in parts):
                return IgnoreMatch(f"pattern:{pattern}", f"匹配规则 {pattern}")
        extension = path.suffix.lstrip(".").casefold()
        if extension and extension in self.extensions:
            return IgnoreMatch(f"extension:{extension}", f"忽略扩展名 {extension}")
        if root is not None:
            depth = max(0, len(path.relative_to(root).parts) - 1)
            if self.max_depth and depth > self.max_depth:
                return IgnoreMatch("depth", f"目录层级超过 {self.max_depth} 层")
        if self.min_bytes:
            try:
                size = path.stat().st_size
            except OSError:
                return None
            if size < self.min_bytes:
                return IgnoreMatch("min_bytes", f"小于 {self.min_bytes} 字节")
        return None

    def classify_reasons(self, paths: list[Path], root: Path | None = None) -> dict[Path, IgnoreMatch]:
        """返回命中原因（含 `pattern:<p>` / `extension:<e>` / `depth` / `min_bytes`）。"""
        matches: dict[Path, IgnoreMatch] = {}
        for path in paths:
            match = self._match(path, root)
            if match is not None:
                matches[path] = match
        return matches

    def classify(self, paths: list[Path], root: Path | None = None) -> dict[Path, str]:
        """兼容旧调用方：返回人话标签（预览 details、监视日志）。"""
        return {path: match.label for path, match in self.classify_reasons(paths, root).items()}


async def load_rules(session) -> ImportRules:
    value = await session.scalar(text("SELECT value FROM ai_preferences WHERE key='import_rules'"))
    return ImportRules.model_validate_json(value) if value else ImportRules()


async def save_rules(session, rules: ImportRules):
    await session.execute(text("INSERT INTO ai_preferences(key,value) VALUES ('import_rules',:v) "
                               "ON CONFLICT(key) DO UPDATE SET value=excluded.value"), {"v": rules.model_dump_json()})
    await session.commit()
    return rules
