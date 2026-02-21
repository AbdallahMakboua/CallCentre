"""Ticket-specific exceptions."""
from fastapi import HTTPException, status


class TicketNotFound(HTTPException):
    """Ticket not found exception."""

    def __init__(self, ticket_id: str) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found",
        )


class InvalidStatusTransition(HTTPException):
    """Invalid ticket status transition exception."""

    def __init__(self, from_status: str, to_status: str) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cannot transition from {from_status} to {to_status}",
        )


class AssigneeNotEligible(HTTPException):
    """Assignee not eligible exception."""

    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Assignee must be an agent or admin in the same tenant",
        )


class TicketAccessDenied(HTTPException):
    """Ticket access denied exception."""

    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this ticket is denied",
        )
