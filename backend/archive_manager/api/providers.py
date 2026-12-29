"""HTTP endpoints for ComicVine identification services."""

from typing import Any, Callable

from fastapi import APIRouter, HTTPException

from archive_manager.services import identification_engine as engine
from archive_manager.services.application_errors import ApplicationError

router = APIRouter(prefix="/api/providers/comicvine", tags=["metadata providers"])

VolumeSearchRequest = engine.VolumeSearchRequest
CrossVolumeIdentificationRequest = engine.CrossVolumeIdentificationRequest
IssueMetadataRequest = engine.IssueMetadataRequest
VolumeIssueSearchRequest = engine.VolumeIssueSearchRequest


def _invoke(function: Callable[..., Any], *args: Any) -> Any:
    try:
        return function(*args)
    except ApplicationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/issue-metadata")
def get_issue_metadata(request: IssueMetadataRequest) -> dict[str, Any]:
    return _invoke(engine.get_issue_metadata, request)


@router.get("/status")
def comicvine_status() -> dict[str, Any]:
    return _invoke(engine.comicvine_status)


@router.post("/cross-volume")
def identify_cross_volume(request: CrossVolumeIdentificationRequest) -> dict[str, Any]:
    return _invoke(engine.identify_cross_volume, request)


@router.post("/issues")
def search_volume_issues(request: VolumeIssueSearchRequest) -> dict[str, Any]:
    return _invoke(engine.search_volume_issues, request)


@router.post("/search")
def search_volumes(request: VolumeSearchRequest) -> dict[str, Any]:
    return _invoke(engine.search_volumes, request)
