"""Add a new front cover to a comic, shifting every existing page back by one.

The current cover becomes page two, and all other pages keep their reading order.
The work is staged and validated before the original is replaced.

Design
------
* Reading order is ComicForge's natural filename sort (``_natural_key``).
* Every image entry is renamed to a zero-padded sequence (001.jpg, 002.png, ...)
  so filename order, ZIP entry order and ComicInfo order all agree.
* Existing pages are moved as raw ZIP records. They are never decompressed or
  recompressed, so the work is one sequential read and one sequential write.
* ComicInfo ``Pages`` records are trusted only when ``Image`` equals the element
  position for every page (an identity mapping). Anything else, for example a
  file reordered in ComicTagger, is refused instead of guessed.
* The staged archive is validated before it replaces the original, and the
  original is restored if the final check fails.

Public entry points
-------------------
``validate_cover_image``      validate an uploaded image
``describe_current_cover``    data for a preview screen
``plan_cover_replacement``    pure planning step (no file I/O)
``stage_cover_replacement``   write the staged CBZ (source is never modified)
``replace_cover``             stage, validate and install for a mapped comic
"""

from __future__ import annotations

import io
import logging
import os
import stat
import struct
import tempfile
import time
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import rarfile
from PIL import Image, UnidentifiedImageError

from archive_manager.services.archive_inspector import (
    IMAGE_EXTENSIONS,
    ArchiveInspectionError,
    _natural_key,
    extract_cover_image_bytes,
)
from archive_manager.services.archive_safety import UnsafeArchiveError, validate_archive_entries
from archive_manager.services.cbz_writer import (
    CBZWriteError,
    _cbr_page_names,
    _convert_cbr_with_rarfile,
    _run_bsdtar_conversion,
    validate_cbz_integrity,
)
from archive_manager.services.comicinfo_xml import (
    MAX_COMICINFO_BYTES,
    PAGE_TYPES,
    ComicInfoXmlError,
    read_comicinfo_xml,
    update_comicinfo_xml,
)
from archive_manager.services.mapped_paths import configured_root, safe_mapped_path
from archive_manager.services.metadata_save import _preserve_archive_for_rollback, archive_write_lock

_LOGGER = logging.getLogger(__name__)

MAX_COVER_BYTES = 64 * 1024 * 1024
MAX_COVER_PIXELS = 100_000_000
MIN_COVER_DIMENSION = 64
MIN_PAGE_DIGITS = 3
WRAPAROUND_MIN_RATIO = 1.2  # width / height above this looks like a spread
_COPY_CHUNK = 4 * 1024 * 1024
_ZIP64_LIMIT = 0xFFFFFFFF
_FORMAT_EXTENSIONS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


class CoverReplacementError(RuntimeError):
    """A cover replacement could not be done safely. ``code`` is machine readable."""

    def __init__(self, message: str, code: str = "cover_replacement_failed") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class CoverImage:
    data: bytes
    extension: str
    width: int
    height: int

    @property
    def crc32(self) -> int:
        return zlib.crc32(self.data) & 0xFFFFFFFF

    @property
    def looks_like_wraparound(self) -> bool:
        return self.height > 0 and self.width / self.height > WRAPAROUND_MIN_RATIO


@dataclass
class CoverPlan:
    new_cover_name: str
    old_page_order: list[str]            # existing images in reading order
    rename_map: dict[str, str]           # old name -> new name
    new_page_names: list[str]            # final reading order, new cover first
    comicinfo_name: str | None
    comicinfo_xml: bytes | None
    old_cover_type: str
    page_count: int
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Image validation and preview
# --------------------------------------------------------------------------- #

def validate_cover_image(data: bytes) -> CoverImage:
    """Return a validated JPEG, PNG or WebP image, or raise CoverReplacementError."""
    if not data:
        raise CoverReplacementError("The replacement cover is empty", "invalid_image")
    if len(data) > MAX_COVER_BYTES:
        raise CoverReplacementError("The replacement cover is larger than 64 MiB", "invalid_image")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            image_format = (probe.format or "").upper()
            width, height = probe.size
            if width * height > MAX_COVER_PIXELS:
                raise CoverReplacementError("The replacement cover has too many pixels", "invalid_image")
            probe.verify()
        with Image.open(io.BytesIO(data)) as decoded:
            decoded.load()  # a verify() pass does not prove the pixel data decodes
    except CoverReplacementError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise CoverReplacementError(f"The replacement cover is not a valid image: {exc}", "invalid_image") from exc
    extension = _FORMAT_EXTENSIONS.get(image_format)
    if extension is None:
        raise CoverReplacementError("The replacement cover must be a JPEG, PNG or WebP image", "unsupported_image_format")
    if min(width, height) < MIN_COVER_DIMENSION:
        raise CoverReplacementError("The replacement cover is too small", "invalid_image")
    return CoverImage(data=data, extension=extension, width=width, height=height)


def _image_size(data: bytes) -> tuple[int, int] | None:
    try:
        with Image.open(io.BytesIO(data)) as image:
            return image.size
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return None


# --------------------------------------------------------------------------- #
# Archive classification and the pure planning step
# --------------------------------------------------------------------------- #

def _path(name: str) -> PurePosixPath:
    return PurePosixPath(name.replace("\\", "/"))


def _is_page(info: zipfile.ZipInfo) -> bool:
    path = _path(info.filename)
    return (
        not info.is_dir()
        and path.suffix.casefold() in IMAGE_EXTENSIONS
        and not path.as_posix().startswith("__MACOSX/")
    )


def _is_comicinfo(info: zipfile.ZipInfo) -> bool:
    return not info.is_dir() and _path(info.filename).name.casefold() == "comicinfo.xml"


def _classify(infos: list[zipfile.ZipInfo]):
    directories = [i for i in infos if i.is_dir()]
    pages = sorted((i for i in infos if _is_page(i)), key=lambda i: _natural_key(i.filename))
    comicinfo = [i for i in infos if _is_comicinfo(i)]
    others = [i for i in infos if not i.is_dir() and not _is_page(i) and not _is_comicinfo(i)]
    return directories, pages, comicinfo, others


def _check_identity_mapping(pages: list[dict], image_count: int) -> None:
    """Refuse ComicInfo page records that cannot be mapped to archive pages with certainty."""
    if len(pages) != image_count:
        raise CoverReplacementError(
            f"ComicInfo lists {len(pages)} pages but the archive has {image_count} images. "
            "Fix the page records before adding a cover.",
            "page_count_mismatch",
        )
    for position, page in enumerate(pages):
        if page.get("image") != position:
            raise CoverReplacementError(
                "ComicInfo page records are not in archive order (the file may have been reordered "
                "in another tool). The cover was not added because page properties could not be "
                "mapped safely.",
                "page_mapping_not_identity",
            )


def plan_cover_replacement(
    page_names: list[str],
    comicinfo_xml: bytes | None,
    comicinfo_name: str | None,
    cover: CoverImage,
    *,
    old_cover_type: str = "InnerCover",
    other_names: list[str] | None = None,
) -> CoverPlan:
    """Work out the new names and rewritten ComicInfo without touching any file."""
    if old_cover_type not in PAGE_TYPES:
        raise CoverReplacementError(f"Unsupported page type: {old_cover_type}", "invalid_page_type")
    if not page_names:
        raise CoverReplacementError("The archive contains no image pages", "no_pages")

    ordered = sorted(page_names, key=_natural_key)
    folders = {str(_path(name).parent) for name in ordered}
    if len(folders) > 1:
        raise CoverReplacementError(
            "Pages are spread across several folders, so a single reading order cannot be renumbered safely.",
            "pages_in_multiple_folders",
        )
    folder = folders.pop()
    prefix = "" if folder == "." else f"{folder}/"

    total = len(ordered) + 1
    digits = max(MIN_PAGE_DIGITS, len(str(total)))
    new_cover_name = f"{prefix}{1:0{digits}d}{cover.extension}"
    rename_map: dict[str, str] = {}
    for index, old_name in enumerate(ordered, start=2):
        rename_map[old_name] = f"{prefix}{index:0{digits}d}{_path(old_name).suffix}"
    new_page_names = [new_cover_name] + [rename_map[name] for name in ordered]

    taken = {name.casefold() for name in (other_names or [])}
    if comicinfo_name:
        taken.add(comicinfo_name.casefold())
    clash = [name for name in new_page_names if name.casefold() in taken]
    if clash:
        raise CoverReplacementError(
            f"Renamed page {clash[0]} would collide with an existing non-page entry", "name_collision"
        )
    if len({name.casefold() for name in new_page_names}) != len(new_page_names):
        raise CoverReplacementError("Renamed pages would not be unique", "name_collision")

    notes: list[str] = []
    new_xml: bytes | None = None
    if comicinfo_xml is not None:
        try:
            current = read_comicinfo_xml(comicinfo_xml)
        except ComicInfoXmlError as exc:
            raise CoverReplacementError(f"ComicInfo.xml could not be read: {exc}", "invalid_comicinfo") from exc
        updates: dict[str, object | None] = {}
        if current.get("page_count") is not None:
            updates["page_count"] = str(total)
        records = current.get("pages")
        if isinstance(records, list) and records:
            _check_identity_mapping(records, len(ordered))
            has_dims = any("image_width" in r or "image_height" in r for r in records)
            has_size = any("image_size" in r for r in records)
            new_records: list[dict[str, object]] = []
            front: dict[str, object] = {"image": 0, "type": "FrontCover"}
            if has_dims:
                front["image_width"], front["image_height"] = cover.width, cover.height
            if has_size:
                front["image_size"] = len(cover.data)
            new_records.append(front)
            for position, record in enumerate(records):
                shifted = dict(record)
                shifted["image"] = position + 1
                if position == 0:
                    shifted["type"] = old_cover_type
                new_records.append(shifted)
            updates["pages"] = new_records
        else:
            notes.append("ComicInfo.xml has no page records; only PageCount was updated.")
        try:
            new_xml = update_comicinfo_xml(comicinfo_xml, updates) if updates else comicinfo_xml
        except ComicInfoXmlError as exc:
            raise CoverReplacementError(f"ComicInfo.xml could not be updated: {exc}", "invalid_comicinfo") from exc
        if len(new_xml) > MAX_COMICINFO_BYTES:
            raise CoverReplacementError("Updated ComicInfo.xml exceeds the 2 MiB safety limit", "invalid_comicinfo")

    return CoverPlan(
        new_cover_name=new_cover_name, old_page_order=ordered, rename_map=rename_map,
        new_page_names=new_page_names, comicinfo_name=comicinfo_name, comicinfo_xml=new_xml,
        old_cover_type=old_cover_type, page_count=total, notes=notes,
    )


def _read_comicinfo(archive: zipfile.ZipFile, infos: list[zipfile.ZipInfo]) -> tuple[bytes | None, str | None]:
    if len(infos) > 1:
        raise CoverReplacementError(
            "The archive contains more than one ComicInfo.xml. Repair it before adding a cover.",
            "multiple_comicinfo",
        )
    if not infos:
        return None, None
    info = infos[0]
    if info.file_size > MAX_COMICINFO_BYTES:
        raise CoverReplacementError("ComicInfo.xml exceeds the 2 MiB safety limit", "invalid_comicinfo")
    with archive.open(info) as member:
        data = member.read(MAX_COMICINFO_BYTES + 1)
    if len(data) > MAX_COMICINFO_BYTES:
        raise CoverReplacementError("ComicInfo.xml exceeds the 2 MiB safety limit", "invalid_comicinfo")
    return data, info.filename


def describe_current_cover(source: str | Path) -> dict[str, object]:
    """Facts for a preview screen. Reads one page header, nothing else."""
    path = Path(source)
    try:
        with zipfile.ZipFile(path) as archive:
            validate_archive_entries(archive.infolist())
            _dirs, pages, comicinfo, _others = _classify(archive.infolist())
            if not pages:
                raise CoverReplacementError("The archive contains no image pages", "no_pages")
            xml, _name = _read_comicinfo(archive, comicinfo)
            with archive.open(pages[0]) as member:
                size = _image_size(member.read(MAX_COVER_BYTES))
            mapping = "no_comicinfo" if xml is None else "no_page_records"
            if xml is not None:
                records = read_comicinfo_xml(xml).get("pages")
                if isinstance(records, list) and records:
                    try:
                        _check_identity_mapping(records, len(pages))
                        mapping = "identity"
                    except CoverReplacementError as exc:
                        mapping = exc.code
    except (zipfile.BadZipFile, OSError, UnsafeArchiveError, ComicInfoXmlError) as exc:
        raise CoverReplacementError(f"The archive could not be read: {exc}", "unreadable_archive") from exc
    wrap = bool(size and size[1] and size[0] / size[1] > WRAPAROUND_MIN_RATIO)
    return {
        "cover_name": pages[0].filename, "width": size[0] if size else None,
        "height": size[1] if size else None, "page_count": len(pages), "page_mapping": mapping,
        "looks_like_wraparound": wrap, "suggested_old_cover_type": "InnerCover" if wrap else None,
        "can_replace": mapping in {"identity", "no_comicinfo", "no_page_records"},
    }


# --------------------------------------------------------------------------- #
# Raw ZIP record transplant (no decompression or recompression)
# --------------------------------------------------------------------------- #

def _transplant(
    source: zipfile.ZipFile, info: zipfile.ZipInfo, output: zipfile.ZipFile, new_name: str,
    progress: Callable[[int], None] | None = None,
) -> None:
    """Copy one entry's compressed bytes under a new name.

    Uses CPython's ZipFile bookkeeping (fp, start_dir, filelist, NameToInfo), which is
    stable but not public API, so the tests exercise it across stored, deflated,
    bzip2, lzma, streamed (data descriptor) and non-ASCII entries.
    """
    if info.flag_bits & 0x1:
        raise CoverReplacementError("The archive contains encrypted entries", "encrypted_entry")
    src = source.fp
    src.seek(info.header_offset)
    header = src.read(30)
    if len(header) != 30 or header[:4] != b"PK\x03\x04":
        raise CoverReplacementError(f"Corrupt local header for {info.filename}", "corrupt_archive")
    name_len, extra_len = struct.unpack("<HH", header[26:30])
    data_start = info.header_offset + 30 + name_len + extra_len

    clone = zipfile.ZipInfo(new_name, date_time=info.date_time)
    clone.compress_type = info.compress_type
    clone.create_system = info.create_system
    clone.external_attr = info.external_attr
    clone.comment = info.comment
    clone.CRC, clone.compress_size, clone.file_size = info.CRC, info.compress_size, info.file_size
    clone.flag_bits = info.flag_bits & ~0x08 & ~0x800  # sizes are known; the writer sets UTF-8 itself
    clone.extra = b""

    output.fp.seek(output.start_dir)
    clone.header_offset = output.fp.tell()
    zip64 = clone.file_size > _ZIP64_LIMIT or clone.compress_size > _ZIP64_LIMIT
    output.fp.write(clone.FileHeader(zip64))
    src.seek(data_start)
    remaining = info.compress_size
    while remaining:
        chunk = src.read(min(_COPY_CHUNK, remaining))
        if not chunk:
            raise CoverReplacementError(f"Archive ended early while copying {info.filename}", "corrupt_archive")
        output.fp.write(chunk)
        remaining -= len(chunk)
        if progress:
            progress(len(chunk))
    output.start_dir = output.fp.tell()
    output.filelist.append(clone)
    output.NameToInfo[clone.filename] = clone
    output._didModify = True  # noqa: SLF001 - required so close() writes the directory


def stage_cover_replacement(
    source: str | Path,
    staged: str | Path,
    image_bytes: bytes,
    *,
    old_cover_type: str = "InnerCover",
    verify_crc: bool = False,
    progress_callback: Callable[[int, int], None] | None = None,
) -> CoverPlan:
    """Write a new CBZ at ``staged`` with the cover added. ``source`` is never modified."""
    source_path, staged_path = Path(source), Path(staged)
    if source_path.resolve() == staged_path.resolve() or staged_path.exists():
        raise CoverReplacementError("Staged path is invalid or already exists", "invalid_staging_path")
    cover = validate_cover_image(image_bytes)
    try:
        with zipfile.ZipFile(source_path, "r") as archive:
            infos = archive.infolist()
            try:
                validate_archive_entries(infos)
            except UnsafeArchiveError as exc:
                raise CoverReplacementError(str(exc), "unsafe_archive") from exc
            directories, pages, comicinfo, others = _classify(infos)
            xml, xml_name = _read_comicinfo(archive, comicinfo)
            plan = plan_cover_replacement(
                [p.filename for p in pages], xml, xml_name, cover,
                old_cover_type=old_cover_type, other_names=[o.filename for o in others],
            )
            total = max(1, sum(i.compress_size for i in infos if not i.is_dir()) + len(cover.data))
            done = 0

            def advance(count: int) -> None:
                nonlocal done
                done += count
                if progress_callback:
                    progress_callback(min(done, total), total)

            try:
                with zipfile.ZipFile(staged_path, "w", allowZip64=True) as output:
                    output.comment = archive.comment
                    for directory in directories:
                        _transplant(archive, directory, output, directory.filename)
                    cover_info = zipfile.ZipInfo(plan.new_cover_name, date_time=time.localtime()[:6])
                    cover_info.compress_type = zipfile.ZIP_STORED
                    output.writestr(cover_info, cover.data)
                    advance(len(cover.data))
                    by_name = {p.filename: p for p in pages}
                    for old_name in plan.old_page_order:
                        _transplant(archive, by_name[old_name], output, plan.rename_map[old_name], advance)
                    for other in others:
                        _transplant(archive, other, output, other.filename, advance)
                    if plan.comicinfo_xml is not None and plan.comicinfo_name:
                        xml_info = zipfile.ZipInfo(plan.comicinfo_name, date_time=time.localtime()[:6])
                        xml_info.compress_type = zipfile.ZIP_DEFLATED
                        output.writestr(xml_info, plan.comicinfo_xml)
                    output.fp.flush()
                    os.fsync(output.fp.fileno())
            except BaseException:
                staged_path.unlink(missing_ok=True)
                raise
    except CoverReplacementError:
        staged_path.unlink(missing_ok=True)
        raise
    except (zipfile.BadZipFile, OSError, NotImplementedError, RuntimeError) as exc:
        staged_path.unlink(missing_ok=True)
        raise CoverReplacementError(f"The comic could not be rewritten safely: {exc}", "write_failed") from exc

    try:
        _validate_staged(source_path, staged_path, plan, cover, verify_crc=verify_crc)
    except BaseException:
        staged_path.unlink(missing_ok=True)
        raise
    if progress_callback:
        progress_callback(1, 1)
    return plan


def _validate_staged(source: Path, staged: Path, plan: CoverPlan, cover: CoverImage, *, verify_crc: bool) -> None:
    """Prove the staged archive is exactly the source plus the new cover, renamed in order."""
    try:
        with zipfile.ZipFile(source) as before, zipfile.ZipFile(staged) as after:
            after_infos = after.infolist()
            names = [i.filename for i in after_infos]
            if len(names) != len(set(names)):
                raise CoverReplacementError("Staged archive contains duplicate entries", "validation_failed")
            if after.comment != before.comment:
                raise CoverReplacementError("Staged archive comment changed", "validation_failed")
            index = {i.filename: i for i in after_infos}
            new_cover = index.get(plan.new_cover_name)
            if new_cover is None or new_cover.CRC != cover.crc32 or new_cover.file_size != len(cover.data):
                raise CoverReplacementError("The new cover was not written correctly", "validation_failed")
            _dirs, pages, comicinfo, others = _classify(before.infolist())
            for old in pages:
                new = index.get(plan.rename_map[old.filename])
                if new is None or (new.CRC, new.file_size, new.compress_size, new.compress_type) != (
                    old.CRC, old.file_size, old.compress_size, old.compress_type,
                ):
                    raise CoverReplacementError(f"Page {old.filename} changed during the rewrite", "validation_failed")
            for other in others:
                kept = index.get(other.filename)
                if kept is None or (kept.CRC, kept.file_size) != (other.CRC, other.file_size):
                    raise CoverReplacementError(f"Entry {other.filename} changed during the rewrite", "validation_failed")
            expected_total = len(before.infolist()) + 1
            if len(after_infos) != expected_total:
                raise CoverReplacementError("Staged archive has an unexpected number of entries", "validation_failed")
            if plan.comicinfo_name:
                if names[-1] != plan.comicinfo_name:
                    raise CoverReplacementError("ComicInfo.xml is not the final archive entry", "validation_failed")
                saved = read_comicinfo_xml(after.read(plan.comicinfo_name))
                records = saved.get("pages")
                if isinstance(records, list) and records:
                    _check_identity_mapping(records, len(plan.new_page_names))
                    fronts = [r for r in records if "FrontCover" in str(r.get("type", "")).split()]
                    if len(fronts) != 1 or fronts[0].get("image") != 0:
                        raise CoverReplacementError("Staged ComicInfo does not have exactly one FrontCover at page 1", "validation_failed")
                    if records[1].get("type") != plan.old_cover_type:
                        raise CoverReplacementError("The previous cover was not given the requested page type", "validation_failed")
                if saved.get("page_count") not in (None, str(plan.page_count)):
                    raise CoverReplacementError("Staged PageCount is wrong", "validation_failed")
        inspection = validate_cbz_integrity(staged, expected_pages=sorted(plan.new_page_names, key=_natural_key), verify_crc=verify_crc)
        if inspection.get("page_count") not in (None, plan.page_count):
            raise CoverReplacementError("Staged page count is wrong", "validation_failed")
        with staged.open("rb") as stream:
            if extract_cover_image_bytes(stream, staged.name) != cover.data:
                raise CoverReplacementError("ComicForge does not treat the new image as the cover", "validation_failed")
    except CoverReplacementError:
        raise
    except (CBZWriteError, ComicInfoXmlError, ArchiveInspectionError, zipfile.BadZipFile, OSError, KeyError) as exc:
        raise CoverReplacementError(f"The staged archive failed validation: {exc}", "validation_failed") from exc


# --------------------------------------------------------------------------- #
# Install for a mapped comic (CBZ in place, CBR converted)
# --------------------------------------------------------------------------- #

def _convert_cbr(source: Path, temporary: Path) -> None:
    """One-pass bsdtar conversion first, then the existing 7-Zip-backed fallback."""
    try:
        with rarfile.RarFile(source, mode="r", errors="strict") as original:
            entries = original.infolist()
            validate_archive_entries(entries)
            expected = _cbr_page_names(entries)
        try:
            _run_bsdtar_conversion(source, temporary)
            with zipfile.ZipFile(temporary) as converted:
                got = sorted((i.filename for i in converted.infolist() if _is_page(i)), key=_natural_key)
            if got != expected:
                raise CoverReplacementError("bsdtar changed page names or order", "conversion_failed")
        except Exception as exc:  # noqa: BLE001 - any failure falls back to the slower reader
            _LOGGER.warning("bsdtar conversion failed, using the rarfile fallback: %s", exc)
            temporary.unlink(missing_ok=True)
            _convert_cbr_with_rarfile(source, temporary, {}, None)
    except (rarfile.Error, zipfile.BadZipFile, OSError, UnsafeArchiveError, CBZWriteError) as exc:
        raise CoverReplacementError(f"The CBR could not be converted safely: {exc}", "conversion_failed") from exc


def replace_cover(
    relative_path: str,
    image_bytes: bytes,
    *,
    old_cover_type: str = "InnerCover",
    verify_crc: bool = False,
    progress_callback: Callable[[int, int], None] | None = None,
    on_installed: Callable[[Path], None] | None = None,
) -> dict[str, object]:
    """Add a cover to one mapped comic. Raises CoverReplacementError on any problem.

    CBZ files are replaced atomically with a rollback copy kept until the final check passes.
    CBR files are converted to CBZ first; the CBR is deleted only after the CBZ validates.
    ``on_installed`` receives the final path so callers can drop cached covers and hashes.
    """
    with archive_write_lock():
        try:
            comic_path = safe_mapped_path(relative_path)
        except Exception as exc:  # HTTPException from the path guard
            raise CoverReplacementError(str(getattr(exc, "detail", exc)), "invalid_path") from exc
        suffix = comic_path.suffix.casefold()
        if not comic_path.is_file() or suffix not in {".cbz", ".cbr"} or not stat.S_ISREG(comic_path.stat().st_mode):
            raise CoverReplacementError("Select a CBZ or CBR file", "invalid_path")
        converting = suffix == ".cbr"
        destination = comic_path.with_suffix(".cbz") if converting else comic_path
        if converting and destination.exists():
            raise CoverReplacementError(
                "A CBZ with this filename already exists. Rename or move it before converting this CBR.", "destination_exists",
            )

        def temp_path(prefix: str) -> Path:
            descriptor, name = tempfile.mkstemp(prefix=prefix, suffix=".cbz", dir=comic_path.parent)
            os.close(descriptor)
            Path(name).unlink()
            return Path(name)

        staged = temp_path(".archive-manager-cover-")
        converted: Path | None = None
        rollback: Path | None = None
        try:
            original_stat = comic_path.stat()
            stage_source = comic_path
            if converting:
                converted = temp_path(".archive-manager-cover-convert-")
                _convert_cbr(comic_path, converted)
                stage_source = converted
            plan = stage_cover_replacement(
                stage_source, staged, image_bytes, old_cover_type=old_cover_type,
                verify_crc=verify_crc or converting, progress_callback=progress_callback,
            )
            os.chmod(staged, stat.S_IMODE(original_stat.st_mode))
            if hasattr(os, "chown") and os.geteuid() == 0:
                os.chown(staged, original_stat.st_uid, original_stat.st_gid)

            if converting:
                try:
                    os.link(staged, destination)
                except FileExistsError as exc:
                    raise CoverReplacementError("A CBZ with this filename already exists. The CBR was not changed.", "destination_exists") from exc
                staged.unlink()
                try:
                    validate_cbz_integrity(destination, expected_pages=sorted(plan.new_page_names, key=_natural_key), verify_crc=False)
                except Exception:
                    destination.unlink(missing_ok=True)
                    raise
                comic_path.unlink()
            else:
                rollback = _preserve_archive_for_rollback(comic_path)
                os.replace(staged, comic_path)
                try:
                    validate_cbz_integrity(comic_path, expected_pages=sorted(plan.new_page_names, key=_natural_key), verify_crc=False)
                except Exception:
                    if rollback.exists():
                        os.replace(rollback, comic_path)
                        rollback = None
                    raise
                rollback.unlink(missing_ok=True)
                rollback = None
            if on_installed:
                on_installed(destination)
            return {
                "path": destination.relative_to(configured_root()).as_posix(),
                "converted_from_cbr": converting,
                "page_count": plan.page_count,
                "new_cover_name": plan.new_cover_name,
                "old_cover_type": plan.old_cover_type,
                "notes": plan.notes,
            }
        except CoverReplacementError:
            raise
        except (CBZWriteError, OSError, zipfile.BadZipFile) as exc:
            raise CoverReplacementError(f"The cover could not be added safely: {exc}", "install_failed") from exc
        finally:
            for leftover in (staged, converted):
                if leftover is not None:
                    leftover.unlink(missing_ok=True)
            if rollback is not None and rollback.exists():
                if not comic_path.exists():
                    os.replace(rollback, comic_path)
                else:
                    rollback.unlink(missing_ok=True)
