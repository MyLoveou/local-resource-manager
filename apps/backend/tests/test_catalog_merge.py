from app.library.domain.catalog_merge import merge_work_catalog
from app.library.domain.models import WorkCatalog


def test_merge_keeps_existing_and_fills_missing() -> None:
    existing = WorkCatalog(
        original_title="Original",
        name_cn="旧名",
        date="2020-01-01",
        platform="bangumi",
        eps=12,
        site_score=7.5,
        source="bangumi",
        source_id="1",
    )
    incoming = WorkCatalog(
        name_cn="新名",
        date="",
        platform="tmdb",
        total_episodes=24,
        source="tmdb",
        source_id="2",
    )

    merged = merge_work_catalog(existing, incoming)

    assert merged is not None
    assert merged.original_title == "Original"
    assert merged.name_cn == "新名"
    assert merged.date == "2020-01-01"
    assert merged.platform == "tmdb"
    assert merged.eps == 12
    assert merged.total_episodes == 24
    assert merged.site_score == 7.5
    assert merged.source == "tmdb"
    assert merged.source_id == "2"
    assert existing.name_cn == "旧名"


def test_merge_uses_incoming_when_existing_is_empty() -> None:
    merged = merge_work_catalog(None, WorkCatalog(original_title="Only"))
    assert merged is not None
    assert merged.original_title == "Only"


def test_merge_unions_aliases_images_and_infobox() -> None:
    existing = WorkCatalog(
        infobox=[{"key": "话数", "value": "12"}, {"key": "导演", "value": "A"}],
        aliases=["旧别名", "共同"],
        image_urls=["https://a/1.jpg", "https://a/2.jpg"],
    )
    incoming = WorkCatalog(
        infobox=[{"key": "话数", "value": "24"}, {"key": "制作", "value": "B"}],
        aliases=["共同", "新别名"],
        image_urls=["https://a/2.jpg", "https://a/3.jpg"],
    )

    merged = merge_work_catalog(existing, incoming)

    assert merged is not None
    assert merged.infobox == [
        {"key": "话数", "value": "24"},
        {"key": "导演", "value": "A"},
        {"key": "制作", "value": "B"},
    ]
    assert merged.aliases == ["旧别名", "共同", "新别名"]
    assert merged.image_urls == ["https://a/1.jpg", "https://a/2.jpg", "https://a/3.jpg"]


def test_merge_ignores_blank_info_and_does_not_mutate_inputs() -> None:
    existing = WorkCatalog(
        infobox=[{"key": "话数", "value": "12"}],
        aliases=["旧"],
    )
    incoming = WorkCatalog(
        infobox=[{"key": "话数", "value": "  "}],
        aliases=[" "],
    )

    merged = merge_work_catalog(existing, incoming)

    assert merged is not None
    assert merged.infobox == [{"key": "话数", "value": "12"}]
    assert merged.aliases == ["旧"]
    assert existing.infobox == [{"key": "话数", "value": "12"}]
