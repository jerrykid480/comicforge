"""Comic archive inspection endpoints."""

from tempfile import SpooledTemporaryFile

from fastapi import APIRouter, File, HTTPException, UploadFile

from comicsmith.services.archive_inspector import ArchiveInspectionError, inspect_cbz

router = APIRouter(prefix="/api/comics", tags=["comics"])
MAX_UPLOAD_BYTES = 256 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024


@router.post("/inspect")
async def inspect_comic(file: UploadFile = File(...)) -> dict[str, object]:
    """Inspect an uploaded CBZ in memory or a temporary spool, without saving it."""
    filename = file.filename or "uploaded.cbz"
    if not filename.casefold().endswith(".cbz"):
        raise HTTPException(status_code=415, detail="Only .cbz archives are supported in this initial release")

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
                result = inspect_cbz(temporary, filename)
            except ArchiveInspectionError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

            result["file_size_bytes"] = total_bytes
            return result
    finally:
        await file.close()
