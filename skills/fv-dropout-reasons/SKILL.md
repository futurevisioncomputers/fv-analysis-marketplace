---
name: fv-dropout-reasons
description: Sort the timetable's Not_Coming notes into why students stopped — health, job hours, school or exams, out of town, batch timing, fees, no response — and find the ones who were close to finishing or say they will come back. Use when the user asks why students stop coming, what the main dropout reasons are, which branch or course loses students for which reason, or who can be brought back. Runs over a session that has already cleaned the Student_Time_Table workbook. Triggers on "why do students leave", "dropout reasons", "reasons for not coming", "who can we bring back", "recovery list", "stop reasons by branch".
---

# Why students stopped

Not a pipeline stage. A tool pointed at a run that has already cleaned the
timetable workbook, whose Not_Coming and NOT TO ENTERTRAIN tabs carry a
free-text `Status & reason` note per student.

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/run_reasons.py" [--by branch|course|faculty_name|batch_timing] [--include-paused] [--json]
```

Reads the session's cleaned frame, so `--stage clean` must have run on the
timetable workbook. Writes nothing back. `--session <dir>` for a run other than
`.fv/session`.

## What it counts

| Output | Meaning |
|---|---|
| Primary reason | One group per student, by keyword rules in priority order: health, family event, job hours, school or exams, out of town, batch timing, fees, no response |
| Only progress written | The note says how far they got ("word and excel done") but gives no reason |
| No note, or not recognised | Empty note, or words no rule knows |
| Near finish | The note says only a little was left ("only last class pending") |
| Will return | The note says they mean to come back ("will come after Diwali") |
| Both | Near finish **and** will return: the shortest recovery list |

The rules are in `agents/stop_reasons.py`. Every count comes from words in the
note, so a wrong group is a rule to fix, not a judgement to argue with.

## Show them

- The primary reason table with counts and shares.
- The **no-reason share** whenever the CLI prints it. On the real sheet about
  half the notes record progress only, which says more about how notes are
  taken than about why students leave. Suggest a fixed reason dropdown in the
  empty `reason for not coming` column.
- Near finish and will return counts, and offer the recovery list as the next
  step for counsellors.
- With `--by`, the main reason per group. Groups under 5 students are listed
  but not ranked; say so rather than naming a top reason for two students.

## Never

- **Never quote a note.** Notes mention health, surgery and family matters,
  sometimes of a parent. The CLI prints counts only; keep it that way in the
  reply, the report and any document.
- Never call a reason group a cause of dropout for the institute as a whole.
  It is what staff wrote for the students who stopped; students who finished
  have no note to compare with.

Exit code 2 means it refused (no stopped students, or no note column): relay
the reason and name the sheet to clean.
