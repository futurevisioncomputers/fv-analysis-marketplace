#!/usr/bin/env python
"""Write the cleaned session as one Looker Studio-ready table.

Not a pipeline stage: a tool pointed at a run that has already cleaned (and,
with several sheets, joined) the institute's data. It writes one CSV in the
shape of the "FV Dashboard Data" sheet the Looker Studio report reads:
YYYY-MM-DD dates, month / year / quarter columns, the dashboard's status words,
and the pipeline-only fields (fee state, certificate status, stop-reason group,
near-finish and will-return flags) on every enrolment.

    python scripts/run_export.py
    python scripts/run_export.py --out fv_dashboard_export.csv

No names, phones, email, addresses, dates of birth or note text are written;
the CSV is checked for anything shaped like a mobile number or email first.

Exit codes: 0 ok · 1 usage or missing data · 2 refused (personal data found,
or nothing exportable) with its reason.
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

from agents import dashboard_export as dx                        # noqa: E402
from agents.data_engineer_agent import DataEngineerAgent         # noqa: E402
from agents.session import Session, SessionError                 # noqa: E402
from agents.stages import CANONICAL_PARQUET                      # noqa: E402
from scripts.run_stage import DEFAULT_SESSION                    # noqa: E402

EXPORT_NAME = "fv_dashboard_export.csv"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session", default=DEFAULT_SESSION)
    ap.add_argument("--out", help=f"CSV path (default: the session's {EXPORT_NAME})")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    import pandas as pd

    try:
        session = Session.load(args.session)
        path = session.get_artifact(CANONICAL_PARQUET)
        if not path:
            raise SessionError("This session has no cleaned data yet. Run "
                               "`--stage clean` first.")
        frame = pd.read_parquet(path)
        roles = dict((session.result("clean") or {}).get("canonical_columns") or {})
    except SessionError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    try:
        table, report = dx.build_export(frame, roles,
                                        detect=DataEngineerAgent()._detect_roles)
    except dx.ExportRefused as err:
        print(f"refused: {err}. Nothing was written.", file=sys.stderr)
        return 2
    if table.empty or len(table.columns) == 0:
        print("refused: nothing in this session maps to a dashboard column.",
              file=sys.stderr)
        return 2

    out = args.out or session.artifact_path(EXPORT_NAME)
    table.to_csv(out, index=False)
    report["path"] = out
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Wrote {report['rows']:,} rows, {len(report['columns'])} columns to {out}")
        print("Columns: " + ", ".join(report["columns"]))
        if report["left_out"]:
            print("Not in this session: " + ", ".join(report["left_out"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
