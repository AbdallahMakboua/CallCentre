"""Unit tests for JWT token creation and verification."""
import os
import uuid
import pytest
from datetime import UTC, datetime, timedelta

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-at-least-64-characters-long-for-testing-ok")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

from jose import JWTError
from app.modules.auth.tokens import (
    create_access_token, create_refresh_token, decode_token, get_token_jti
)
from app.modules.auth.models import UserRole


USER_ID = uuid.uuid4()
TENANT_ID = uuid.uuid4()


class TestAccessToken:
    def test_create_and_decode(self):
        token = create_access_token(USER_ID, TENANT_ID, UserRole.admin)
        payload = decode_token(token)
        assert payload["sub"] == str(USER_ID)
        assert payload["tid"] == str(TENANT_ID)
        assert payload["role"] == "admin"
        assert payload["type"] == "access"

    def test_has_jti(self):
        token = create_access_token(USER_ID, TENANT_ID, UserRole.agent)
        payload = decode_token(token)
        assert "jti" in payload
        assert len(payload["jti"]) == 36  # UUID format

    def test_different_tokens_have_unique_jti(self):
        t1 = create_access_token(USER_ID, TENANT_ID, UserRole.agent)
        t2 = create_access_token(USER_ID, TENANT_ID, UserRole.agent)
        assert get_token_jti(t1) != get_token_jti(t2)

    def test_invalid_token_raises(self):
        with pytest.raises(JWTError):
            decode_token("not.a.valid.token")

    def test_tampered_token_raises(self):
        token = create_access_token(USER_ID, TENANT_ID, UserRole.admin)
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(JWTError):
            decode_token(tampered)


class TestRefreshToken:
    def test_create_and_decode(self):
        token = create_refresh_token(USER_ID, TENANT_ID)
        payload = decode_token(token)
        assert payload["sub"] == str(USER_ID)
        assert payload["tid"] == str(TENANT_ID)
        assert payload["type"] == "refresh"

    def test_get_token_jti(self):
        token = create_refresh_token(USER_ID, TENANT_ID)
        jti = get_token_jti(token)
        assert jti is not None
        assert len(jti) == 36

    def test_get_token_jti_invalid_returns_none(self):
        assert get_token_jti("invalid.token") is None
