"""Library categories and tags selected for an import."""

from dataclasses import dataclass

from app.library.infrastructure.repositories import ResourceRepository


@dataclass(frozen=True)
class ImportOrganization:
    category_ids: list[int] | None
    tag_names: list[str] | None

    async def apply(self, resources: ResourceRepository, resource_id: int) -> None:
        if self.category_ids:
            await resources.set_categories(resource_id, self.category_ids, commit=False)
        if self.tag_names:
            await resources.add_tags_union(resource_id, self.tag_names, commit=False)
