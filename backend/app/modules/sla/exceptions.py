"""SLA-specific exceptions."""
from fastapi import HTTPException, status


class SLANotFound(HTTPException):
    """SLA instance not found exception."""

    def __init__(self, detail: str = "SLA instance not found") -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
        )


class SLAPolicyNotFound(HTTPException):
    """SLA policy not found exception."""

    def __init__(self, detail: str = "SLA policy not found") -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
        )


class SLAPolicyConflict(HTTPException):
    """SLA policy conflict exception."""

    def __init__(self, detail: str = "SLA policy already exists for this priority") -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        )
