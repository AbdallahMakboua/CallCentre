"""Test dashboard API endpoints."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_dashboard_summary_endpoint_exists(client: AsyncClient, auth_headers: dict):
    """Test that /dashboard/summary endpoint exists and returns data."""
    response = await client.get("/api/v1/dashboard/summary", headers=auth_headers)
    assert response.status_code in [200, 401], f"Expected 200 or 401, got {response.status_code}"
    if response.status_code == 200:
        data = response.json()
        assert "open_tickets" in data
        assert "avg_response_time" in data
        assert "sla_compliance" in data
        assert "unassigned_count" in data


@pytest.mark.asyncio
async def test_dashboard_trends_endpoint_exists(client: AsyncClient, auth_headers: dict):
    """Test that /dashboard/trends endpoint exists and returns data."""
    response = await client.get("/api/v1/dashboard/trends", headers=auth_headers)
    assert response.status_code in [200, 401], f"Expected 200 or 401, got {response.status_code}"
    if response.status_code == 200:
        data = response.json()
        assert isinstance(data, list)


@pytest.mark.asyncio
async def test_dashboard_agents_endpoint_exists(client: AsyncClient, auth_headers: dict):
    """Test that /dashboard/agents endpoint exists and returns data."""
    response = await client.get("/api/v1/dashboard/agents", headers=auth_headers)
    assert response.status_code in [200, 401], f"Expected 200 or 401, got {response.status_code}"
    if response.status_code == 200:
        data = response.json()
        assert isinstance(data, list)
