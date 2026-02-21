"""
Integration tests for /api/v1/tenants/* endpoints.

Strategy: mock TenantService at the service layer — no real DB needed.
Auth-protected routes override FastAPI dependencies (get_current_user,
get_tenant_id, get_db) so no real JWT or database is required.
TenantMiddleware is bypassed by overriding get_tenant_id dependency and
patching middleware to pass through on test tokens.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.modules.auth.models import User, UserRole
from app.modules.auth.permissions import get_current_user
from app.modules.tenants.exceptions import TenantSlugConflict
from app.modules.tenants.models import PlanTier, TenantStatus
from app.dependencies import get_db, get_tenant_id

# ── Constants ─────────────────────────────────────────────────────────────────

NOW = datetime.now(timezone.utc)
TENANT_ID = uuid.uuid4()
SETTINGS_ID = uuid.uuid4()

# ── ORM mock builders ─────────────────────────────────────────────────────────


def _make_settings_orm() -> MagicMock:
    s = MagicMock()
    s.id = SETTINGS_ID
    s.tenant_id = TENANT_ID
    s.timezone = "UTC"
    s.business_hours = {
        "mon": {"start": "09:00", "end": "17:00"},
        "fri": {"start": "09:00", "end": "17:00"},
    }
    s.holidays = []
    s.ai_enabled = True
    s.ai_confidence_threshold = 0.75
    s.auto_close_hours = 48
    s.custom_fields = {}
    s.created_at = NOW
    s.updated_at = NOW
    return s


def _make_tenant_orm(*, with_settings: bool = True) -> MagicMock:
    t = MagicMock()
    t.id = TENANT_ID
    t.name = "Acme Corp"
    t.slug = "acme-corp"
    t.domain = None
    t.logo_url = None
    t.status = TenantStatus.active
    t.plan = PlanTier.free
    t.created_at = NOW
    t.updated_at = NOW
    t.deleted_at = None
    t.settings = _make_settings_orm() if with_settings else None
    return t


def _make_user(role: UserRole = UserRole.admin) -> MagicMock:
    u = MagicMock(spec=User)
    u.id = uuid.uuid4()
    u.tenant_id = TENANT_ID
    u.role = role
    u.is_active = True
    u.email = "admin@acme.com"
    u.first_name = "Admin"
    u.last_name = "User"
    return u


# ── Dependency overrides ───────────────────────────────────────────────────────


async def _fake_db():
    """Yield a no-op MagicMock session so get_db never touches a real DB."""
    yield MagicMock()


def _user_override(role: UserRole = UserRole.admin):
    """FastAPI dependency override that returns a mock User."""
    mock_user = _make_user(role)

    async def _dep() -> User:
        return mock_user

    return _dep


async def _fake_tenant_id() -> uuid.UUID:
    return TENANT_ID


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def client():
    """
    Bare AsyncClient with get_db overridden to avoid real connections.
    Individual tests add/remove their own overrides around calls.
    """
    app.dependency_overrides[get_db] = _fake_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    app.dependency_overrides.clear()


# ── Helpers ───────────────────────────────────────────────────────────────────


def _set_auth_overrides(role: UserRole = UserRole.admin) -> None:
    """Add dependency overrides for authenticated routes."""
    app.dependency_overrides[get_current_user] = _user_override(role)
    app.dependency_overrides[get_tenant_id] = _fake_tenant_id
    app.dependency_overrides[get_db] = _fake_db


def _clear_overrides() -> None:
    app.dependency_overrides.clear()


# ── Test 1: POST /onboard — happy path ───────────────────────────────────────


@pytest.mark.asyncio
async def test_onboard_creates_tenant_and_admin(client: AsyncClient) -> None:
    """Valid OnboardingRequest → 201, returns tenant id/name/slug."""
    mock_tenant = _make_tenant_orm()
    mock_user = _make_user()

    with patch(
        "app.modules.tenants.router._service.onboard_tenant",
        new_callable=AsyncMock,
        return_value=(mock_tenant, mock_user),
    ):
        response = await client.post(
            "/api/v1/tenants/onboard",
            json={
                "name": "Acme Corp",
                "slug": "acme-corp",
                "plan": "free",
                "email": "admin@acme.com",
                "password": "Secret123",
                "first_name": "Admin",
                "last_name": "User",
            },
        )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["tenant"]["id"] == str(TENANT_ID)
    assert body["tenant"]["name"] == "Acme Corp"
    assert body["tenant"]["slug"] == "acme-corp"
    assert "message" in body


# ── Test 2: POST /onboard — duplicate slug → 409 ─────────────────────────────


@pytest.mark.asyncio
async def test_onboard_duplicate_slug_returns_409(client: AsyncClient) -> None:
    """Second onboard with same slug must return 409."""
    with patch(
        "app.modules.tenants.router._service.onboard_tenant",
        new_callable=AsyncMock,
        side_effect=TenantSlugConflict("acme-corp"),
    ):
        response = await client.post(
            "/api/v1/tenants/onboard",
            json={
                "name": "Acme Corp",
                "slug": "acme-corp",
                "plan": "free",
                "email": "admin2@acme.com",
                "password": "Secret123",
                "first_name": "Admin",
                "last_name": "Two",
            },
        )

    assert response.status_code == 409, response.text
    assert "acme-corp" in response.json()["detail"]


# ── Test 3: GET /current — unauthenticated → 401 ─────────────────────────────


@pytest.mark.asyncio
async def test_get_current_tenant_unauthenticated_returns_401(
    client: AsyncClient,
) -> None:
    """Request without a valid token must return 401.

    get_db is still overridden (from the fixture), but get_current_user
    is NOT overridden here, so the real dependency fires and raises 401.
    get_tenant_id is also NOT overridden here.
    """
    # Only get_db is overridden (from client fixture) — no auth, no tenant_id
    response = await client.get("/api/v1/tenants/current")
    # Either TenantMiddleware passes through (no Bearer) → get_tenant_id raises 401,
    # or get_current_user raises 401 — either way we expect 401.
    assert response.status_code == 401, response.text


# ── Test 4: GET /current — authenticated → 200 ───────────────────────────────


@pytest.mark.asyncio
async def test_get_current_tenant_returns_tenant(client: AsyncClient) -> None:
    """Authenticated user gets their tenant data."""
    mock_tenant = _make_tenant_orm()

    _set_auth_overrides(UserRole.admin)
    try:
        with patch(
            "app.modules.tenants.router._service.get_tenant",
            new_callable=AsyncMock,
            return_value=mock_tenant,
        ):
            response = await client.get(
                "/api/v1/tenants/current",
                headers={"Authorization": "Bearer fake-token"},
            )
    finally:
        _clear_overrides()

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(TENANT_ID)
    assert body["name"] == "Acme Corp"
    assert body["slug"] == "acme-corp"


# ── Test 5: PATCH /current — role enforcement ────────────────────────────────


@pytest.mark.asyncio
async def test_update_tenant_admin_only(client: AsyncClient) -> None:
    """Non-admin gets 403; admin gets 200."""
    mock_tenant = _make_tenant_orm()
    patch_target = "app.modules.tenants.router._service.update_tenant"

    # ── non-admin: expect 403 ─────────────────────────────────────────────
    _set_auth_overrides(UserRole.customer)
    try:
        with patch(patch_target, new_callable=AsyncMock, return_value=mock_tenant):
            resp_forbidden = await client.patch(
                "/api/v1/tenants/current",
                json={"name": "New Name"},
                headers={"Authorization": "Bearer fake-token"},
            )
    finally:
        _clear_overrides()

    assert resp_forbidden.status_code == 403, resp_forbidden.text

    # ── admin: expect 200 ────────────────────────────────────────────────
    _set_auth_overrides(UserRole.admin)
    try:
        with patch(patch_target, new_callable=AsyncMock, return_value=mock_tenant):
            resp_ok = await client.patch(
                "/api/v1/tenants/current",
                json={"name": "New Name"},
                headers={"Authorization": "Bearer fake-token"},
            )
    finally:
        _clear_overrides()

    assert resp_ok.status_code == 200, resp_ok.text


# ── Test 6: PATCH /current/settings — role enforcement ───────────────────────


@pytest.mark.asyncio
async def test_update_settings_admin_only(client: AsyncClient) -> None:
    """Non-admin gets 403 on settings update; admin gets 200."""
    mock_settings = _make_settings_orm()
    mock_tenant = _make_tenant_orm()
    patch_update = "app.modules.tenants.router._service.update_settings"
    patch_get = "app.modules.tenants.router._service.get_tenant"
    payload = {"timezone": "Europe/London"}

    # ── non-admin: 403 ────────────────────────────────────────────────────
    _set_auth_overrides(UserRole.agent)
    try:
        with (
            patch(patch_update, new_callable=AsyncMock, return_value=mock_settings),
            patch(patch_get, new_callable=AsyncMock, return_value=mock_tenant),
        ):
            resp_forbidden = await client.patch(
                "/api/v1/tenants/current/settings",
                json=payload,
                headers={"Authorization": "Bearer fake-token"},
            )
    finally:
        _clear_overrides()

    assert resp_forbidden.status_code == 403, resp_forbidden.text

    # ── admin: 200 ────────────────────────────────────────────────────────
    _set_auth_overrides(UserRole.admin)
    try:
        with (
            patch(patch_update, new_callable=AsyncMock, return_value=mock_settings),
            patch(patch_get, new_callable=AsyncMock, return_value=mock_tenant),
        ):
            resp_ok = await client.patch(
                "/api/v1/tenants/current/settings",
                json=payload,
                headers={"Authorization": "Bearer fake-token"},
            )
    finally:
        _clear_overrides()

    assert resp_ok.status_code == 200, resp_ok.text
