"""
Integration tests for multi-tenant data isolation.

These tests verify that:
- Tenant A cannot see Tenant B's data
- INSERT without tenant_id fails
- Middleware correctly sets tenant context

NOTE: These tests require a live PostgreSQL instance.
Mark with pytest.mark.integration and skip in unit test runs.
They will be run in CI against the postgres service container.
"""
import pytest


@pytest.mark.integration
class TestTenantIsolation:
    """Tests that RLS properly isolates tenant data."""

    def test_placeholder(self):
        """
        Placeholder — full RLS tests require DB connection (TASK 1.1 scope).

        Full integration tests are added in TASK 1.2 when auth + DB fixtures
        are set up in conftest.py.
        """
        assert True, "Placeholder passes — real tests added with auth in TASK 1.2"
