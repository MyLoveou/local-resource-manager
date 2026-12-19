"""资源库应用用例的稳定导入入口（实现已按服务拆到同目录各模块）。"""
import asyncio
from datetime import datetime
from pathlib import Path


import shutil

from app.library.application import export_progress
from app.library.application.category_service import CategoryService
from app.library.application.collection_export import clean_export_files, export_collection
from app.library.application.collection_smart import (
    normalize_collection_rule,
    smart_collection_members,
)
from app.library.application.covers import CoverNotAllowedError, attach_cover_image
from app.library.application.export_naming import export_name
from app.library.application.list_query import (
    allowed_sorts,
    format_mixed_cursor,
    normalize_q,
    parse_mixed_cursor,
)
from app.library.application.media_probe import normalize_taken_at
from app.library.application.packages.layouts import layout_for
from app.library.application.packages.purge import purge_package
from app.library.application.packages.resource_package import ResourcePackage, default_library_store
from app.library.application.schemas import (
    CollectionExportProgress,
    CollectionExportResult,
    CoverReplace,
    HomeSummary,
    Overview,
    ResourceBatchFailedItem,
    ResourceBatchResult,
    ResourcePage,
    ResourcePatch,
    ResourceSortField,
    ResourceStats,
    SavedViewCreate,
    SavedViewPatch,
    SubtitleAdd,
    TaskSummary,
    TodoCreate,
    TodoPatch,
)
from app.library.application.workbench import active_work, recent_consumption
from app.library.application.subtitle_naming import original_stem_from_extra, subtitle_dest_name
from app.library.domain.type_profile import allows_user_cover
from app.library.infrastructure.repositories import (
    CategoryRepository,
    CollectionRepository,
    ResourceRepository,
    SavedViewRepository,
    TaskSummaryRepository,
)
from app.shared.config import settings
from app.shared.log import logger
from app.shared.errors import AppError, InvalidStateError
from app.shared.fs.file_ops import FileOps
from app.library.domain.media_types import (
    COVER_EXTENSIONS,
    FILE_ROLE_PRIMARY,
    SUBTITLE_EXTENSIONS,
)
from app.library.domain.media_filters import MediaFilters
from app.library.domain.models import (
    Collection,
    Resource,
    ResourceStatus,
    ResourceType,
    SavedView,
    SavedViewFilters,
)
from app.library.application.collection_service import (  # noqa: F401
    CollectionService,
    _progress_schema,
)
from app.library.application.library_query_service import LibraryQueryService  # noqa: F401
from app.library.application.saved_view_service import SavedViewService  # noqa: F401
