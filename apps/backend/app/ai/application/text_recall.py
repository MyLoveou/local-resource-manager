"""Independent literal matches, including one- and two-character Chinese terms."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def text_matches(session: AsyncSession, terms: list[str]) -> dict[int, set[str]]:
    matches: dict[int, set[str]] = {}
    for term in dict.fromkeys(value.strip().lower() for value in terms if value.strip()):
        rows = (await session.execute(text('''
            SELECT r.id, 'metadata' AS source FROM resources r
            WHERE r.type = 'image' AND r.status = 'active' AND (
                instr(lower(r.title), :term) > 0 OR instr(lower(r.description), :term) > 0
                OR EXISTS (SELECT 1 FROM resource_tags rt JOIN tags t ON t.id = rt.tag_id
                    WHERE rt.resource_id = r.id AND instr(lower(t.name), :term) > 0))
            UNION ALL
            SELECT d.resource_id, 'caption' FROM ai_documents d
            WHERE d.status = 'ready' AND (
                instr(lower(d.caption), :term) > 0 OR instr(lower(d.short_caption), :term) > 0
                OR instr(lower(d.tags_json), :term) > 0 OR instr(lower(d.ocr_text), :term) > 0)
            UNION ALL
            SELECT a.resource_id, a.capability FROM image_ai_results a
            WHERE a.capability IN ('ocr', 'tags', 'caption') AND instr(lower(a.searchable_text), :term) > 0
        '''), {'term': term})).all()
        for resource_id, source in rows:
            matches.setdefault(resource_id, set()).add(source)
    return matches


TEXT_MATCHES = {
    'ocr': (0.75, 'OCR 文字命中'),
    'metadata': (0.65, '资源标题、简介或标签命中'),
    'tags': (0.60, 'AI 标签建议命中'),
    'caption': (0.55, '识图描述或旧版文字命中'),
}
