import json
from datetime import date, datetime, time, timezone
from pathlib import Path

import pytest

from app.services.occurrence_time import compute_deadline, compute_due_at, end_of_local_day

FIXTURES = Path(__file__).resolve().parents[3] / "packages/shared/fixtures/occurrence-time.json"
CASES = json.loads(FIXTURES.read_text())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_shared_fixtures(case):
    h, m = map(int, case["local_time"].split(":"))
    got = compute_due_at(date.fromisoformat(case["local_date"]), time(h, m), case["tz"])
    expected = datetime.fromisoformat(case["expected_utc"].replace("Z", "+00:00"))
    assert got == expected


def test_deadline_adds_grace():
    due = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    assert compute_deadline(due, 35) == datetime(2026, 12, 4, 12, 35, tzinfo=timezone.utc)


def test_end_of_local_day_sao_paulo():
    # 2026-12-04 20:00 em SP -> fim do dia local = 2026-12-05 00:00 SP = 03:00Z
    instant = datetime(2026, 12, 4, 23, 0, tzinfo=timezone.utc)
    assert end_of_local_day(instant, "America/Sao_Paulo") == datetime(2026, 12, 5, 3, 0, tzinfo=timezone.utc)
