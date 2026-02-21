"""Unit tests for password hashing utilities."""
import os
import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-at-least-64-characters-long-for-testing-ok")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

from app.modules.auth.security import hash_password, verify_password


class TestPasswordHashing:
    def test_hash_is_not_plaintext(self):
        pw = "MyPassword123!"
        hashed = hash_password(pw)
        assert hashed != pw

    def test_verify_correct_password(self):
        pw = "MyPassword123!"
        hashed = hash_password(pw)
        assert verify_password(pw, hashed) is True

    def test_verify_wrong_password(self):
        pw = "MyPassword123!"
        hashed = hash_password(pw)
        assert verify_password("WrongPassword123!", hashed) is False

    def test_different_hashes_for_same_password(self):
        pw = "MyPassword123!"
        h1 = hash_password(pw)
        h2 = hash_password(pw)
        # bcrypt includes a random salt
        assert h1 != h2
        # But both should verify
        assert verify_password(pw, h1)
        assert verify_password(pw, h2)
