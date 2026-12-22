#!/usr/bin/env python
"""Why students stopped: sort the Not_Coming notes into reason groups.

Not a pipeline stage — a tool pointed at a run that has already cleaned a
timetable workbook. It reads the masked "Status & reason" notes of students
whose completion_status is not_coming or not_to_entertain, and counts:

- the primary reason per student (health, job hours, school or exams, …),
- every reason mentioned,
- students who were near the end of the course when they stopped,
- students whose note says they mean to come back.

    python scripts/run_reasons.py
    python scripts/run_reasons.py --by branch
    python scripts/run_reasons.py --by course --include-paused

Only counts are printed. The notes themselves are never shown, because they can
mention a student's or a family member's health.

Exit codes: 0 ok · 1 usage or missing data · 2 refused (no stopped students or
no note column) with its reason.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from agents import stop_reasons as sr                            # noqa: E402
from agents.session import Session, SessionError                 # noqa: E402
from agents.stages import CANONICAL_PARQUET                      # noqa: E402
from scripts.run_stage import DEFAULT_SESSION                    # noqa: E402

RULE = "─" * 66
STOPPED = ("not_coming", "not_to_entertain", "churned")


def _frame(session: Session):
    import pandas as pd

    path = session.get_artifact(CANONICAL_PARQUET)
    if not path:
        raise SessionError(
            "This session has no cleaned data yet. Run `--stage clean` on the "
            "timetable workbook first.")
    return pd.read_parquet(path)


def _render(result: dict) -> None:
    total = result["stopped_students"]
    print(f"\n{RULE}\n Why {total} students stopped "
          f"({result['with_note']} with a note)\n{RULE}")
    for row in result["primary_reason"]:
        print(f" {row['label']:<38} {row['n']:>4}  {row['share']:>6.1%}")
    print(f"\n Near the end of the course when they stopped: {result['near_finish']}")
    print(f" Note says they mean to come back:             {result['will_return']}")
    print(f" Both (a short recovery list):                 "
          f"{result['near_finish_and_will_return']}")
    if result["no_reason_share"] >= 0.3:
        print(f"\n {result['no_reason_share']:.0%} of stopped students have no "
              "recognisable reason in their note. Treat the split above as partial; "
              "a fixed reason dropdown on the sheet would close this gap.")
    if result.get("breakdown"):
        by = result["by"]
        print(f"\n{RULE}\n Main reason by {by}\n{RULE}")
        for row in result["breakdown"]:
            if row["low_confidence"]:
                print(f" {row[by]:<28} {row['n']:>4}  (fewer than "
                      f"{sr.MIN_GROUP_ROWS}, not ranked)")
            else:
                print(f" {row[by]:<28} {row['n']:>4}  {row['top_reason']} "
                      f"({row['top_reason_n']})")
    print()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session", default=DEFAULT_SESSION)
    ap.add_argument("--by", help="Dimension for a breakdown: branch, course, "
                                 "faculty_name, batch_timing …")
    ap.add_argument("--include-paused", action="store_true",
                    help="Also count active rows that carry a stop note.")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        session = Session.load(args.session)
        frame = _frame(session)
    except SessionError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    note_col = sr.find_note_column(frame.columns)
    if not note_col:
        print("refused: the cleaned data has no 'Status & reason' note column. "
              "Clean the Student_Time_Table workbook (its Not_Coming tab) to "
              "get one.", file=sys.stderr)
        return 2

    if "completion_status" in frame.columns:
        stopped = frame["completion_status"].isin(STOPPED)
        if args.include_paused:
            stopped |= frame[note_col].fillna("").astype(str).str.strip().ne("")
        frame = frame[stopped]
    if frame.empty:
        print("refused: no stopped students in this session.", file=sys.stderr)
        return 2

    by = None
    if args.by:
        matches = [c for c in frame.columns if c.lower() == args.by.lower()]
        if not matches:
            print(f"error: no column {args.by!r}. Try branch, course, "
                  "faculty_name or batch_timing.", file=sys.stderr)
            return 1
        by = matches[0]

    result = sr.summarize(frame.to_dict("records"), note_col, by=by)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        _render(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
