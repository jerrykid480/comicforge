"""Persistent application settings endpoints."""
from fastapi import APIRouter, HTTPException
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from archive_manager.services.app_settings import settings_store
from archive_manager.services.app_contract import RENAME_FORMAT_MAX_LENGTH, validate_rename_padding

router = APIRouter(prefix="/api/settings", tags=["settings"])


class AppSettingsRequest(BaseModel):
    rename_format: str | None = Field(default=None, min_length=1, max_length=RENAME_FORMAT_MAX_LENGTH)
    issue_padding: int | None = Field(default=None, ge=0, le=5)
    volume_padding: int | None = Field(default=None, ge=0, le=5)
    identify_result_layout: Literal["grid", "list"] | None = None
    auto_repair: bool | None = None
    comicvine_search_include_title: bool | None = None
    comicvine_match_to_official_series: bool | None = None

    @field_validator("issue_padding", "volume_padding")
    @classmethod
    def validate_padding(cls, value: int) -> int:
        return validate_rename_padding(value)


@router.get("")
def get_settings():
    try:
        settings, configured = settings_store.read()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"settings": settings, "configured": configured, "stored_keys": sorted(settings_store.stored_keys())}


@router.put("")
def update_settings(request: AppSettingsRequest):
    try:
        settings = settings_store.write(request.model_dump(exclude_none=True))
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Unable to save application settings.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"settings": settings, "configured": True, "stored_keys": sorted(settings_store.stored_keys())}
