"""Unit tests for business hours calculation edge cases."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock

import pytest

from app.modules.sla.service import SLAService
from app.modules.tenants.models import TenantSettings


@pytest.fixture
def tenant_settings():
    """Create tenant settings with business hours."""
    settings = MagicMock(spec=TenantSettings)
    settings.business_hours = {
        "mon": {"start": "09:00", "end": "17:00"},
        "tue": {"start": "09:00", "end": "17:00"},
        "wed": {"start": "09:00", "end": "17:00"},
        "thu": {"start": "09:00", "end": "17:00"},
        "fri": {"start": "09:00", "end": "17:00"},
    }
    settings.holidays = []
    return settings


@pytest.fixture
def extended_hours_settings():
    """Create tenant settings with extended business hours."""
    settings = MagicMock(spec=TenantSettings)
    settings.business_hours = {
        "mon": {"start": "08:00", "end": "20:00"},
        "tue": {"start": "08:00", "end": "20:00"},
        "wed": {"start": "08:00", "end": "20:00"},
        "thu": {"start": "08:00", "end": "20:00"},
        "fri": {"start": "08:00", "end": "20:00"},
        "sat": {"start": "10:00", "end": "16:00"},
    }
    settings.holidays = []
    return settings


@pytest.fixture
def no_weekends_settings():
    """Create tenant settings with no weekend hours."""
    settings = MagicMock(spec=TenantSettings)
    settings.business_hours = {
        "mon": {"start": "09:00", "end": "17:00"},
        "tue": {"start": "09:00", "end": "17:00"},
        "wed": {"start": "09:00", "end": "17:00"},
        "thu": {"start": "09:00", "end": "17:00"},
        "fri": {"start": "09:00", "end": "17:00"},
    }
    settings.holidays = []
    return settings


class TestBusinessHoursEdgeCases:
    """Test edge cases in business hours calculation."""

    def test_exact_business_hours_start(self, tenant_settings):
        """Test calculation starting exactly at business hours start."""
        start_time = datetime(2024, 1, 15, 9, 0)  # Monday 9:00 AM
        minutes_to_add = 60  # 1 hour

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        expected = datetime(2024, 1, 15, 10, 0)  # Monday 10:00 AM
        assert result == expected

    def test_exact_business_hours_end(self, tenant_settings):
        """Test calculation starting exactly at business hours end."""
        start_time = datetime(2024, 1, 15, 17, 0)  # Monday 5:00 PM
        minutes_to_add = 60  # 1 hour

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        expected = datetime(2024, 1, 16, 10, 0)  # Tuesday 10:00 AM
        assert result == expected

    def test_midnight_start(self, tenant_settings):
        """Test calculation starting at midnight."""
        start_time = datetime(2024, 1, 15, 0, 0)  # Monday 12:00 AM
        minutes_to_add = 120  # 2 hours

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        expected = datetime(2024, 1, 15, 11, 0)  # Monday 11:00 AM
        assert result == expected

    def test_weekend_start_friday_evening(self, tenant_settings):
        """Test calculation starting Friday evening."""
        start_time = datetime(2024, 1, 19, 18, 0)  # Friday 6:00 PM
        minutes_to_add = 60  # 1 hour

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        expected = datetime(2024, 1, 22, 10, 0)  # Monday 10:00 AM
        assert result == expected

    def test_weekend_start_saturday(self, tenant_settings):
        """Test calculation starting on Saturday."""
        start_time = datetime(2024, 1, 20, 10, 0)  # Saturday 10:00 AM
        minutes_to_add = 60  # 1 hour

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        expected = datetime(2024, 1, 22, 10, 0)  # Monday 10:00 AM
        assert result == expected

    def test_weekend_start_sunday(self, tenant_settings):
        """Test calculation starting on Sunday."""
        start_time = datetime(2024, 1, 21, 14, 0)  # Sunday 2:00 PM
        minutes_to_add = 60  # 1 hour

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        expected = datetime(2024, 1, 22, 10, 0)  # Monday 10:00 AM
        assert result == expected

    def test_long_duration_multiple_days(self, tenant_settings):
        """Test calculation with duration spanning multiple business days."""
        start_time = datetime(2024, 1, 15, 16, 0)  # Monday 4:00 PM
        minutes_to_add = 24 * 60  # 24 hours = 3 business days

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        # 1 hour Monday + 8 hours Tuesday + 8 hours Wednesday + 7 hours Thursday
        expected = datetime(2024, 1, 18, 16, 0)  # Thursday 4:00 PM
        assert result == expected

    def test_multiple_holidays_in_sequence(self, tenant_settings):
        """Test calculation with consecutive holidays."""
        # Set Tuesday and Wednesday as holidays
        tenant_settings.holidays = ["2024-01-16", "2024-01-17"]
        
        start_time = datetime(2024, 1, 15, 16, 0)  # Monday 4:00 PM
        minutes_to_add = 240  # 4 hours

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        # 1 hour Monday + 3 hours Thursday (skipping Tue/Wed holidays)
        expected = datetime(2024, 1, 18, 12, 0)  # Thursday 12:00 PM
        assert result == expected

    def test_holiday_on_weekend(self, tenant_settings):
        """Test calculation with holiday falling on weekend."""
        # Set Saturday as holiday (should not affect calculation)
        tenant_settings.holidays = ["2024-01-20"]  # Saturday
        
        start_time = datetime(2024, 1, 19, 16, 0)  # Friday 4:00 PM
        minutes_to_add = 120  # 2 hours

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        # Weekend holiday should not affect calculation
        expected = datetime(2024, 1, 22, 10, 0)  # Monday 10:00 AM
        assert result == expected

    def test_extended_business_hours(self, extended_hours_settings):
        """Test calculation with extended business hours including Saturday."""
        start_time = datetime(2024, 1, 19, 19, 0)  # Friday 7:00 PM
        minutes_to_add = 180  # 3 hours

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, minutes_to_add, extended_hours_settings
        )

        # 1 hour Friday (19:00-20:00) + 2 hours Saturday (10:00-12:00)
        expected = datetime(2024, 1, 20, 12, 0)  # Saturday 12:00 PM
        assert result == expected

    def test_no_business_hours_config(self):
        """Test calculation with empty business hours configuration."""
        settings = MagicMock(spec=TenantSettings)
        settings.business_hours = {}
        settings.holidays = []

        start_time = datetime(2024, 1, 15, 10, 0)  # Monday 10:00 AM
        minutes_to_add = 60  # 1 hour

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, settings
        )

        # With no business hours, should keep advancing days
        # This is a edge case that should be handled gracefully
        assert isinstance(result, datetime)

    def test_invalid_business_hours_format(self):
        """Test calculation with invalid business hours format."""
        settings = MagicMock(spec=TenantSettings)
        settings.business_hours = {
            "mon": {"start": "invalid", "end": "17:00"},
        }
        settings.holidays = []

        start_time = datetime(2024, 1, 15, 10, 0)  # Monday 10:00 AM
        minutes_to_add = 60  # 1 hour

        # Should handle gracefully and not crash
        try:
            result = SLAService._calculate_business_hours_due_time(
                start_time, minutes_to_add, settings
            )
            assert isinstance(result, datetime)
        except (ValueError, AttributeError):
            # Expected behavior for invalid format
            pass

    def test_zero_minutes_to_add(self, tenant_settings):
        """Test calculation with zero minutes to add."""
        start_time = datetime(2024, 1, 15, 10, 0)  # Monday 10:00 AM
        minutes_to_add = 0

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        assert result == start_time

    def test_very_large_duration(self, tenant_settings):
        """Test calculation with very large duration."""
        start_time = datetime(2024, 1, 15, 10, 0)  # Monday 10:00 AM
        minutes_to_add = 10080  # 1 week = 7 days * 24 hours * 60 minutes

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )

        # Should handle large durations without infinite loops
        assert isinstance(result, datetime)
        assert result > start_time

    def test_lunch_break_gap(self):
        """Test calculation with lunch break gap in business hours."""
        settings = MagicMock(spec=TenantSettings)
        # This is a simplified test - in reality, lunch breaks would need
        # more complex business hours configuration
        settings.business_hours = {
            "mon": {"start": "09:00", "end": "12:00"},  # Morning only
            "tue": {"start": "13:00", "end": "17:00"},  # Afternoon only
        }
        settings.holidays = []

        start_time = datetime(2024, 1, 15, 11, 0)  # Monday 11:00 AM
        minutes_to_add = 180  # 3 hours

        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, settings
        )

        # 1 hour Monday morning + 2 hours Tuesday afternoon
        expected = datetime(2024, 1, 16, 15, 0)  # Tuesday 3:00 PM
        assert result == expected