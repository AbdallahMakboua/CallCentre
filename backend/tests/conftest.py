"""
Pytest configuration and shared fixtures.

Fixtures are progressively added as tasks are completed:
- TASK 1.1: DB engine, session setup
- TASK 1.2: Auth fixtures, test users
- TASK 1.4: Tenant fixtures
"""
import pytest


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"
