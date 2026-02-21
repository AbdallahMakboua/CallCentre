"""Auth module exceptions."""
from fastapi import HTTPException, status


class AuthError(HTTPException):
    """Base auth exception."""
    def __init__(self, detail: str, status_code: int = status.HTTP_401_UNAUTHORIZED):
        super().__init__(status_code=status_code, detail=detail)


class InvalidCredentials(AuthError):
    def __init__(self) -> None:
        super().__init__("Invalid email or password")


class InactiveUser(AuthError):
    def __init__(self) -> None:
        super().__init__("User account is inactive", status.HTTP_403_FORBIDDEN)


class TenantNotFound(AuthError):
    def __init__(self) -> None:
        super().__init__("Tenant not found", status.HTTP_404_NOT_FOUND)


class EmailAlreadyExists(AuthError):
    def __init__(self) -> None:
        super().__init__("Email already registered", status.HTTP_409_CONFLICT)


class TokenExpired(AuthError):
    def __init__(self) -> None:
        super().__init__("Token has expired")


class TokenRevoked(AuthError):
    def __init__(self) -> None:
        super().__init__("Token has been revoked")


class InvalidToken(AuthError):
    def __init__(self) -> None:
        super().__init__("Invalid token")


class InsufficientPermissions(HTTPException):
    def __init__(self, detail: str = "Insufficient permissions") -> None:
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
