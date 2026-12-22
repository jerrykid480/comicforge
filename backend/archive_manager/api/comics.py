"""Comic archive inspection endpoints."""

from tempfile import SpooledTemporaryFile

from fastapi import APIRouter, File, HTTPException, UploadFile

from archive_manager.services.archive_inspector import (
    ArchiveInspectionError,
    inspect_cbr,
    inspect_cbz,
)

router = APIRouter(prefix="/api/comics", tags=["comics"])
MAX_UPLOAD_BYTES = 256 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024


@router.post("/inspect")
async def inspect_comic(file: UploadFile = File(...)) -> dict[str, object]:
    """Inspect an uploaded CBZ or CBR without retaining or modifying the original."""
    filename = file.filename or "uploaded.cbz"
    suffix = filename.casefold().rsplit(".", 1)[-1] if "." in filename else ""
    inspectors = {"cbz": inspect_cbz, "cbr": inspect_cbr}
    inspector = inspectors.get(suffix)
    if inspector is None:
        raise HTTPException(
            status_code=415,
            detail="Only .cbz and .cbr comic archives are supported",
        )

    total_bytes = 0
    try:
        with SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b") as temporary:
            while chunk := await file.read(UPLOAD_CHUNK_BYTES):
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Comic upload exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MiB limit",
                    )
                temporary.write(chunk)

            if total_bytes == 0:
                raise HTTPException(status_code=400, detail="Uploaded comic is empty")

            try:
                result = inspector(temporary, filename)
            except ArchiveInspectionError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

            result["file_size_bytes"] = total_bytes
            return result
    finally:
        await file.close()
