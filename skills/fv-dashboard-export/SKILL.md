---
name: fv-dashboard-export
description: Write the cleaned and joined institute data as one Looker Studio-ready table — YYYY-MM-DD dates, month, year and quarter columns, the dashboard's status words, plus fee state, certificate status and stop-reason group on every enrolment — with no names, phones or notes. Use when the user wants the analysis in Looker Studio or Google Data Studio, wants to refresh the FV Dashboard Data sheet from the pipeline, wants one joined table for charts, or asks to blend sheets for a dashboard. Triggers on "export for Looker", "dashboard data", "update the dashboard sheet", "one table for charts", "blend the sheets", "send this to Data Studio".
---

# Looker Studio export

Not a pipeline stage. A tool pointed at a run that has already cleaned, and
with several sheets joined, the institute's data.

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/run_export.py" [--out <path.csv>] [--json]
```

Reads the session's cleaned frame, so `--stage clean` must have run. Writes one
CSV (default `fv_dashboard_export.csv` in the session's artifacts). `--session
<dir>` for a run other than `.fv/session`.

## What the table holds

One row per enrolment, with the columns the "FV Dashboard Data" sheet already
uses wherever the session has them: `student_id`, `form_timestamp`,
`join_date`, `month`, `year`, `quarter`, `branch`, `course`,
`course_category`, `faculty`, `batch_time`, `mode`, `education_level`,
`occupation`, `total_fee`, `paid`, `pending`, `certificate_issue_date`,
`duration_days`, `days_remaining`.

And what only the pipeline knows, so the report no longer has to blend tabs:

| Column | Meaning |
|---|---|
| `status` | Studying · Completed · Not coming · Do not take back, from the timetable join |
| `stop_reason_group` | The fv-dropout-reasons group, for stopped students only |
| `near_finish`, `will_return` | The same two flags as fv-dropout-reasons |
| `fee_state` | Full paid · Pending · Overpaid |
| `certificate_status` | Issued · Not issued |
| `course_group_fv`, `source_group_fv` | The plugin's own reporting groups, beside the sheet's |

`docs/kpi_definitions.md` lists which dashboard measure each plugin metric
matches, and where the two group lists still differ.

## Show them

- The path, the row count and the columns. Name the columns that were left out
  because this session has no such sheet (the CLI prints them).
- That it is safe to share: names, phones, email, address, date of birth and
  note text are never exported, and the CLI refuses if anything shaped like a
  mobile number or email reaches the table.

## Then

Loading the CSV into the dashboard sheet, or pointing Looker Studio at it, is a
separate step: do it only when the user asks, and into the sheet they name.

Exit code 2 means it refused: relay the reason; nothing was written.
