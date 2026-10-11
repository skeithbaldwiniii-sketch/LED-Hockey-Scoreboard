from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from scheduler import get_display_mode

EASTERN = ZoneInfo("America/New_York")


@pytest.mark.parametrize(
    "date,hour,minute,expected",
    [
        # Monday, October 12, 2026
        ("2026-10-12", 0, 0, "LIVE"),
        ("2026-10-12", 0, 59, "LIVE"),
        ("2026-10-12", 1, 0, "OFF"),
        ("2026-10-12", 5, 59, "OFF"),
        ("2026-10-12", 6, 0, "MORNING_RESULTS"),
        ("2026-10-12", 6, 59, "MORNING_RESULTS"),
        ("2026-10-12", 7, 0, "OFF"),
        ("2026-10-12", 15, 59, "OFF"),
        ("2026-10-12", 16, 0, "LIVE"),
        ("2026-10-12", 23, 59, "LIVE"),

        # Saturday, October 10, 2026
        ("2026-10-10", 0, 0, "LIVE"),
        ("2026-10-10", 1, 0, "OFF"),
        ("2026-10-10", 7, 59, "OFF"),
        ("2026-10-10", 8, 0, "LIVE"),
        ("2026-10-10", 23, 59, "LIVE"),

        # Sunday midnight
        ("2026-10-11", 0, 30, "LIVE"),
    ],
)
def test_schedule_boundaries(date, hour, minute, expected):
    moment = datetime.fromisoformat(date).replace(
        hour=hour,
        minute=minute,
        tzinfo=EASTERN,
    )

    assert get_display_mode(moment) == expected


@pytest.mark.parametrize(
    "utc_time",
    [
        datetime(2026, 10, 12, 10, 0, tzinfo=timezone.utc),
        datetime(2026, 1, 12, 11, 0, tzinfo=timezone.utc),
    ],
)
def test_dst_and_standard_time_conversion(utc_time):
    assert get_display_mode(utc_time) == "MORNING_RESULTS"
