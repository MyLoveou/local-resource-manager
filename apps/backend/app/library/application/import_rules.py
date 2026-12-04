"""User-configured exclusions shared by import previews and background imports."""
from fnmatch import fnmatchcase
from pathlib import Path

from pydantic import Field
from sqlalchemy import text

from app.shared.models import StrictApiModel


class ImportRules(StrictApiModel):
    patterns: list[str] = Field(default_factory=list, max_length=100)
    min_bytes: int = Field(0, ge=0)

    def classify(self, paths: list[Path], root: Path | None = None) -> dict[Path, str]:
        ignored = {}
        for path in paths:
            parts = path.relative_to(root).parts if root else path.parts
            for pattern in self.patterns:
                if any(fnmatchcase(part.casefold(), pattern.casefold()) for part in parts):
                    ignored[path] = f"匹配规则 {pattern}"
                    break
            else:
                try:
                    if self.min_bytes and path.stat().st_size < self.min_bytes:
                        ignored[path] = f"小于 {self.min_bytes} 字节"
                except OSError:
                    pass
        return ignored


async def load_rules(session) -> ImportRules:
    value = await session.scalar(text("SELECT value FROM ai_preferences WHERE key='import_rules'"))
    return ImportRules.model_validate_json(value) if value else ImportRules()


async def save_rules(session, rules: ImportRules):
    await session.execute(text("INSERT INTO ai_preferences(key,value) VALUES ('import_rules',:v) "
                               "ON CONFLICT(key) DO UPDATE SET value=excluded.value"), {"v": rules.model_dump_json()})
    await session.commit()
    return rules
