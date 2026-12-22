"""Day/month order decided from evidence beyond the column's own votes.

The institute's sheets write the same kind of date two ways: the timetable's
joining dates are month first (3/11/2026 is 11 March, which is what its live
`Days Remaning` formula agrees with), while the admission form and the fee
receipts are day first, and the receipt header says mm/dd over day-first
values. A column whose every value is ambiguous used to fall back to day
first; these tests pin the evidence that now decides it instead.

Run: python -m tests.test_date_evidence   (plain asserts, no pytest dep)
"""

from __future__ import annotations

import sys

import pandas as pd

from agents.data_engineer_agent import DataEngineerAgent

AS_OF = pd.Timestamp("2026-12-22")

# Month-first joining dates where every value is ambiguous (both fields <= 12).
TRUE_JOINING = [
    pd.Timestamp("2026-03-11"), pd.Timestamp("2026-04-02"), pd.Timestamp("2026-05-09"),
    pd.Timestamp("2026-06-01"), pd.Timestamp("2026-08-04"), pd.Timestamp("2026-10-07"),
    pd.Timestamp("2026-11-03"),
]
DURATIONS = [30, 45, 45, 60, 90, 30, 60]


def _mdy(ts: pd.Timestamp) -> str:
    return f"{ts.month}/{ts.day}/{ts.year}"


def _timetable(header: str) -> pd.DataFrame:
    rows = []
    for ts, dur in zip(TRUE_JOINING, DURATIONS):
        remaining = (ts + pd.Timedelta(days=dur) - AS_OF).days
        rows.append({header: _mdy(ts), "Course Duration (IN DAYS)": str(dur),
                     "Days Remaning": str(remaining)})
    return pd.DataFrame(rows)


def _roles(header: str) -> dict:
    return {"joining_date": header, "course_duration": "Course Duration (IN DAYS)",
            "days_remaining": "Days Remaning"}


def test_remaining_days_decide_month_first() -> None:
    """No header hint and no unambiguous value: the arithmetic decides."""
    header = "Date of Joining"
    df = _timetable(header)
    issues: list = []
    out = DataEngineerAgent()._parse_dates(df, _roles(header), issues)
    assert list(out[header]) == TRUE_JOINING, list(out[header])
    assert any("remaining" in note and "month first" in note for note in issues), issues


def test_remaining_days_beat_a_wrong_header() -> None:
    """A header claiming DD/MM loses to rows that only line up month first."""
    header = "Date of Joining (DD/MM/YYYY)"
    df = _timetable(header)
    issues: list = []
    out = DataEngineerAgent()._parse_dates(df, _roles(header), issues)
    assert list(out[header]) == TRUE_JOINING, list(out[header])


def test_header_hint_used_when_nothing_else_decides() -> None:
    header = "Date of Joining (MM/DD/YY)"
    df = pd.DataFrame({header: ["3/11/2026", "4/2/2026", "5/9/2026"]})
    issues: list = []
    out = DataEngineerAgent()._parse_dates(df, {"joining_date": header}, issues)
    assert list(out[header]) == TRUE_JOINING[:3], list(out[header])
    assert any("as the header says" in note for note in issues), issues


def test_values_beat_a_wrong_header_and_say_so() -> None:
    """The real fees-recpit header says mm/dd over day-first values."""
    header = "date of receipt (mm/dd/yy)"
    df = pd.DataFrame({header: ["13/4/2022", "25/4/2022", "30/5/2022", "1/4/2022"]})
    issues: list = []
    out = DataEngineerAgent()._parse_dates(df, {"receipt_date": header}, issues)
    assert out[header].iloc[3] == pd.Timestamp("2022-04-01"), out[header].iloc[3]
    assert any("trusted over the header" in note for note in issues), issues


def test_unclear_columns_are_reported() -> None:
    header = "Date of Joining"
    df = pd.DataFrame({header: ["3/11/2026", "4/2/2026"]})
    issues: list = []
    DataEngineerAgent()._parse_dates(df, {"joining_date": header}, issues)
    assert any("nothing in the sheet decides" in note for note in issues), issues


def _future_ambiguous_pair():
    """A date ahead of today whose swapped reading is in the past."""
    today = pd.Timestamp.today().normalize()
    for offset in range(30, 330):
        future = today + pd.Timedelta(days=offset)
        d, m = future.day, future.month
        if d > 12 or d == m:
            continue
        swapped = pd.Timestamp(year=future.year, month=d, day=m)
        if swapped <= today:
            return future, swapped
    return None


def test_past_event_in_the_future_is_swapped() -> None:
    pair = _future_ambiguous_pair()
    if pair is None:  # not every calendar day offers one; nothing to test
        return
    future, swapped = pair
    header = "Date of Admission"
    # Day-first column (25/03 decides it), plus one value that, read day first,
    # lands in the future.
    value = f"{future.day:02d}/{future.month:02d}/{future.year}"
    df = pd.DataFrame({header: ["25/03/2024", "30/04/2024", value]})
    issues: list = []
    out = DataEngineerAgent()._parse_dates(df, {"admission_date": header}, issues)
    assert out[header].iloc[2] == swapped, (value, out[header].iloc[2])
    assert any("swapped" in note for note in issues), issues


def test_forced_format_skips_inference() -> None:
    header = "Date of Joining"
    df = _timetable(header)
    issues: list = []
    out = DataEngineerAgent()._parse_dates(df, _roles(header), issues, date_format="dmy")
    assert out[header].iloc[0] == pd.Timestamp("2026-11-03"), out[header].iloc[0]
    assert not any("remaining" in note for note in issues), issues


def main() -> int:
    failures = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {name}: {exc}")
    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
