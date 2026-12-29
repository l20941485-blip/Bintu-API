import datetime as dt
import uuid
from decimal import Decimal

from bintu.storage.postgres.normalize import normalize_row, normalize_value


def test_normalizes_common_types():
    u = uuid.uuid4()
    ts = dt.datetime(2026, 1, 2, tzinfo=dt.UTC)
    row = normalize_row(
        {
            "id": u,
            "at": ts,
            "n": Decimal("3"),
            "f": Decimal("1.5"),
            "raw": b"\x01\xff",
            "nested": {"u": [u]},
            "none": None,
        }
    )
    assert row == {
        "id": str(u),
        "at": "2026-01-02T00:00:00+00:00",
        "n": 3,
        "f": 1.5,
        "raw": "\\x01ff",
        "nested": {"u": [str(u)]},
        "none": None,
    }


def test_plain_values_unchanged():
    assert normalize_value([1, "a", True]) == [1, "a", True]
