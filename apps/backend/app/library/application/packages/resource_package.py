"""通用资源包：{store}/{type}/{id}/ 与角色文件。"""

import os
import uuid
from pathlib import Path

from app.shared.fs.file_ops import FileOps, normalize_import_storage_mode
from app.shared.runtime_paths import library_root
from app.library.domain.media_types import (
    FILE_ROLE_PRIMARY,
    FILE_ROLE_SUBTITLE,
    PREVIEW_NAME,
    THUMB_DIR,
    THUMB_GRID_NAME,
)
from app.library.domain.models import ResourceType

PURGE_STAGE_PREFIX = ".purge-"


def default_library_store(db_path: Path) -> Path:
    """实现默认：与 db 同级的 library/。产品设置项本轮不做。"""
    return library_root(db_path)


class ResourcePackage:
    """一个资源在库内的目录。路径只在此类内拼接。"""

    def __init__(
        self,
        store_root: Path,
        type_: ResourceType,
        resource_id: int,
        file_ops: FileOps,
        *,
        cover_falls_back_to_primary: bool,
        staging: bool = False,
        storage_mode: str = "copy",
    ) -> None:
        self._store_root = store_root
        self._type = type_
        self._resource_id = resource_id
        self._ops = file_ops
        self._storage_mode = normalize_import_storage_mode(storage_mode)
        self.cover_falls_back_to_primary = cover_falls_back_to_primary
        # 暂存模式：资源行还没拿到 id 时先复制到 {store}/{type}/.staging-<token>/，
        # 写库事务里再 promote() 改名为正式目录，避免把文件复制/探测包进写事务。
        self._staging = uuid.uuid4().hex if staging else None

    @property
    def root(self) -> Path:
        if self._staging is not None:
            return self._store_root / self._type.value / f".staging-{self._staging}"
        return self._store_root / self._type.value / str(self._resource_id)

    @property
    def is_staging(self) -> bool:
        """是否仍指向暂存目录（尚未 promote 到资源 id）。"""
        return self._staging is not None

    def promote(self, resource_id: int) -> Path:
        """把暂存目录改名为正式包目录并绑定资源 id；返回正式根。

        改名是同一 store 内的元数据操作，放在写事务里也不会长时间持锁。
        """
        if self._staging is None:
            self._resource_id = resource_id
            return self.root
        staged = self.root
        self._staging = None
        self._resource_id = resource_id
        final = self.root
        if staged.exists():
            final.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staged, final)
        return final

    @property
    def purge_root(self) -> Path:
        return self.root.with_name(f"{PURGE_STAGE_PREFIX}{self._resource_id}")

    def ensure_dir(self) -> Path:
        """创建资源包目录。"""
        self.root.mkdir(parents=True, exist_ok=True)
        return self.root

    def put_role(self, role: str, src: Path, dest_name: str | None = None) -> Path:
        """按角色复制进包内。字幕可用 dest_name 覆盖源文件名。"""
        self.ensure_dir()
        if role == FILE_ROLE_SUBTITLE:
            name = Path(dest_name or src.name).name
            dest = (self.root / "subtitles" / name).resolve()
        else:
            dest = (self.root / f"{role}{src.suffix.lower()}").resolve()
        try:
            dest.relative_to(self.root.resolve())
        except ValueError as exc:
            raise ValueError("destination outside package") from exc
        if role == FILE_ROLE_PRIMARY and self._storage_mode != "copy":
            return self._ops.place(src, dest, mode=self._storage_mode)
        return self._ops.copy(src, dest)

    def put_subtitle(self, src: Path, dest_name: str) -> Path:
        """复制字幕并使用给定文件名。"""
        return self.put_role("subtitle", src, dest_name)

    def put_relative(self, src: Path, relative: str, on_chunk=None) -> Path:
        """复制到包内相对路径（季集目录）；on_chunk 用于回报已写字节。"""
        self.ensure_dir()
        dest = (self.root / relative).resolve()
        try:
            dest.relative_to(self.root.resolve())
        except ValueError as exc:
            raise ValueError("destination outside package") from exc
        dest.parent.mkdir(parents=True, exist_ok=True)
        if self._storage_mode != "copy":
            return self._ops.place(
                src, dest, mode=self._storage_mode, on_chunk=on_chunk
            )
        if on_chunk is None:
            return self._ops.copy(src, dest)
        return self._ops.copy_with_progress(src, dest, on_chunk)

    def put_primary(self, src: Path) -> Path:
        return self.put_role("primary", src)

    def put_cover(self, src: Path) -> Path:
        return self.put_role("cover", src)

    def season_cover_dest(self, season: int, suffix: str) -> Path:
        """季封面的落点：与作品封面分开，避免互相覆盖。"""
        self.ensure_dir()
        dest = (self.root / f"season{season:02d}-cover{suffix.lower()}").resolve()
        try:
            dest.relative_to(self.root.resolve())
        except ValueError as exc:
            raise ValueError("destination outside package") from exc
        return dest

    def thumbnail_dest(self) -> Path:
        """网格缩略图落点：包内 thumbs/grid.webp，不写包根。"""
        dest = (self.root / THUMB_DIR / THUMB_GRID_NAME).resolve()
        try:
            dest.relative_to(self.root.resolve())
        except ValueError as exc:
            raise ValueError("destination outside package") from exc
        return dest

    def put_thumbnail(self, source_image: Path) -> Path | None:
        """把源图缩成 WebP；失败返回 None。"""
        from app.library.application.thumbnails import write_grid_thumbnail
        from app.shared.log import logger

        dest = self.thumbnail_dest()
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            return write_grid_thumbnail(source_image, dest)
        except Exception as exc:
            logger.warning("缩略图生成失败 %s: %s", source_image, exc)
            return None

    def preview_dest(self) -> Path:
        dest = (self.root / THUMB_DIR / PREVIEW_NAME).resolve()
        try:
            dest.relative_to(self.root.resolve())
        except ValueError as exc:
            raise ValueError("destination outside package") from exc
        return dest

    def put_preview(self, source_image: Path) -> Path | None:
        """生成浏览器可显示的 JPEG 预览，供 HEIC 等格式使用。"""
        from app.library.application.previews import write_preview
        from app.shared.log import logger

        dest = self.preview_dest()
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            return write_preview(source_image, dest)
        except Exception as exc:
            logger.warning("预览图生成失败 %s: %s", source_image, exc)
            return None


    def resolve_cover(self, role_paths: dict[str, Path]) -> Path | None:
        """有 cover 角色用它；否则按类型是否回退到 primary。"""
        cover = role_paths.get("cover")
        if cover is not None:
            return cover
        if self.cover_falls_back_to_primary:
            return role_paths.get("primary")
        return None
