"""The Looker Studio export: right columns, dashboard words, no personal data.

The frame mimics a joined session: the student-data master with its own
headers, fee and certificate columns joined in under `<source>__` prefixes,
lifecycle labels from the timetable, and hashed name and phone columns. All
people and numbers are made up.

Run: python -m tests.test_dashboard_export   (plain asserts, no pytest dep)
"""

from __future__ import annotations

import sys

import pandas as pd

from agents import dashboard_export as dx
from agents.data_engineer_agent import DataEngineerAgent


def _frame() -> pd.DataFrame:
    return pd.DataFrame({
        "student-id": ["1", "2", "3"],
        "Name": ["a1b2c3", "d4e5f6", "g7h8i9"],            # already hashed
        "Phone": ["h1", "h2", "h3"],                       # already hashed
        "Course": ["Python", "Tally", "Excel"],
        "Branch": ["Vesu", "Pal", "Citylight"],
        "Faculty": ["Yash Sir", "Mansi Mam", "Subin Sir"],
        "Date of Joining (MM/DD/YY)": pd.to_datetime(["2026-10-05", "2026-10-14", "2026-11-02"]),
        "submission_key": ["2026-10-05 14:55:50", "2026-10-14 16:08:04", None],
        "completion_status": ["completed", "not_coming", "active"],
        "Status & reason": [None, "hospitalised, only last class pending", None],
        "fees_data__Total Fees": [6000, 9000, 4500],
        "fees_data__Amt Pending": [0, 3000, -500],
        "certificate_data__Certificate issue date": pd.to_datetime(["2026-12-01", None, None]),
        "certificate_data__certificate number": ["V1", None, None],
    })


ROLES = {"student_id": "student-id", "name": "Name", "student_mobile": "Phone",
         "course": "Course", "branch": "Branch", "faculty": "Faculty",
         "joining_date": "Date of Joining (MM/DD/YY)",
         "submission_key": "submission_key", "status_reason": "Status & reason"}


def _export():
    return dx.build_export(_frame(), ROLES, detect=DataEngineerAgent()._detect_roles)


def test_columns_and_words_match_the_dashboard() -> None:
    table, report = _export()
    row = table.iloc[1]
    assert row["join_date"] == "2026-10-14" and row["month"] == "2026-10"
    assert row["year"] == "2026" and row["quarter"] == "2026-Q4"
    assert list(table["status"]) == ["Completed", "Not coming", "Studying"]
    assert row["total_fee"] == 9000 and row["pending"] == 3000
    assert list(table["fee_state"]) == ["Full paid", "Pending", "Overpaid"]
    assert list(table["certificate_status"]) == ["Issued", "Not issued", "Not issued"]
    assert table.iloc[0]["certificate_issue_date"] == "2026-12-01"
    assert table.iloc[0]["form_timestamp"] == "2026-10-05 14:55:50"
    assert report["rows"] == 3


def test_only_the_plugin_groups() -> None:
    frame = _frame()
    frame["Course Category"] = ["Programming", "Accounting", "Advanced Excel"]
    frame["How did you know"] = ["Google", "my friend", None]
    roles = dict(ROLES, course_category="Course Category", source="How did you know")
    table, _ = dx.build_export(frame, roles, detect=DataEngineerAgent()._detect_roles)
    assert list(table["course_group"]) == [
        "Programming & Development", "Accounting & Finance", "Office & Productivity"]
    assert list(table["source"]) == ["Online/Google/Social", "Referral", "Walk-in"]
    assert not {"course_category", "course_group_fv", "source_group_fv"} & set(table.columns)


def test_stop_reason_group_without_the_note() -> None:
    table, _ = _export()
    assert table.iloc[1]["stop_reason_group"] == "Health or medical"
    assert bool(table.iloc[1]["near_finish"]) is True
    assert pd.isna(table.iloc[0]["stop_reason_group"])  # finished students get none
    assert "hospitalised" not in table.to_csv()


def test_personal_columns_never_leave() -> None:
    table, _ = _export()
    for col in ("Name", "Phone", "Status & reason", "student_name", "student_phone"):
        assert col not in table.columns, col
    assert "a1b2c3" not in table.to_csv()


def test_a_leaked_phone_refuses_the_export() -> None:
    frame = _frame()
    frame["Faculty"] = ["Yash Sir", "call 9876543210", "Subin Sir"]
    try:
        dx.build_export(frame, ROLES, detect=DataEngineerAgent()._detect_roles)
    except dx.ExportRefused as err:
        assert "mobile" in str(err)
    else:
        raise AssertionError("a phone number reached the export")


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
