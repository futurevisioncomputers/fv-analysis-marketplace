---
description: Why students stopped coming — reason groups from the Not_Coming notes, plus who was close to finishing or says they will return
argument-hint: [optional: branch, course or tutor to break down by]
allowed-tools: Bash, Read
---

Count why students stopped, over the current session. Follow the
`fv-dropout-reasons` skill for how to report it; this command only picks the
breakdown from what the user asked.

User input: `$ARGUMENTS`

1. **Pick the breakdown.** Branch → `--by branch`. Course → `--by course`.
   Tutor → `--by faculty_name`. Time slot → `--by batch_timing`. Nothing named →
   no `--by`.

2. **Run it:**

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/run_reasons.py" [--by <dimension>]
   ```

   The session must already hold the cleaned timetable workbook; if not, run
   `run_stage.py --stage clean` on it first.

3. **Report counts only.** Never quote a note: they mention health and family
   matters. Always relay the no-reason share when the CLI prints it.
