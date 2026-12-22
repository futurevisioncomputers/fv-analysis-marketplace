"""Stop-reason rules for the timetable's Not_Coming notes.

The fixtures are paraphrases in the shape of the real "Status & reason" notes
(mixed English and Hinglish, progress and reason in one line), with no names
or personal details, so the rules are tested against how staff actually write.

Run: python -m tests.test_stop_reasons   (plain asserts, no pytest dep)
"""

from __future__ import annotations

import sys

from agents import stop_reasons as sr

CASES = [
    # (note, primary reason, near_finish, will_return)
    ("hospitalised, word and excel done, ppt pending", "health", False, False),
    ("out for a month due to a fracture, only tally pending", "health", True, False),
    ("will start after 1 month due to typhoid", "health", False, True),
    ("school till 1 and tuition after, only last 1-2 classes pending", "school_exam", True, False),
    ("not coming for some days, other subject exam preparation", "school_exam", False, False),
    ("she can't continue because of her job, canva 70% done", "job_timing", False, False),
    ("gone out of town for a month, will come in june", "out_of_town", False, True),
    ("moved to another city for college, not possible to come", "school_exam", False, False),
    ("timings issue, batch time not suiting", "timing_clash", False, False),
    ("word and ppt completed, fees pending, not sending", "fees", False, False),
    ("always says will come in next class", "no_response", False, True),
    ("only 4-5 classes done, saying will come after marriage", "family_event", False, True),
    ("only last class of the project pending, rest completed", "progress_only", True, False),
    ("numpy and pandas completed, matplotlib remaining", "progress_only", False, False),
    ("", "unclear", False, False),
    (None, "unclear", False, False),
]


def test_each_note_lands_where_staff_would_put_it() -> None:
    for note, primary, near, back in CASES:
        got = sr.classify(note)
        assert got["primary"] == primary, (note, got)
        assert got["near_finish"] is near, (note, "near_finish", got)
        assert got["will_return"] is back, (note, "will_return", got)


def test_early_stop_is_not_near_finish() -> None:
    """"only 4-5 classes completed" is the opposite of nearly done."""
    assert not sr.classify("only 4-5 classes completed")["near_finish"]


def test_classify_never_returns_the_note() -> None:
    note = "hospitalised after a fracture"
    assert note not in repr(sr.classify(note))


def test_summary_counts_and_breakdown() -> None:
    rows = [{"churn_status_reason": n, "branch": b}
            for (n, *_), b in zip(CASES, ["vesu"] * 6 + ["pal"] * 6 + ["citylight"] * 4)]
    out = sr.summarize(rows, "churn_status_reason", by="branch")
    assert out["stopped_students"] == len(CASES)
    assert out["with_note"] == len(CASES) - 2
    assert sum(r["n"] for r in out["primary_reason"]) == len(CASES)
    assert out["near_finish"] == sum(1 for c in CASES if c[2])
    assert out["will_return"] == sum(1 for c in CASES if c[3])
    by_branch = {r["branch"]: r for r in out["breakdown"]}
    assert by_branch["citylight"]["low_confidence"] is True
    assert by_branch["citylight"]["top_reason"] is None
    assert by_branch["vesu"]["top_reason"] == sr.REASON_LABELS["health"]
    assert "hospitalised" not in repr(out)


def test_note_column_is_found_by_canonical_or_raw_name() -> None:
    assert sr.find_note_column(["branch", "churn_status_reason"]) == "churn_status_reason"
    assert sr.find_note_column(["Status & Reason", "Course"]) == "Status & Reason"
    assert sr.find_note_column(["course"]) is None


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
