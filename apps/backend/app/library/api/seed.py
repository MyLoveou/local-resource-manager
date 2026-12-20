"""空库示例种子：用户主动触发的一键体验入口（不随启动自动写入）。"""
from fastapi import APIRouter, Depends

from app.library.api.deps import get_repos
from app.library.application.schemas import SeedDemoResult
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository
from app.library.infrastructure.seed import seed_demo_if_empty

router = APIRouter(prefix="/seed", tags=["library-seed"])


@router.post("/demo", response_model=SeedDemoResult)
async def seed_demo(
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> SeedDemoResult:
    """库为空时写入示例素材（200 图片 / 80 视频）；已有内容时不写入、不覆盖。"""
    resources, _ = repos
    created = await seed_demo_if_empty(resources)
    return SeedDemoResult(created=created, total=await resources.count_all())
