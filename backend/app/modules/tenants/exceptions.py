"""Custom exceptions for the tenants module."""
from fastapi import HTTPException, status


class TenantNotFound(HTTPException):
    def __init__(self, tenant_id: str | None = None) -> None:
        detail = (
            f"Tenant '{tenant_id}' not found" if tenant_id else "Tenant not found"
        )
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


class TenantSlugConflict(HTTPException):
    def __init__(self, slug: str) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A tenant with slug '{slug}' already exists",
        )


class TenantSettingsNotFound(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant settings not found",
        )
