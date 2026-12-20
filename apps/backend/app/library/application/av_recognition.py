"""AV 番号本地识别的应用层共享逻辑：单条入口与批量入口共用，不联网。"""

from __future__ import annotations

from app.library.application.schemas_extra import ResourceBatchFailedItem, ResourceBatchResult
from app.library.domain.av_metadata import merge_catalog, parse_av_name
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.repositories_resources import ResourceRepository

NOT_AV_MESSAGE = "该资源不是 AV"
NO_CODE_MESSAGE = "未从标题中识别出番号"
NOT_FOUND_MESSAGE = "资源不存在"


class AvRecognitionError(ValueError):
    """本地识别失败，消息可直接展示给用户。"""


def apply_local_av_metadata(resource: Resource) -> Resource:
    """就地补齐番号/发行日期/片商；没有番号时抛错，避免误改用户标题。"""
    if resource.type is not ResourceType.AV:
        raise AvRecognitionError(NOT_AV_MESSAGE)
    metadata = parse_av_name(resource.source_name or resource.title)
    if not metadata.code:
        raise AvRecognitionError(NO_CODE_MESSAGE)
    resource.catalog = merge_catalog(resource.catalog, metadata)
    if metadata.title:
        resource.title = metadata.title
    return resource


async def recognize_av_batch(
    resources: ResourceRepository,
    ids: list[int],
) -> ResourceBatchResult:
    """逐条本地识别 AV 番号：成功的 id 进 ok，失败的带原因进 failed；重复 id 只处理一次。"""
    ok: list[int] = []
    failed: list[ResourceBatchFailedItem] = []
    seen: set[int] = set()
    for resource_id in ids:
        if resource_id in seen:
            continue
        seen.add(resource_id)
        resource = await resources.get(resource_id)
        if resource is None:
            failed.append(ResourceBatchFailedItem(id=resource_id, message=NOT_FOUND_MESSAGE))
            continue
        try:
            apply_local_av_metadata(resource)
        except AvRecognitionError as exc:
            failed.append(ResourceBatchFailedItem(id=resource_id, message=str(exc)))
            continue
        updated = await resources.update(resource_id, resource, commit=False)
        if updated is None:
            failed.append(ResourceBatchFailedItem(id=resource_id, message=NOT_FOUND_MESSAGE))
        else:
            ok.append(resource_id)
    if ok:
        await resources.commit()
    return ResourceBatchResult(ok=ok, failed=failed)
