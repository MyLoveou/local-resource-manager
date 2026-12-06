"""AV 番号元数据：本地解析，无外部请求。

不伪装成站点刮削：source 固定为 avcode，只回填能从文件名确定的字段。
外部站点接入前，这是可降级的兜底来源。
"""

from __future__ import annotations

from app.library.domain.av_metadata import AvMetadata, merge_catalog, parse_av_name
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit


def _key(metadata: AvMetadata) -> str:
    return "|".join(
        (
            f"avcode:{metadata.code}",
            metadata.release_date or "",
            metadata.studio or "",
        )
    )


class AvCodeProvider(MetadataProvider):
    async def search(self, query: str) -> list[SearchHit]:
        metadata = parse_av_name(query)
        if not metadata.code:
            return []
        return [
            SearchHit(
                title=metadata.title,
                key=_key(metadata),
                source="avcode",
                relevance=1.0,
            )
        ]

    async def detail(self, key: str) -> ScrapeDetail:
        parts = key.split("|")
        code = parts[0].removeprefix("avcode:")
        release_date = (parts[1] or None) if len(parts) > 1 else None
        studio = (parts[2] or None) if len(parts) > 2 else None
        metadata = AvMetadata(code=code, title=code, release_date=release_date, studio=studio)
        return ScrapeDetail(
            title=code,
            synopsis=None,
            catalog=merge_catalog(None, metadata),
            source_ref=key,
        )
