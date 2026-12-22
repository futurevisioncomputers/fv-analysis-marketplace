"""The form Timestamp as the key between admission form, student-data and
timetable.

The institute copies the admission form's submission timestamp onto the
student-data row and the timetable row for the same admission, so it matches
to the second. The sheets spell it differently: the form day first
(05/10/2026 14:55:50), student-data and the timetable month first
(10/5/2026 14:55:50). The timestamps below follow those real shapes; the
people are made up.

Run: python -m tests.test_submission_key   (plain asserts, no pytest dep)
"""

from __future__ import annotations

import datetime as dt
import sys

import pandas as pd

from agents.data_engineer_agent import DataEngineerAgent

FORM = ["05/10/2026 14:55:50", "14/10/2026 16:08:04", "02/11/2026 13:23:36"]
SHEET = ["10/5/2026 14:55:50", "10/14/2026 16:08:04", "11/2/2026 13:23:36"]
WANT = ["2026-10-05 14:55:50", "2026-10-14 16:08:04", "2026-11-02 13:23:36"]


def _key(values) -> list:
    df = pd.DataFrame({"Timestamp": values})
    roles = {"record_timestamp": "Timestamp"}
    issues: list = []
    DataEngineerAgent()._derive_submission_key(df, roles, issues)
    assert roles["submission_key"] == "submission_key"
    assert any("submission_key" in note for note in issues), issues
    return list(df["submission_key"])


def test_form_and_sheet_spellings_meet() -> None:
    assert _key(FORM) == WANT, _key(FORM)
    assert _key(SHEET) == WANT, _key(SHEET)


def test_real_datetimes_and_blanks() -> None:
    got = _key([dt.datetime(2026, 10, 5, 14, 55, 50), None, "not a date"])
    assert got[0] == WANT[0]
    assert pd.isna(got[1]) and pd.isna(got[2])


def test_no_timestamp_no_key() -> None:
    df = pd.DataFrame({"Course": ["python"]})
    roles: dict = {}
    DataEngineerAgent()._derive_submission_key(df, roles, [])
    assert "submission_key" not in df.columns and "submission_key" not in roles


def test_timestamp_repairs_a_retyped_name_on_the_roster() -> None:
    master = pd.DataFrame({
        "submission_key": WANT,
        "person_id": ["p1", "p2", "p3"],
        "course": ["python", "tally", "excel"],
    })
    roster = pd.DataFrame({
        # p2's name was retyped on the timetable, so its hash differs;
        # the last row is a Not_Coming row with no timestamp at all.
        "submission_key": [WANT[0], WANT[1], None],
        "person_id": ["p1", "p2-typo", "p3"],
        "course": ["python", "tally", "excel"],
    })
    fixed = DataEngineerAgent._bridge_by_submission_key(master, roster, "course", "course")
    assert fixed == 1, fixed
    assert list(roster["person_id"]) == ["p1", "p2", "p3"]


def test_one_form_two_courses_keeps_the_roster_course() -> None:
    master = pd.DataFrame({
        "submission_key": [WANT[0], WANT[0]],
        "person_id": ["p1", "p1"],
        "course": ["python", "c++"],
    })
    roster = pd.DataFrame({"submission_key": [WANT[0]], "person_id": ["p1x"],
                           "course": ["c++"]})
    DataEngineerAgent._bridge_by_submission_key(master, roster, "course", "course")
    assert roster.at[0, "person_id"] == "p1" and roster.at[0, "course"] == "c++"


def test_admission_join_uses_the_timestamp_first() -> None:
    master = pd.DataFrame({"submission_key": WANT, "student_phone": ["a", "b", "c"],
                           "course": ["python", "tally", "excel"]})
    form = pd.DataFrame({"submission_key": WANT, "student_phone": ["a", "B-new", "c"],
                         "lead_source": ["online", "referral", "walk-in"]})
    roles = {"submission_key": "submission_key", "student_mobile": "student_phone"}
    merged, detail = DataEngineerAgent()._join_admission_identity(
        master, form, roles, roles, "admission_form", None)
    assert detail["status"] == "accepted", detail
    assert detail["match_method"] == "submission_timestamp", detail
    assert merged.filter(like="lead_source").notna().all().all(), merged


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
