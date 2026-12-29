"""Application-level frontend contract endpoint."""

from fastapi import APIRouter

from archive_manager.services.app_contract import application_contract

router = APIRouter(prefix="/api", tags=["application contract"])


@router.get("/app-contract")
def get_application_contract() -> dict:
    """Expose backend-owned limits, rename defaults, and Auto Run states."""
    return application_contract()
